"""Cache classifications and summaries for an exact version and evidence snapshot."""

from datetime import timedelta

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.modules.collection.repository import digest, now
from app.modules.insights.classification import CLASSIFIER_VERSION, classify
from app.modules.insights.evidence import fragments
from app.modules.insights.summarization import SUMMARIZER_VERSION, summarize
from app.modules.intelligence.service import document_manifest, extraction_key, prepare, publish


class InsightBusy(Exception):
    """A matching version and input snapshot is being generated."""


def current_fields(db, version, manifest):
    run = db.extraction_runs.find_one({**extraction_key(version, manifest[0]), "status": "completed"})
    fields = list(db.extracted_fields.find({"run_id": run["_id"]}).sort("key", 1)) if run else []
    return run, fields


def cache_key(version, manifest, run, fields):
    inputs, artifacts = manifest
    hashes = {url: item["sha256"] for url, item in artifacts.items() if item.get("sha256")}
    decisions = []
    for field in fields:
        review = field.get("review") or {}
        decisions.append({
            "field": field["key"], "status": field["status"], "selected": field.get("selected_candidate_id"),
            "candidates": field["candidates"], "action": review.get("action"),
            "review_candidate": review.get("candidate_id"),
        })
    fingerprint = digest({
        "snapshot": version.get("snapshot", {}), "inputs": inputs, "document_hashes": hashes,
        "extractor_version": run["extractor_version"], "fields": decisions,
        "classifier_version": CLASSIFIER_VERSION, "summarizer_version": SUMMARIZER_VERSION,
    })
    return {"tender_version_id": version["_id"], "input_hash": fingerprint}, hashes


def read(db, tender, version):
    manifest = document_manifest(db, tender, version)
    run, fields = current_fields(db, version, manifest)
    if not run:
        return None
    key, _ = cache_key(version, manifest, run, fields)
    return db.tender_insights.find_one({**key, "status": "completed"})


def project_classification(db, tender, version, result):
    from app.modules.catalog import materialized_facets

    selector = {"_id": tender["_id"], "current_version_id": version["_id"],
                "catalog_insight_input_hash": {"$ne": result["input_hash"]}}
    projection = db.tenders.find_one(selector, {"match_evidence_revision": 1})
    if projection is None:
        return
    current = read(db, tender, version)
    if not current or current["_id"] != result["_id"]:
        return
    db.tenders.update_one({**selector, "match_evidence_revision": projection.get("match_evidence_revision")},
                          {"$set": {"catalog_facets": materialized_facets(version.get("snapshot", {}), result["classification"]),
                                    "catalog_insight_input_hash": result["input_hash"], "match_evidence_revision": ObjectId()}})


def generate(db, tender, version):
    manifest = document_manifest(db, tender, version)
    run, fields = current_fields(db, version, manifest)
    prepared = None
    if not run:
        prepared = prepare(db, tender, version, manifest)
        run = publish(db, tender, version, prepared=prepared)
        fields = list(db.extracted_fields.find({"run_id": run["_id"]}).sort("key", 1))
    key, hashes = cache_key(version, manifest, run, fields)
    cached = db.tender_insights.find_one({**key, "status": "completed"})
    if cached:
        project_classification(db, tender, version, cached)
        return cached, True

    timestamp = now()
    token = ObjectId()
    try:
        job = db.tender_insights.find_one_and_update(
            {**key, "$or": [{"status": "failed"}, {"status": "processing", "lease_until": {"$lte": timestamp}}]},
            {"$setOnInsert": {"tender_id": tender["_id"], "is_demo": tender["is_demo"],
                              "classifier_version": CLASSIFIER_VERSION, "summarizer_version": SUMMARIZER_VERSION,
                              "extraction_run_id": run["_id"], "document_hashes": sorted(set(hashes.values())),
                              "created_at": timestamp},
             "$set": {"status": "processing", "lease_until": timestamp + timedelta(minutes=10),
                      "lease_token": token, "updated_at": timestamp}},
            upsert=True, return_document=ReturnDocument.AFTER,
        )
    except DuplicateKeyError:
        cached = db.tender_insights.find_one({**key, "status": "completed"})
        if cached:
            project_classification(db, tender, version, cached)
            return cached, True
        raise InsightBusy from None

    guard = {"_id": job["_id"], "lease_token": token}
    clear_lease = {"lease_token": "", "lease_until": ""}
    try:
        _, pages, incomplete = prepared if prepared is not None else prepare(db, tender, version, manifest)
        items = fragments(version.get("snapshot", {}), pages)
        classification = classify(items)
        summary = summarize(items, fields, incomplete)
        complete = db.tender_insights.find_one_and_update(
            guard, {"$set": {"status": "completed", "classification": classification, "summary": summary,
                              "updated_at": now()}, "$unset": clear_lease},
            return_document=ReturnDocument.AFTER,
        )
        if complete is None:
            raise InsightBusy
    except Exception:
        db.tender_insights.update_one(guard, {"$set": {"status": "failed", "updated_at": now()},
                                             "$unset": clear_lease})
        raise
    project_classification(db, tender, version, complete)
    return complete, False
