"""Idempotent tender identity and recoverable version projections."""

from datetime import datetime, timezone
from hashlib import sha256

from bson import json_util
from pymongo import ReturnDocument
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError


def now() -> datetime:
    return datetime.now(timezone.utc)


def digest(document: dict) -> str:
    encoded = json_util.dumps(document, sort_keys=True, json_options=json_util.CANONICAL_JSON_OPTIONS)
    return sha256(encoded.encode("utf-8")).hexdigest()


def persist(db: Database, source: dict, snapshot: dict, is_demo: bool, collected: datetime) -> str:
    # Keep the legacy source_portal index compatible with separate real and demo records.
    source_portal = f"demo:{source['slug']}" if is_demo else source["slug"]
    tender = db.tenders.find_one_and_update(
        {"is_demo": is_demo, "external_id": snapshot["external_id"], "$or": [
            {"source_id": source["_id"]},
            {"source_id": {"$exists": False}, "source_portal": source_portal},
        ]},
        {"$set": {"source_id": source["_id"], "source_portal": source_portal},
         "$setOnInsert": {
            **snapshot, "created_at": collected,
            "updated_at": collected, "ingested_at": collected, "current_version_number": 0,
        }},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    tender_id = tender["_id"]
    fingerprint = digest(snapshot)
    for _ in range(5):
        selector = {"tender_id": tender_id}
        canonical = db.tender_versions.find_one({**selector, "number": {"$exists": True}}, sort=[("number", -1)])
        legacy = db.tender_versions.find_one(
            {**selector, "number": {"$exists": False}, "version_number": {"$exists": True}},
            sort=[("version_number", -1)],
        )
        heads = [entry for entry in (canonical, legacy) if entry is not None]
        head = max(heads, key=lambda item: item.get("number", item.get("version_number"))) if heads else None
        if head and head.get("snapshot_hash") == fingerprint:
            project(db, tender_id, head, collected)
            return "duplicates"

        number = head.get("number", head.get("version_number")) + 1 if head else 1
        previous = head["_id"] if head else None
        revision = {
            "tender_id": tender_id, "number": number, "version_number": number,
            "content_hash": digest({"snapshot": fingerprint, "previous": previous}),
            "snapshot_hash": fingerprint, "source_url": snapshot["source_url"], "is_demo": is_demo,
            "document_ids": [], "snapshot": snapshot, "status": "published",
            "created_at": collected, "updated_at": collected, "published_at": collected,
        }
        if previous:
            revision["previous_version_id"] = previous
        try:
            db.tender_versions.insert_one(revision)
        except DuplicateKeyError:
            continue
        project(db, tender_id, revision, collected)
        return "updated" if head else "inserted"
    raise RuntimeError("Tender version write contention")


def project(db: Database, tender_id, version: dict, collected: datetime) -> None:
    from app.modules.catalog import materialized_facets
    # The immutable journal is written first. Reimport reconciles an interrupted projection.
    db.tenders.update_one(
        {"_id": tender_id, "$or": [
            {"current_version_number": {"$lt": version["number"]}},
            {"current_version_number": {"$exists": False}},
        ]},
        {"$set": {
            **version["snapshot"],
            "corrigendum_urls": version["snapshot"].get("corrigendum_urls", []),
            "catalog_facets": materialized_facets(version["snapshot"]),
            "current_version_id": version["_id"], "current_version_number": version["number"],
            "updated_at": version["created_at"], "ingested_at": version["created_at"],
        }},
    )
    db.tenders.update_one({"_id": tender_id}, {"$max": {"last_seen_at": collected}})
