"""Customer shortlist state, IST milestones, and in-app notifications."""

from datetime import date, datetime, time, timezone

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.modules.collection.repository import now
from app.modules.insights.summarization import selected
from app.modules.matching.service import DEAD_STATES, IST, load_evidence, metadata

DEFAULT_REMINDERS = [7, 3, 1]
DEFAULT_THRESHOLD = 60


def aware(value):
    return value.replace(tzinfo=value.tzinfo or timezone.utc)


def save(db, user_id, tender):
    stamp = now()
    key = {"user_id": user_id, "tender_id": tender["_id"]}
    baseline = tender.get("current_version_id")
    if baseline is None:
        raise ValueError("Tender version unavailable")
    # Reactivation preserves the customer's notes, but historical changes do not trigger retroactive alerts.
    initialized = {"version_seen": baseline, "version_notified": baseline}
    row = db.shortlists.find_one_and_update(
        {**key, "status": "archived"},
        {"$set": {"status": "active", "updated_at": stamp, **initialized}},
        return_document=ReturnDocument.AFTER,
    )
    if row:
        return row
    try:
        return db.shortlists.find_one_and_update(
            key, {"$setOnInsert": {"status": "active", "tracking_status": "saved", "notes": "", "is_demo": False,
                                   "created_at": stamp, "updated_at": stamp, **initialized}},
            upsert=True, return_document=ReturnDocument.AFTER,
        )
    except DuplicateKeyError:
        return db.shortlists.find_one(key)


def tender_rows(db, ids):
    query = {"_id": {"$in": list(ids)}, "is_demo": False, "status": {"$ne": "draft"}}
    return {row["_id"]: row for row in db.tenders.find(query)}


def clock_event(kind, deadline, precision, stamp):
    if not deadline:
        return None
    local = aware(deadline).astimezone(IST)
    days = (local.date() - stamp.astimezone(IST).date()).days
    expired = local < stamp if precision == "minute" else days < 0
    return {"kind": kind, "local_date": local.date().isoformat(), "at": local if precision == "minute" else None,
            "remaining_days": days, "expired": expired, "precision": precision}


def milestones(tender, package, stamp):
    item = metadata(tender, package, stamp)
    events = []
    if item["submission_date"]:
        at = item["submission_deadline"] or datetime.combine(
            date.fromisoformat(item["submission_date"]), time.min, IST
        )
        events.append(clock_event("submission", at, item["deadline_precision"], stamp))
    snapshot = package["version"].get("snapshot", {}) if package else tender
    fields = package["fields"] if package else {}
    for kind, key, raw in (("pre_bid", "pre_bid_meeting_date", None), ("opening", "bid_opening_date", "opening_date")):
        field = fields.get(key)
        candidate = selected(field) if field else None
        value = candidate.get("normalized_value") if candidate else None
        if value:
            try:
                at = datetime.fromisoformat(f"{value['date']}T{value.get('time', '00:00')}").replace(tzinfo=IST)
                events.append(clock_event(kind, at, value["precision"], stamp))
            except (KeyError, ValueError):
                continue
        elif raw and isinstance(snapshot.get(raw), datetime) and (
            not field or (field["status"] == "missing" and not field.get("review"))
        ):
            precision = "date" if snapshot.get("field_status", {}).get(raw) == "date_only" else "minute"
            events.append(clock_event(kind, snapshot[raw], precision, stamp))
    active = tender.get("status") not in DEAD_STATES
    return item, [{**event, "closed": not active} for event in events]


def shortlist_rows(db, records, stamp):
    tenders = tender_rows(db, (row["tender_id"] for row in records))
    packages = load_evidence(db, list(tenders.values()))
    results = []
    for row in records:
        tender = tenders.get(row["tender_id"])
        if tender:
            facts, events = milestones(tender, packages.get(tender["_id"]), stamp)
            changed = tender.get("current_version_id") != row.get("version_seen")
            results.append({
                "tender": facts, "notes": row.get("notes", ""), "tracking_status": row.get("tracking_status", "saved"),
                "tender_status": tender.get("status"), "saved_at": row["created_at"], "modified": changed, "events": events,
            })
    return results


def preferences(db, user_id):
    saved = db.notification_preferences.find_one({"_id": user_id}) or {}
    return {"reminder_days": saved.get("reminder_days", DEFAULT_REMINDERS),
            "match_threshold": saved.get("match_threshold", DEFAULT_THRESHOLD)}


def notify(db, user_id, tender, kind, key, title, body, stamp, version_id=None):
    query = {"user_id": user_id, "dedupe_key": key}
    values = {"tender_id": tender["_id"], "kind": kind, "title": title, "body": body,
              "is_demo": False, "is_read": False, "status": "sent", "scheduled_at": stamp,
              "created_at": stamp, "updated_at": stamp, "sent_at": stamp}
    if version_id:
        values["tender_version_id"] = version_id
    try:
        return db.notifications.update_one(query, {"$setOnInsert": values}, upsert=True).upserted_id is not None
    except DuplicateKeyError:
        return False


def shortlist_notifications(db, rows, stamp, new_check=lambda: True):
    tenders = tender_rows(db, (row["tender_id"] for row in rows))
    versions = load_evidence(db, list(tenders.values()))
    user_ids = list({row["user_id"] for row in rows})
    eligible_users = {item["_id"] for item in db.users.find(
        {"_id": {"$in": user_ids}, "is_active": True, "role": "customer"}, {"_id": 1},
    )}
    pref = {item["_id"]: item for item in db.notification_preferences.find({"_id": {"$in": user_ids}})}
    sent = 0
    for row in rows:
        if not new_check():
            break
        tender = tenders.get(row["tender_id"])
        if not tender or row["user_id"] not in eligible_users:
            continue
        item, events = milestones(tender, versions.get(tender["_id"]), stamp)
        user_id, tender_id = row["user_id"], tender["_id"]
        name = item["title"] or item["external_id"]
        current = tender.get("current_version_id")
        baseline = row.get("version_notified")
        if current and baseline != current:
            if baseline:
                version_pair = list(db.tender_versions.find({"_id": {"$in": [baseline, current]}, "tender_id": tender_id}))
                by_id = {value["_id"]: value.get("snapshot", {}) for value in version_pair}
                previous, updated = by_id.get(baseline, {}), by_id.get(current, {})
                # Report each unseen persisted revision, including intermediate corrigenda.
                previous_number = next((value.get("number", value.get("version_number", 0))
                                        for value in version_pair if value["_id"] == baseline), 0)
                newest_number = next((value.get("number", value.get("version_number", 0))
                                      for value in version_pair if value["_id"] == current), 0)
                revisions = list(db.tender_versions.find({
                    "tender_id": tender_id, "number": {"$gt": previous_number, "$lte": newest_number},
                }).sort("number").limit(50))
                if not revisions:
                    revisions = [{"_id": current, "snapshot": updated}]
                for revision in revisions:
                    if not new_check():
                        return sent
                    snapshot = revision["snapshot"]
                    new_links = set(snapshot.get("corrigendum_urls") or []) - set(previous.get("corrigendum_urls") or [])
                    alerts = []
                    if snapshot.get("status") == "cancelled" and previous.get("status") != "cancelled":
                        alerts.append(("cancellation", "Tender cancelled", f"{name} was marked cancelled."))
                    if new_links:
                        alerts.append(("corrigendum", "Corrigendum published", f"A corrigendum was added to {name}."))
                    for kind, title, body in alerts or [("modification", "Shortlisted tender updated", f"A new version of {name} is available.")]:
                        key = f"revision:{kind}:{tender_id}:{revision['_id']}"
                        sent += notify(db, user_id, tender, kind, key, title, body, stamp, revision["_id"])
                    previous = snapshot
                current = revisions[-1]["_id"]
            db.shortlists.update_one({"_id": row["_id"], "status": "active", "version_notified": baseline},
                                     {"$set": {"version_notified": current}})
        days = pref.get(user_id, {}).get("reminder_days", DEFAULT_REMINDERS)
        for event in events:
            if event["kind"] != "submission" or event["expired"] or event["closed"]:
                continue
            # Pick the next applicable configured threshold. The deadline itself forms the dedupe key.
            threshold = min((day for day in days if day >= event["remaining_days"]), default=None)
            if threshold is None:
                continue
            target = event["at"].isoformat() if event["at"] else event["local_date"]
            days_left = event["remaining_days"]
            body = f"{name} closes on {event['local_date']} IST. " + (
                "The deadline is today." if days_left == 0 else f"{days_left} calendar days remain."
            )
            sent += notify(db, user_id, tender, "deadline", f"deadline:{tender_id}:{target}:{threshold}",
                           "Submission deadline approaching", body, stamp, tender.get("current_version_id"))
    return sent
