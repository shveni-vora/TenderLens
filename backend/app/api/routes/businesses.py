"""Customer-only endpoints for the signed-in customer's business profile."""

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Response
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.api.deps import get_db, require_role
from app.modules.business_profiles import create_profile, get_profile, serialize_profile, update_profile
from app.schemas.auth import UserRole
from app.schemas.business import BusinessProfileInput, BusinessProfileResponse

router = APIRouter(prefix="/businesses", tags=["business profiles"])
require_customer = require_role(UserRole.CUSTOMER)


def profile_response(document: dict | None, response: Response) -> BusinessProfileResponse:
    if document is None:
        raise HTTPException(404, "Business profile does not exist.")
    response.headers["Cache-Control"] = "no-store"
    return serialize_profile(document)


@router.post("/me", response_model=BusinessProfileResponse, status_code=201)
def create_my_profile(
    payload: BusinessProfileInput,
    response: Response,
    user: dict = Depends(require_customer),
    db: Database = Depends(get_db),
) -> BusinessProfileResponse:
    try:
        document = create_profile(db, ObjectId(user["id"]), payload)
    except DuplicateKeyError:
        raise HTTPException(409, "A business profile already exists.") from None
    return profile_response(document, response)


@router.get("/me", response_model=BusinessProfileResponse)
def read_my_profile(
    response: Response, user: dict = Depends(require_customer), db: Database = Depends(get_db),
) -> BusinessProfileResponse:
    return profile_response(get_profile(db, ObjectId(user["id"])), response)


@router.put("/me", response_model=BusinessProfileResponse)
def update_my_profile(
    payload: BusinessProfileInput,
    response: Response,
    user: dict = Depends(require_customer),
    db: Database = Depends(get_db),
) -> BusinessProfileResponse:
    return profile_response(update_profile(db, ObjectId(user["id"]), payload), response)
