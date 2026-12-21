"""Liveness and MongoDB readiness checks."""

from fastapi import APIRouter, Depends, Response
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.api.deps import get_db

router = APIRouter(tags=["health"])


@router.get("/health/live")
def liveness() -> dict[str, str]:
    return {"status": "ok", "service": "tenderlens-api"}


@router.get("/health", responses={503: {"description": "MongoDB unavailable"}})
@router.get("/health/ready", responses={503: {"description": "MongoDB unavailable"}})
def readiness(response: Response, db: Database = Depends(get_db)) -> dict[str, str]:
    try:
        db.command("ping")
    except PyMongoError:
        response.status_code = 503
        return {"status": "degraded", "service": "tenderlens-api", "database": "unavailable"}
    return {"status": "ok", "service": "tenderlens-api", "database": "connected"}
