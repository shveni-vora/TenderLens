"""Document job lifecycle, artifact deduplication, and page evidence publication."""

import json
import os
import subprocess
import sys
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.config import Settings, get_settings
from app.modules.collection.repository import now
from app.modules.documents.download import (
    DocumentError, DownloadedPDF, download, storage_path, storage_root, valid_cached_pdf,
)

ACTIVE = ["download_pending", "downloaded", "processing"]
FINAL_ARTIFACT = {"extracted": "processed", "requires_review": "needs_review", "failed": "failed"}
LEASE_DURATION = timedelta(minutes=15)


class JobUnavailable(Exception):
    pass


def event(db: Database, job: dict, stage: str, issue: str | None = None) -> None:
    timestamp = now()
    db.processing_logs.insert_one({
        "job_id": job["_id"], "stage": "document_processing", "event": stage,
        "is_demo": job["is_demo"], "level": "warning" if issue else "info",
        "message": stage, "correlation_id": str(job["_id"]),
        "created_at": timestamp, "updated_at": timestamp,
        **({"failure_code": issue} if issue else {}),
    })


def discover(db: Database, tender: dict) -> list[dict]:
    jobs = []
    for url in sorted(set(tender.get("document_urls") or [])):
        if not isinstance(url, str) or len(url) > 2048:
            continue
        version = tender.get("current_version_id")
        identity = {"tender_id": tender["_id"], "source_url": url,
                    "tender_version_key": str(version) if version else "unversioned"}
        timestamp = now()
        update = {"$setOnInsert": {
            "status": "discovered", "is_demo": tender["is_demo"], "attempts": 0,
            "created_at": timestamp, "updated_at": timestamp,
        }}
        if version:
            update["$setOnInsert"]["tender_version_id"] = version
        try:
            job = db.document_jobs.find_one_and_update(
                identity, update, upsert=True, return_document=ReturnDocument.AFTER,
            )
        except DuplicateKeyError:
            job = db.document_jobs.find_one_and_update(identity, update, return_document=ReturnDocument.AFTER)
        jobs.append(job)
    return jobs


def extract_isolated(path: Path, settings: Settings) -> dict:
    with TemporaryDirectory(prefix="extract-", dir=path.parent) as work:
        result_path = Path(work) / "result.json"
        script = Path(__file__).with_name("extraction.py")
        env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP") if key in os.environ}
        try:
            subprocess.run(
                [sys.executable, "-I", str(script), str(path), str(result_path),
                 str(settings.DOCUMENT_MAX_PAGES), str(settings.DOCUMENT_MAX_CHARS_PER_PAGE),
                 str(settings.DOCUMENT_TABLE_PAGES), str(settings.DOCUMENT_SCAN_TEXT_THRESHOLD)],
                cwd=work, env=env, check=True, timeout=settings.DOCUMENT_PROCESS_TIMEOUT_SECONDS,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                **({"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}),
            )
            if result_path.stat().st_size > 64_000_000:
                raise DocumentError("pdf_extraction_output_limit")
            return json.loads(result_path.read_text(encoding="utf-8"))
        except subprocess.TimeoutExpired as exc:
            raise DocumentError("pdf_processing_timeout", retryable=True) from exc
        except (subprocess.CalledProcessError, OSError, ValueError) as exc:
            raise DocumentError("pdf_worker_failed", retryable=True) from exc


def obtain_pdf(db: Database, job: dict, settings: Settings) -> tuple[dict, Path]:
    if job["is_demo"]:
        raise DocumentError("demo_download_disabled")
    prior = db.tender_documents.find_one({"_id": job["document_id"]}) if job.get("document_id") else None
    root = storage_root(settings)
    prior_issues = prior.get("result", {}).get("issues", []) if prior else []
    if prior and "corrupted_pdf" not in prior_issues and valid_cached_pdf(
        storage_path(root, prior["sha256"]), prior["sha256"],
    ):
        return prior, storage_path(root, prior["sha256"])
    received = download(job["source_url"], settings)
    artifact = upsert_artifact(db, job, received)
    return artifact, storage_path(root, received.sha256)


def upsert_artifact(db: Database, job: dict, pdf: DownloadedPDF) -> dict:
    identity = {"tender_id": job["tender_id"], "file_hash": pdf.sha256}
    timestamp = now()
    update = {
        "$set": {"sha256": pdf.sha256, "storage_key": pdf.storage_key, "size_bytes": pdf.size_bytes,
                 "updated_at": timestamp},
        "$setOnInsert": {"source_url": job["source_url"], "kind": "other", "status": "stored",
                         "document_ref": pdf.storage_key, "created_at": timestamp, "is_demo": job["is_demo"]},
        "$addToSet": {"source_urls": job["source_url"]},
    }
    try:
        return db.tender_documents.find_one_and_update(
            identity, update, upsert=True, return_document=ReturnDocument.AFTER,
        )
    except DuplicateKeyError:
        return db.tender_documents.find_one_and_update(identity, update, return_document=ReturnDocument.AFTER)


def extract_artifact(db: Database, job: dict, artifact: dict, path: Path, settings: Settings) -> dict:
    if artifact.get("extraction_id") and artifact.get("result", {}).get("status") in {"extracted", "requires_review"}:
        return artifact["result"]
    timestamp = now()
    attempt = job["lease_token"]
    claimed = db.tender_documents.find_one_and_update(
        {"_id": artifact["_id"], "$or": [
            {"status": {"$in": ["stored", "failed"]}},
            {"status": "processing", "extraction_lease_until": {"$lte": timestamp}},
        ]},
        {"$set": {"status": "processing", "extraction_lease_until": timestamp + LEASE_DURATION,
                  "extraction_lease_token": attempt, "updated_at": timestamp}},
        return_document=ReturnDocument.AFTER,
    )
    if claimed is None:
        latest = db.tender_documents.find_one({"_id": artifact["_id"]})
        if latest and latest.get("extraction_id") and latest.get("result", {}).get("status") in {
            "extracted", "requires_review",
        }:
            return latest["result"]
        raise DocumentError("duplicate_artifact_busy", retryable=True)
    guard = {"_id": artifact["_id"], "extraction_lease_token": attempt}
    result = {"status": "failed", "issues": ["pdf_worker_failed"], "page_count": None, "pages_stored": 0, "text_pages": 0}
    published = False
    try:
        extraction = extract_isolated(path, settings)
        pages = extraction["pages"]
        timestamp = now()
        for offset in range(0, len(pages), 10):
            db.document_pages.insert_many([
                {**page, "document_id": artifact["_id"], "extraction_id": attempt,
                 "created_at": timestamp, "updated_at": timestamp} for page in pages[offset:offset + 10]
            ])
        result = {key: extraction[key] for key in ("status", "page_count", "issues")}
        result.update(pages_stored=len(pages), text_pages=sum(page["has_text"] for page in pages))
        published = True
        return result
    except DocumentError as exc:
        result["issues"] = [exc.code]
        raise
    finally:
        fields = {"status": FINAL_ARTIFACT[result["status"]], "updated_at": now(), "result": result}
        if published:
            fields["extraction_id"] = attempt
        db.tender_documents.update_one(guard, {
            "$set": fields, "$unset": {"extraction_lease_until": "", "extraction_lease_token": ""},
        })


def claim_job(db: Database, job_id: ObjectId, retry: bool) -> dict:
    timestamp = now()
    state = (
        {"$or": [{"status": "failed"}, {"status": {"$in": ACTIVE}, "lease_until": {"$lte": timestamp}}]}
        if retry else {"status": "discovered"}
    )
    job = db.document_jobs.find_one_and_update(
        {"_id": job_id, **state},
        {"$set": {"status": "download_pending", "lease_token": ObjectId(),
                  "lease_until": timestamp + LEASE_DURATION, "updated_at": timestamp},
         "$inc": {"attempts": 1}, "$unset": {"error_code": "", "finished_at": "", "result": ""}},
        return_document=ReturnDocument.AFTER,
    )
    if job is None:
        raise JobUnavailable
    return job


def process(db: Database, job_id: ObjectId, *, retry: bool = False, settings: Settings | None = None) -> dict:
    settings = settings or get_settings()
    job = claim_job(db, job_id, retry)
    guard = {"_id": job_id, "lease_token": job["lease_token"]}

    def transition(status: str, **fields) -> None:
        updated = db.document_jobs.update_one(guard, {"$set": {"status": status, "updated_at": now(), **fields}})
        if not updated.matched_count:
            raise JobUnavailable
        event(db, job, status)

    outcome = {"status": "failed", "error_code": "document_processing_error", "retryable": True}
    try:
        event(db, job, "download_pending")
        artifact, path = obtain_pdf(db, job, settings)
        transition("downloaded", document_id=artifact["_id"])
        transition("processing")
        result = extract_artifact(db, job, artifact, path, settings)
        outcome = {"status": result["status"], "result": result, "retryable": False}
        if result["issues"]:
            outcome["error_code"] = result["issues"][0]
    except DocumentError as exc:
        outcome = {"status": "failed", "error_code": exc.code, "retryable": exc.retryable}
    finally:
        finished = now()
        updated = db.document_jobs.update_one(guard, {
            "$set": {**outcome, "updated_at": finished, "finished_at": finished},
            "$unset": {"lease_until": "", "lease_token": ""},
        })
        if updated.matched_count:
            db.tenders.update_one({"_id": job["tender_id"], "current_version_id": job.get("tender_version_id")},
                                  {"$set": {"match_evidence_revision": ObjectId()}})
            event(db, job, outcome["status"], outcome.get("error_code"))
    return db.document_jobs.find_one({"_id": job_id})
