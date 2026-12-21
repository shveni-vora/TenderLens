"""Collection runs, source health, and persistent run reports."""

from collections import Counter
from datetime import timedelta
from itertools import islice

from bson import ObjectId
from pydantic import ValidationError
from pymongo import ReturnDocument
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.config import get_settings
from app.modules.collection.adapters import IncrementalAdapter, Source, SourceAdapter
from app.modules.collection.models import RawTender, normalize
from app.modules.collection.repository import now, persist
from app.modules.collection.transport import CollectionError


class SourceBusy(Exception):
    pass


def get_source(db: Database, source: Source) -> dict:
    selector = {"$or": [{"code": source.code}, {"slug": source.code}]}
    fields = {"code": source.code, "slug": source.code, "name": source.name, "base_url": source.base_url,
              "classification": source.capability, "access_mode": "manual"}
    try:
        return db.data_sources.find_one_and_update(
            selector,
            {"$set": {**fields, "updated_at": now()},
             "$setOnInsert": {"created_at": now(), "status": "enabled"}},
            upsert=True, return_document=ReturnDocument.AFTER,
        )
    except DuplicateKeyError:
        return db.data_sources.find_one(selector)


def run_job(
    db: Database, source: Source, adapter: SourceAdapter, *, limit: int, mode: str, is_demo: bool = False,
) -> dict:
    stored = get_source(db, source)
    started = now()
    job_id = ObjectId()
    source_id = stored["_id"]
    # Each supported run is bounded well below the lease interval. Recover an abandoned job on the next run.
    selector = {"_id": source_id, "$or": [{"lease_until": {"$exists": False}}, {"lease_until": {"$lte": started}}]}
    lease_fields = {"lease_until": started + timedelta(hours=1), "active_job": job_id}
    if mode in {"access_probe", "public_connector", "authorized_feed"}:
        earliest = started - timedelta(seconds=get_settings().COLLECTION_INTERVAL_SECONDS)
        selector = {"$and": [selector, {"$or": [
            {"last_network_finished": {"$exists": False}}, {"last_network_finished": {"$lte": earliest}},
        ]}]}
    lease = db.data_sources.find_one_and_update(
        selector,
        {"$set": lease_fields},
        return_document=ReturnDocument.BEFORE,
    )
    if lease is None:
        raise SourceBusy
    old_job = lease.get("active_job")
    incremental = not is_demo and mode in {"public_connector", "authorized_feed"} and isinstance(adapter, IncrementalAdapter)
    cursor = lease.get("collection_cursor") if incremental else None
    counters = Counter(inserted=0, updated=0, duplicates=0, failed_records=0)
    missing = Counter()
    status, failure = "succeeded", None
    job = {
        "_id": job_id, "source_id": source_id, "source_code": source.code,
        "run_key": str(job_id), "mode": mode, "is_demo": is_demo, "status": "running",
        "created_at": started, "updated_at": started, "started_at": started,
    }

    def log(event: str, level: str = "info", **details) -> None:
        stamp = now()
        db.processing_logs.insert_one({
            "job_id": job_id, "stage": "collection", "event": event, "is_demo": is_demo,
            "level": level, "message": event, "correlation_id": str(job_id),
            "created_at": stamp, "updated_at": stamp, **details,
        })

    try:
        if old_job:
            db.collection_jobs.update_one(
                {"_id": old_job, "status": "running"},
                {"$set": {"status": "failed", "failure_code": "run_interrupted",
                          "finished_at": started, "updated_at": started}},
            )
        db.collection_jobs.insert_one(job)
        log("run_started")
        stream = adapter.incremental_records(limit=limit, cursor=cursor) if incremental else adapter.records(limit=limit)
        # A probe executes its access check with a zero record allowance.
        for row, record in enumerate(islice(stream, limit), 1):
            try:
                if record.failure_code or record.data is None:
                    raise CollectionError(record.failure_code or "empty_record")
                normalized = normalize(RawTender.model_validate(record.data))
                result = persist(db, stored, normalized, is_demo, now())
            except (ValidationError, CollectionError, DuplicateKeyError) as exc:
                counters["failed_records"] += 1
                code = exc.code if isinstance(exc, CollectionError) else (
                    "legacy_identity_conflict" if isinstance(exc, DuplicateKeyError) else "invalid_record"
                )
                log("record_rejected", "warning", row=row, failure_code=code)
                continue
            counters[result] += 1
            if incremental and record.cursor is not None:
                cursor = record.cursor
            missing.update(field for field, state in normalized["field_status"].items()
                           if state in {"missing", "unrecognized"})
            db.collection_jobs.update_one(
                {"_id": job_id},
                {"$set": {**counters, "missing_fields": dict(missing), "updated_at": now()}},
            )
        if counters["failed_records"]:
            status = "partial" if counters["inserted"] + counters["updated"] + counters["duplicates"] else "failed"
            failure = "record_errors"
    except CollectionError as exc:
        status, failure = ("blocked_by_portal" if exc.blocked else "failed"), exc.code
    except Exception:
        status, failure = "failed", "internal_collection_error"
        raise
    finally:
        finished = now()
        outcome = {
            "status": status, "updated_at": finished, "finished_at": finished,
            "records_ingested": counters["inserted"] + counters["updated"],
            **counters, "missing_fields": dict(sorted(missing.items())),
        }
        if failure:
            outcome["failure_code"] = failure
        try:
            db.collection_jobs.update_one({"_id": job_id}, {"$set": outcome})
            log("run_finished", "warning" if failure else "info", **({"failure_code": failure} if failure else {}))
        finally:
            source_state = {"updated_at": finished, "last_run_at": finished, "last_run_status": status,
                            "last_run_mode": mode,
                            "last_failure_code": failure, "last_job": job_id}
            if status == "succeeded" and not is_demo and mode != "access_probe":
                source_state["last_success_at"] = finished
                if incremental and cursor is not None:
                    source_state["collection_cursor"] = cursor
            if mode == "access_probe":
                source_state.update(last_probe_status=status, last_probe_at=finished, last_probe_failure_code=failure)
            if mode in {"access_probe", "public_connector", "authorized_feed"}:
                source_state["last_network_finished"] = finished
            db.data_sources.update_one(
                {"_id": source_id, "active_job": job_id},
                {"$set": source_state, "$unset": {"lease_until": "", "active_job": ""}},
            )
    return {**job, **outcome}
