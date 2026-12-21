"""Business profile persistence with owner-scoped queries."""

from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum

from bson import Decimal128, ObjectId
from pymongo import ReturnDocument
from pymongo.database import Database

from app.schemas.business import BusinessProfileInput, BusinessProfileResponse


def document_timestamp() -> datetime:
    now = datetime.now(timezone.utc)
    return now.replace(microsecond=now.microsecond // 1000 * 1000)


def to_document(payload: BusinessProfileInput) -> dict:
    values = payload.model_dump(exclude_none=True)
    for name, value in values.items():
        if isinstance(value, Decimal):
            values[name] = Decimal128(value)
        elif isinstance(value, Enum):
            values[name] = value.value
    return values


def serialize_profile(document: dict) -> BusinessProfileResponse:
    fields = {
        name: value.to_decimal() if isinstance(value, Decimal128) else value
        for name, value in document.items()
        if name in BusinessProfileInput.model_fields
    }
    fields.setdefault("name", document.get("company_name"))
    return BusinessProfileResponse(
        **fields,
        id=str(document["_id"]),
        created_at=document["created_at"].replace(tzinfo=timezone.utc),
        updated_at=(document.get("updated_at") or document["created_at"]).replace(tzinfo=timezone.utc),
    )


def create_profile(db: Database, user_id: ObjectId, payload: BusinessProfileInput) -> dict:
    now = document_timestamp()
    document = {
        **to_document(payload), "user_id": user_id, "status": "active", "created_at": now, "updated_at": now,
    }
    db.businesses.insert_one(document)
    return document


def get_profile(db: Database, user_id: ObjectId) -> dict | None:
    return db.businesses.find_one({"user_id": user_id})


def update_profile(db: Database, user_id: ObjectId, payload: BusinessProfileInput) -> dict | None:
    values = to_document(payload)
    update = {"$set": {**values, "updated_at": document_timestamp(), "status": "active"}}
    omitted = BusinessProfileInput.model_fields.keys() - values.keys()
    if omitted:
        update["$unset"] = dict.fromkeys(omitted, "")
    return db.businesses.find_one_and_update(
        {"user_id": user_id}, update, return_document=ReturnDocument.AFTER,
    )
