"""Administrator review of document extraction, conflicts, and supporting evidence."""

from typing import Annotated, Literal

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator
from pymongo import ReturnDocument
from pymongo.database import Database

from app.api.deps import get_db, require_role
from app.api.routes.collection import identifier, public
from app.modules.collection.repository import now
from app.modules.intelligence.service import publish
from app.schemas.auth import UserRole

admin = require_role(UserRole.ADMIN)
router = APIRouter(prefix="/admin", tags=["extraction review"], dependencies=[Depends(admin)])


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["accept_candidate", "requires_review", "reject"]
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    candidate_id: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{24}$")] | None = None

    @model_validator(mode="after")
    def check_selection(self):
        if (self.action == "accept_candidate") != (self.candidate_id is not None):
            raise ValueError("A candidate must be selected only when accepting it.")
        return self


@router.post("/tenders/{tender_id}/extraction-runs", status_code=201)
def run_extraction(tender_id: str, version_id: str | None = None, db: Database = Depends(get_db)) -> dict:
    tender = db.tenders.find_one({"_id": identifier(tender_id)})
    if tender is None:
        raise HTTPException(404, "Tender does not exist.")
    version_key = identifier(version_id) if version_id else tender.get("current_version_id")
    version = db.tender_versions.find_one({"_id": version_key, "tender_id": tender["_id"]}) if version_key else None
    if version is None:
        raise HTTPException(404, "Tender version does not exist.")
    return public(publish(db, tender, version))


@router.get("/extraction-runs")
def extraction_runs(
    tender_id: str | None = None, limit: Annotated[int, Query(ge=1, le=100)] = 20, db: Database = Depends(get_db),
) -> list[dict]:
    query = {"tender_id": identifier(tender_id)} if tender_id is not None else {}
    return public(list(db.extraction_runs.find(query).sort([("created_at", -1), ("_id", -1)]).limit(limit)))


@router.get("/extraction-runs/{run_id}")
def extraction_run(run_id: str, db: Database = Depends(get_db)) -> dict:
    run = db.extraction_runs.find_one({"_id": identifier(run_id)})
    if run is None:
        raise HTTPException(404, "Extraction run does not exist.")
    return public(run)


@router.get("/extraction-runs/{run_id}/fields")
def fields(
    run_id: str, status: Literal["found", "missing", "not_applicable", "conflict", "needs_review"] | None = None,
    db: Database = Depends(get_db),
) -> list[dict]:
    run = extraction_run(run_id, db)
    if run["status"] != "completed":
        raise HTTPException(409, "Extraction results have not been published.")
    query = {"run_id": identifier(run_id)}
    if status:
        query["status"] = status
    return public(list(db.extracted_fields.find(query).sort("key", 1)))


@router.patch("/extraction-runs/{run_id}/fields/{field_key}/review")
def review_field(
    run_id: str, field_key: str, payload: Review, user: dict = Depends(admin), db: Database = Depends(get_db),
) -> dict:
    run = extraction_run(run_id, db)
    if run["status"] != "completed":
        raise HTTPException(409, "Extraction results have not been published.")
    query = {"run_id": identifier(run_id), "key": field_key}
    stamp = now()
    review = {**payload.model_dump(), "reviewer_id": ObjectId(user["id"]), "reviewed_at": stamp}
    if payload.candidate_id:
        candidate = {"candidate_id": payload.candidate_id, "validation_status": {"$in": ["found", "not_applicable"]}}
        query["candidates"] = {"$elemMatch": candidate}
    field = db.extracted_fields.find_one_and_update(
        query, {"$set": {"review": review, "updated_at": stamp},
                "$push": {"review_history": {"$each": [review], "$slice": -100}}},
        return_document=ReturnDocument.AFTER,
    )
    if field is None:
        if payload.candidate_id and db.extracted_fields.find_one({"run_id": identifier(run_id), "key": field_key}):
            raise HTTPException(422, "Only a validated candidate from this field can be accepted.")
        raise HTTPException(404, "Extraction field does not exist.")
    db.tenders.update_one({"_id": ObjectId(run["tender_id"]), "current_version_id": ObjectId(run["tender_version_id"])},
                          {"$set": {"match_evidence_revision": ObjectId()}})
    return public(field)
