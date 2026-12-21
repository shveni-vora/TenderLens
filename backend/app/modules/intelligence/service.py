"""Publish deterministic extraction runs against immutable document-page generations."""

import json
from hashlib import sha256
from bson import ObjectId

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.modules.collection.repository import now
from app.modules.intelligence.engine import EvidencePage, extract
from app.modules.intelligence.rules import RULESET

PAGE_LIMIT = 150
CHARACTER_LIMIT = 1_000_000


def document_manifest(db, tender, version):
    """Resolve current generations without fetching page text."""
    jobs = list(db.document_jobs.find(
        {"tender_id": tender["_id"], "tender_version_id": version["_id"], "is_demo": tender["is_demo"]},
    ).sort("_id", 1))
    artifacts = {item["_id"]: item for item in db.tender_documents.find({
        "_id": {"$in": [job["document_id"] for job in jobs if job.get("document_id")]},
        "tender_id": tender["_id"], "is_demo": tender["is_demo"],
    })}
    return resolve_manifest(tender, version, jobs, artifacts)


def resolve_manifest(tender, version, jobs, documents):
    """Resolve the extraction identity from individually or jointly fetched records."""
    jobs_by_url = {job["source_url"]: job for job in jobs}
    expected = version.get("snapshot", {}).get("document_urls") or []
    entries = []
    artifacts = {}
    for url in sorted(set(expected)):
        job = jobs_by_url.get(url)
        artifact = None
        if job and job.get("status") in {"extracted", "requires_review"} and job.get("document_id"):
            artifact = documents.get(job["document_id"])
            if artifact and (artifact["tender_id"] != tender["_id"] or artifact["is_demo"] != tender["is_demo"]):
                artifact = None
        generation = artifact.get("extraction_id") if artifact else None
        entries.append({
            "source_url": url, "status": job["status"] if job else "undiscovered",
            "document_id": str(artifact["_id"]) if artifact else None,
            "extraction_id": str(generation) if generation else None,
        })
        if generation:
            artifacts[url] = artifact
    return entries, artifacts


def prepare(db, tender, version, manifest=None):
    """Read only approved page generations linked to this exact tender revision."""
    entries, artifacts = manifest if manifest is not None else document_manifest(db, tender, version)
    pages = []
    remaining_chars = CHARACTER_LIMIT
    seen = set()
    incomplete = not entries
    for entry in entries:
        url = entry["source_url"]
        artifact = artifacts.get(url)
        generation = artifact["extraction_id"] if artifact else None
        if not generation:
            incomplete = True
            continue
        if entry["status"] != "extracted":
            incomplete = True
        if artifact["_id"] in seen:
            continue
        seen.add(artifact["_id"])
        remaining = PAGE_LIMIT - len(pages)
        matches = list(db.document_pages.find(
            {"document_id": artifact["_id"], "extraction_id": generation, "has_text": True},
        ).sort("page_number").limit(remaining + 1))
        if not matches or len(matches) > remaining:
            incomplete = True
        for page in matches[:remaining]:
            if len(page["text"]) > remaining_chars:
                incomplete = True
                break
            remaining_chars -= len(page["text"])
            pages.append(EvidencePage(artifact["_id"], url, page["page_number"], page["text"],
                                      tuple(page["tables"]), tuple(page["headings"])))
    return entries, pages, incomplete


def extraction_key(version, inputs):
    fingerprint = sha256(json.dumps(inputs, sort_keys=True).encode("utf-8")).hexdigest()
    return {"tender_version_id": version["_id"], "extractor_version": f"{RULESET}:{fingerprint}"}


def publish(db, tender, version, *, prepared=None):
    if prepared is None:
        manifest = document_manifest(db, tender, version)
        cached = db.extraction_runs.find_one({**extraction_key(version, manifest[0]), "status": "completed"})
        if cached:
            return cached
        prepared = prepare(db, tender, version, manifest)
    inputs, pages, incomplete = prepared
    stamp = now()
    key = extraction_key(version, inputs)
    try:
        run = db.extraction_runs.find_one_and_update(
            key,
            {"$setOnInsert": {"tender_id": tender["_id"], "is_demo": tender["is_demo"],
                              "rule_version": RULESET, "status": "running", "inputs": inputs,
                              "incomplete_evidence": incomplete, "page_count": len(pages),
                              "created_at": stamp, "updated_at": stamp}},
            upsert=True, return_document=ReturnDocument.AFTER,
        )
    except DuplicateKeyError:
        run = db.extraction_runs.find_one(key)
    if run["status"] == "completed":
        return run
    try:
        for field in extract(pages, incomplete_evidence=incomplete):
            selector = {"run_id": run["_id"], "key": field["key"]}
            try:
                db.extracted_fields.update_one(
                    selector,
                    {"$setOnInsert": {**field, **key, "is_demo": tender["is_demo"],
                                      "created_at": stamp, "updated_at": stamp}},
                    upsert=True,
                )
            except DuplicateKeyError:
                if db.extracted_fields.find_one(selector, {"_id": 1}) is None:
                    raise
    except Exception:
        db.extraction_runs.update_one({"_id": run["_id"], "status": {"$ne": "completed"}},
                                     {"$set": {"status": "failed", "updated_at": now()}})
        raise
    completed = db.extraction_runs.find_one_and_update(
        {"_id": run["_id"]}, {"$set": {"status": "completed", "updated_at": now()}},
        return_document=ReturnDocument.AFTER,
    )
    db.tenders.update_one({"_id": tender["_id"], "current_version_id": version["_id"]},
                          {"$set": {"match_evidence_revision": ObjectId()}})
    return completed
