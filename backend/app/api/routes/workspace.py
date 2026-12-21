"""Indexed search, shortlist, deadline, and in-app alert endpoints."""

from datetime import date, timedelta
from typing import Annotated, Literal

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from pymongo import ReturnDocument

from app.api.deps import get_db, require_role
from app.api.routes.collection import identifier, public
from app.core.config import get_settings
from app.modules.business_profiles import get_profile
from app.modules.catalog import Search, search
from app.modules.collection.repository import now
from app.modules.matching.service import IST, visible
from app.modules.workspace import preferences, save, shortlist_rows
from app.schemas.auth import UserRole


def private(response: Response):
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(tags=["customer workspace"], dependencies=[Depends(private)])
actor = require_role(UserRole.CUSTOMER)
Page = Annotated[int, Query(ge=1, le=500)]
Limit = Annotated[int, Query(ge=1, le=100)]
Tracking = Literal["saved", "reviewing", "preparing", "submitted", "passed"]


class ShortlistEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    notes: str | None = Field(None, max_length=2000)
    tracking_status: Tracking | None = None
    mark_seen: bool = False

    @model_validator(mode="after")
    def validate_edit(self):
        if not self.model_dump(exclude_none=True, exclude_defaults=True):
            raise ValueError("Provide at least one shortlist change.")
        return self


class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reminder_days: list[Annotated[int, Field(strict=True, ge=0, le=90)]] = Field(max_length=12)
    match_threshold: int = Field(ge=0, le=100)


def owned(user, tender_id=None):
    query = {"user_id": ObjectId(user["id"]), "status": "active"}
    if tender_id is not None:
        query["tender_id"] = identifier(tender_id)
    return query


@router.get("/tenders")
def catalog(params: Annotated[Search, Query()], user: dict = Depends(actor), db=Depends(get_db)):
    business = get_profile(db, ObjectId(user["id"]))
    if business and business.get("status") != "active":
        business = None
    rows, total = search(db, params, business, get_settings().MATCH_WEIGHTS)
    return public({"items": rows, "total": total, "page": params.page, "limit": params.limit})


@router.get("/shortlists")
def list_shortlist(page: Page = 1, limit: Limit = 30, user: dict = Depends(actor), db=Depends(get_db)):
    query = owned(user)
    records = list(db.shortlists.find(query).sort([("created_at", -1), ("_id", -1)]).skip((page - 1)*limit).limit(limit))
    return public({"items": shortlist_rows(db, records, now()), "total": db.shortlists.count_documents(query),
                   "page": page, "limit": limit})


@router.get("/shortlists/{tender_id}")
def shortlist_status(tender_id: str, user: dict = Depends(actor), db=Depends(get_db)):
    row = db.shortlists.find_one(owned(user, tender_id))
    return public({"saved": row is not None, "notes": row.get("notes", "") if row else "",
                   "tracking_status": row.get("tracking_status", "saved") if row else None})


@router.put("/shortlists/{tender_id}")
def put_shortlist(tender_id: str, user: dict = Depends(actor), db=Depends(get_db)):
    tender = visible(db, identifier(tender_id))
    if not tender or not tender.get("current_version_id"):
        raise HTTPException(404, "Published tender does not exist.")
    row = save(db, ObjectId(user["id"]), tender)
    return {"saved": True, "tracking_status": row.get("tracking_status", "saved")}


@router.patch("/shortlists/{tender_id}")
def edit_shortlist(tender_id: str, payload: ShortlistEdit, user: dict = Depends(actor), db=Depends(get_db)):
    updates = payload.model_dump(exclude_none=True, exclude={"mark_seen"})
    if payload.mark_seen:
        tender = visible(db, identifier(tender_id))
        if tender and tender.get("current_version_id"):
            updates["version_seen"] = tender["current_version_id"]
    row = db.shortlists.find_one_and_update(owned(user, tender_id), {"$set": {**updates, "updated_at": now()}},
                                           return_document=ReturnDocument.AFTER)
    if row is None:
        raise HTTPException(404, "Tender is not on your shortlist.")
    return {"saved": True, "notes": row.get("notes", ""), "tracking_status": row.get("tracking_status", "saved")}


@router.delete("/shortlists/{tender_id}", status_code=204)
def remove_shortlist(tender_id: str, user: dict = Depends(actor), db=Depends(get_db)):
    db.shortlists.update_one(owned(user, tender_id), {"$set": {"status": "archived", "updated_at": now()}})


@router.get("/shortlists/{tender_id}/versions")
def shortlist_versions(tender_id: str, page: Page = 1, limit: Limit = 20,
                       user: dict = Depends(actor), db=Depends(get_db)):
    if db.shortlists.find_one(owned(user, tender_id), {"_id": 1}) is None:
        raise HTTPException(404, "Tender is not on your shortlist.")
    query = {"tender_id": identifier(tender_id), "is_demo": False}
    rows = list(db.tender_versions.find(query).sort("number", -1).skip((page-1)*limit).limit(limit + 1))
    result = []
    for i, revision in enumerate(rows[:limit]):
        snapshot = revision.get("snapshot", {})
        older = rows[i + 1].get("snapshot", {}) if i + 1 < len(rows) else {}
        changed = sorted(key for key in snapshot.keys() | older.keys() if snapshot.get(key) != older.get(key))
        result.append({"id": revision["_id"], "number": revision.get("number"), "created_at": revision["created_at"],
                       "changed_fields": changed, "source_url": snapshot.get("source_url"),
                       "submission_deadline": snapshot.get("submission_deadline"),
                       "deadline_precision": snapshot.get("field_status", {}).get("submission_deadline"),
                       "corrigendum_urls": snapshot.get("corrigendum_urls", [])})
    return public({"items": result, "page": page, "limit": limit, "total": db.tender_versions.count_documents(query)})


@router.get("/deadlines")
def deadlines(start: date | None = None, end: date | None = None, user: dict = Depends(actor), db=Depends(get_db)):
    stamp = now()
    today = stamp.astimezone(IST).date()
    if any(value is not None and not 1900 <= value.year <= 9998 for value in (start, end)):
        raise HTTPException(422, "Date year must be between 1900 and 9998.")
    start, end = start or today, end or (start or today) + timedelta(days=31)
    if end < start or (end - start).days > 93:
        raise HTTPException(422, "Select a deadline range of up to 94 calendar days.")
    rows = shortlist_rows(db, list(db.shortlists.find(owned(user))), stamp)
    events = [{**event, "tender_id": row["tender"]["id"], "title": row["tender"]["title"] or row["tender"]["external_id"]}
              for row in rows for event in row["events"]]
    events.sort(key=lambda item: (item["local_date"], item["at"] is None, str(item["at"]), item["tender_id"], item["kind"]))
    return public({"today": today.isoformat(), "timezone": "Asia/Kolkata",
                   "items": [item for item in events if start.isoformat() <= item["local_date"] <= end.isoformat()],
                   "upcoming": [item for item in events if not item["expired"] and not item["closed"]][:10],
                   "unverified": sum(row["tender"]["submission_date"] is None for row in rows)})


@router.get("/notification-preferences")
def get_preferences(user: dict = Depends(actor), db=Depends(get_db)):
    return preferences(db, ObjectId(user["id"]))


@router.put("/notification-preferences")
def put_preferences(payload: Preferences, user: dict = Depends(actor), db=Depends(get_db)):
    values = {"reminder_days": sorted(set(payload.reminder_days), reverse=True), "match_threshold": payload.match_threshold}
    db.notification_preferences.update_one({"_id": ObjectId(user["id"])},
                                           {"$set": {**values, "updated_at": now()}}, upsert=True)
    return values


@router.get("/notifications")
def notifications(page: Page = 1, limit: Limit = 30, unread_only: bool = False,
                  user: dict = Depends(actor), db=Depends(get_db)):
    owned_rows = {"user_id": ObjectId(user["id"]), "is_demo": False}
    unread = {**owned_rows, "is_read": False}
    query = unread if unread_only else owned_rows
    rows = db.notifications.find(query).sort([("created_at", -1), ("_id", -1)]).skip((page - 1)*limit).limit(limit)
    return public({"items": list(rows), "unread": db.notifications.count_documents(unread),
                   "page": page, "limit": limit, "total": db.notifications.count_documents(query)})


@router.patch("/notifications/{notification_id}/read", status_code=204)
def mark_notification_read(notification_id: str, user: dict = Depends(actor), db=Depends(get_db)):
    query = {"_id": identifier(notification_id), "user_id": ObjectId(user["id"]), "is_demo": False}
    stamp = now()
    row = db.notifications.update_one(
        {**query, "is_read": False},
        {"$set": {"status": "read", "is_read": True, "read_at": stamp, "updated_at": stamp}},
    )
    if not row.matched_count and db.notifications.find_one(query, {"_id": 1}) is None:
        raise HTTPException(404, "Notification does not exist.")
