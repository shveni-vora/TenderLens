"""Bounded automation jobs. Source restrictions remain authoritative."""

from collections import Counter
from datetime import timedelta

from bson import ObjectId
from pymongo.errors import PyMongoError

from app.modules.collection.adapters import NETWORK_ADAPTERS, SOURCES
from app.modules.collection.repository import now
from app.modules.collection.service import SourceBusy, run_job
from app.modules.documents.service import JobUnavailable, discover, process
from app.modules.insights.service import InsightBusy, generate
from app.modules.matching.eligibility import FAILS
from app.modules.matching.service import recommendations
from app.modules.workspace import aware, notify, preferences, shortlist_notifications, tender_rows

BATCH_SIZE = 20


def collection_tick(db, settings, lease):
    counts = Counter()
    for code, adapter in NETWORK_ADAPTERS.items():
        if adapter.mode not in {"public_connector", "authorized_feed"} or not adapter.enabled():
            continue
        if not lease.active():
            break
        response = (db.data_sources.find_one({"slug": code}, {"status": 1}) or {}).get("status")
        if response in {"disabled", "paused"}:
            continue
        counts["sources_checked"] += 1
        try:
            job = run_job(db, SOURCES[code], adapter.factory(), limit=settings.SCHEDULE_COLLECTION_LIMIT,
                          mode=adapter.mode)
            counts["records_changed"] += job["records_ingested"]
            if job["status"] != "succeeded":
                counts["failed"] += 1
        except SourceBusy:
            counts["deferred"] += 1
        except PyMongoError:
            counts["failed"] += 1
    if not counts["sources_checked"]:
        counts["no_permitted_sources"] = 1
    return dict(counts)


def cycle(db, lease, collection, query, limit=BATCH_SIZE):
    cursor = lease.cursor()
    if cursor is not None:
        rows = list(db[collection].find({**query, "_id": {"$gt": cursor}}).sort("_id").limit(limit))
        if rows:
            return rows
        lease.checkpoint(None)
    return list(db[collection].find(query).sort("_id").limit(limit))


def document_tick(db, settings, lease):
    counts = Counter()
    for tender in cycle(db, lease, "tenders", {"is_demo": False, "status": {"$ne": "draft"},
                                                "current_version_id": {"$type": "objectId"}}):
        if not lease.active():
            break
        try:
            version = db.tender_versions.find_one({"_id": tender["current_version_id"], "tender_id": tender["_id"]})
            if version is None:
                continue
            jobs = discover(db, tender)
            for job in jobs:
                if not lease.active():
                    break
                retry = (
                    job["status"] == "failed" and job.get("retryable") and job.get("attempts", 0) < 3
                ) or (
                    job["status"] in {"download_pending", "downloaded", "processing"}
                    and job.get("lease_until") and aware(job["lease_until"]) <= now()
                )
                if job["status"] == "discovered" or retry:
                    try:
                        output = process(db, job["_id"], retry=bool(retry), settings=settings)
                        counts["documents_attempted"] += 1
                        counts["failed"] += output["status"] == "failed"
                    except JobUnavailable:
                        counts["deferred"] += 1
                if counts["documents_attempted"] >= settings.SCHEDULE_DOCUMENT_LIMIT:
                    break
            if not lease.active():
                break
            _, cached = generate(db, tender, version)
            counts["cached_insights" if cached else "new_insights"] += 1
        except InsightBusy:
            counts["deferred"] += 1
        except (PyMongoError, RuntimeError, OSError):
            counts["failed"] += 1
        finally:
            lease.checkpoint(tender["_id"])
        if counts["documents_attempted"] >= settings.SCHEDULE_DOCUMENT_LIMIT:
            break
    return dict(counts)


def recommendation_tick(db, settings, lease):
    stamp = now()
    counts = Counter()
    for business in cycle(db, lease, "businesses", {"status": "active"}):
        if not lease.active():
            break
        user = db.users.find_one({"_id": business["user_id"], "role": "customer", "is_active": True},
                                 {"created_at": 1})
        try:
            if not user:
                continue
            threshold = preferences(db, business["user_id"])["match_threshold"]
            recommendations(db, business, settings, include_expired=False, minimum=0, eligibility=None, limit=1)
            counts["profiles_refreshed"] += 1
            cutoff = max(aware(user["created_at"]), stamp - timedelta(days=settings.SCHEDULE_MATCH_LOOKBACK_DAYS))
            result = recommendations(db, business, settings, include_expired=False, minimum=threshold,
                                     eligibility=None, limit=settings.MATCH_CANDIDATE_LIMIT, discovered_since=cutoff)
            candidates = {entry["tender"]["id"]: entry for entry in result["items"]
                          if entry["match"]["eligibility"]["status"] != FAILS}
            tenders = tender_rows(db, (ObjectId(key) for key in candidates))
            for tender_id, tender in tenders.items():
                if not lease.active():
                    break
                if not tender.get("created_at") or aware(tender["created_at"]) < cutoff:
                    continue
                entry = candidates[str(tender_id)]
                title = "New tender relevant to your business"
                body = f"{tender.get('title') or tender['external_id']} has a relevance score of {entry['match']['relevance']['score']:g}/100."
                counts["notifications"] += notify(db, business["user_id"], tender, "match", f"new:{tender_id}",
                                                    title, body, stamp, tender.get("current_version_id"))
        except PyMongoError:
            counts["failed"] += 1
        finally:
            lease.checkpoint(business["_id"])
    return dict(counts)


def reminder_tick(db, settings, lease):
    rows = cycle(db, lease, "shortlists", {"status": "active", "is_demo": False}, settings.SCHEDULE_SHORTLIST_BATCH_SIZE)
    sent = shortlist_notifications(db, rows, now(), lease.active)
    if rows and lease.active():
        lease.checkpoint(rows[-1]["_id"])
    return {"shortlists_checked": len(rows), "notifications": sent}


TASKS = {"collection": collection_tick, "documents": document_tick,
         "recommendations": recommendation_tick, "reminders": reminder_tick}
