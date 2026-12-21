"""Generate and inspect evidence-backed tender classification and summaries."""

from fastapi import APIRouter, Depends, HTTPException
from pymongo.database import Database

from app.api.deps import get_db, require_role
from app.api.routes.collection import identifier, public
from app.modules.insights.service import InsightBusy, generate, read
from app.schemas.auth import UserRole

router = APIRouter(prefix="/admin", tags=["tender insights"], dependencies=[Depends(require_role(UserRole.ADMIN))])


def tender_revision(db, tender_id, version_id):
    tender = db.tenders.find_one({"_id": identifier(tender_id)})
    if tender is None:
        raise HTTPException(404, "Tender does not exist.")
    revision = identifier(version_id) if version_id else tender.get("current_version_id")
    version = db.tender_versions.find_one({"_id": revision, "tender_id": tender["_id"]}) if revision else None
    if version is None:
        raise HTTPException(404, "Tender version does not exist.")
    return tender, version


@router.post("/tenders/{tender_id}/insights")
def generate_insights(tender_id: str, version_id: str | None = None, db: Database = Depends(get_db)) -> dict:
    try:
        result, cached = generate(db, *tender_revision(db, tender_id, version_id))
    except InsightBusy:
        raise HTTPException(409, "Insights for this evidence snapshot are being generated.") from None
    return public({**result, "cache_hit": cached})


@router.get("/tenders/{tender_id}/insights")
def read_insights(tender_id: str, version_id: str | None = None, db: Database = Depends(get_db)) -> dict:
    result = read(db, *tender_revision(db, tender_id, version_id))
    if result is None:
        raise HTTPException(404, "Insights have not been generated for the current evidence snapshot.")
    return public(result)
