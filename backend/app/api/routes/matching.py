"""Customer-owned recommendation and tender match endpoints."""

from typing import Annotated, Literal
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pymongo.database import Database

from app.api.deps import get_db, require_role
from app.api.routes.collection import identifier, public
from app.core.config import get_settings
from app.modules.business_profiles import get_profile
from app.modules.matching.service import recommendations, score_all, visible
from app.schemas.auth import UserRole

router = APIRouter(tags=["matching"])
customer = require_role(UserRole.CUSTOMER)
Eligibility = Literal["meets_verified_requirements", "does_not_meet_requirements", "requires_verification"]


def business_for(db, user):
    profile = get_profile(db, ObjectId(user["id"]))
    return profile if profile and profile.get("status") == "active" else None


@router.get("/matches")
def list_matches(
    response: Response, min_score: Annotated[float, Query(ge=0, le=100)] = 0,
    eligibility: Eligibility | None = None, include_expired: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    user: dict = Depends(customer), db: Database = Depends(get_db),
) -> dict:
    response.headers["Cache-Control"] = "no-store"
    business = business_for(db, user)
    if not business:
        return {"items": [], "candidate_count": 0, "candidate_window_limited": False, "profile_required": True}
    return public(recommendations(db, business, get_settings(), include_expired=include_expired,
                                  minimum=min_score, eligibility=eligibility, limit=limit))


@router.get("/tenders/{tender_id}/match")
def tender_match(tender_id: str, response: Response, user: dict = Depends(customer), db: Database = Depends(get_db)) -> dict:
    response.headers["Cache-Control"] = "no-store"
    tender = visible(db, identifier(tender_id))
    if tender is None:
        raise HTTPException(404, "Tender does not exist.")
    business = business_for(db, user)
    item, = score_all(db, [tender], business, get_settings())
    return public({**item, "profile_required": business is None})
