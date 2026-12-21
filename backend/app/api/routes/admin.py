"""Administrative endpoints protected by admin RBAC."""

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.api.deps import get_db, require_role
from app.api.routes.collection import public
from app.schemas.auth import UserRole

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/automation/runs")
def automation_runs(
    page: int = Query(1, ge=1, le=500),
    limit: int = Query(30, ge=1, le=100),
    _admin_user: dict = Depends(require_role(UserRole.ADMIN)),
    db: Database = Depends(get_db),
):
    rows = db.automation_runs.find().sort([("started_at", -1), ("_id", -1)]).skip((page - 1) * limit).limit(limit)
    return public({"items": list(rows), "total": db.automation_runs.count_documents({}), "page": page, "limit": limit})


@router.get("/overview")
def admin_overview(
    _admin_user: dict = Depends(require_role(UserRole.ADMIN)),
    db: Database = Depends(get_db),
) -> dict:
    """Return high-level system counts for the admin console."""
    return {
        "users_count": db["users"].count_documents({}),
        "tenders_count": db["tenders"].count_documents({}),
        "demo_tenders_count": db["tenders"].count_documents({"is_demo": True}),
        "ingestion_jobs_count": db["collection_jobs"].count_documents({}),
    }
