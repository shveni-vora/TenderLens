"""Administrative collection triggers and monitoring."""

from typing import Annotated

from bson import Decimal128, ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo.database import Database

from app.api.deps import get_db, require_role
from app.modules.collection.adapters import ManualAdapter, NETWORK_ADAPTERS, SOURCES
from app.modules.collection.models import ManualImport
from app.modules.collection.service import SourceBusy, run_job
from app.schemas.auth import UserRole

router = APIRouter(prefix="/admin", tags=["collection"], dependencies=[Depends(require_role(UserRole.ADMIN))])
Limit = Annotated[int, Query(ge=1, le=100)]


def public(document):
    if isinstance(document, ObjectId):
        return str(document)
    if isinstance(document, Decimal128):
        return str(document.to_decimal())
    if isinstance(document, dict):
        return {("id" if key == "_id" else key): public(value) for key, value in document.items()}
    if isinstance(document, list):
        return [public(item) for item in document]
    return document


def require_source(code: str):
    source = SOURCES.get(code)
    if source is None:
        raise HTTPException(404, "Unknown data source.")
    return source


def identifier(value: str) -> ObjectId:
    if not ObjectId.is_valid(value):
        raise HTTPException(404, "Record does not exist.")
    return ObjectId(value)


def execute(db: Database, source, adapter, **parameters):
    try:
        return public(run_job(db, source, adapter, **parameters))
    except SourceBusy:
        raise HTTPException(409, "The source is running a job or waiting for its request interval.") from None


def network_enabled(code: str, mode: str) -> bool:
    adapter = NETWORK_ADAPTERS.get(code)
    return bool(adapter and adapter.mode == mode and adapter.enabled())


@router.get("/sources")
def sources(db: Database = Depends(get_db)) -> list[dict]:
    monitor_fields = {
        "code": 1, "last_run_at": 1, "last_run_status": 1, "last_run_mode": 1, "last_failure_code": 1,
        "last_success_at": 1, "last_job": 1, "last_probe_status": 1, "last_probe_at": 1,
        "last_probe_failure_code": 1, "active_job": 1, "lease_until": 1,
    }
    stored = {item["code"]: item for item in db.data_sources.find({"code": {"$in": list(SOURCES)}}, monitor_fields)}
    return [
        public({
            "code": source.code, "name": source.name, "base_url": source.base_url,
            "capability": source.capability, "automation_enabled": network_enabled(source.code, "public_connector"),
            "access_probe_enabled": network_enabled(source.code, "access_probe"),
            "operator_import_supported": source.capability != "unsupported_live",
            **stored.get(source.code, {}),
        })
        for source in SOURCES.values()
    ]


@router.post("/tenders/import", status_code=201)
def import_tenders(
    payload: ManualImport, source_code: str, db: Database = Depends(get_db),
) -> dict:
    source = require_source(source_code)
    if source.capability == "unsupported_live":
        raise HTTPException(409, "This source is outside the live tender collection scope.")
    return execute(db, source, ManualAdapter(payload.records), limit=len(payload.records),
                   mode="demo" if payload.is_demo else "manual", is_demo=payload.is_demo)


@router.post("/jobs/{source_code}/run", status_code=201)
def run_source(source_code: str, db: Database = Depends(get_db)) -> dict:
    source = require_source(source_code)
    adapter = NETWORK_ADAPTERS.get(source.code)
    if adapter is None or not adapter.enabled():
        raise HTTPException(409, "No enabled network adapter for this source. See the source capabilities.")
    limit = 0 if adapter.mode == "access_probe" else 25
    return execute(db, source, adapter.factory(), limit=limit, mode=adapter.mode)


@router.get("/jobs")
def jobs(source_code: str | None = None, limit: Limit = 20, db: Database = Depends(get_db)) -> list[dict]:
    if source_code is not None:
        require_source(source_code)
    query = {"source_code": source_code} if source_code is not None else {}
    return public(list(db.collection_jobs.find(query).sort([("created_at", -1), ("_id", -1)]).limit(limit)))


@router.get("/jobs/{job_id}")
def job(job_id: str, db: Database = Depends(get_db)) -> dict:
    item = db.collection_jobs.find_one({"_id": identifier(job_id)})
    if item is None:
        raise HTTPException(404, "Collection job does not exist.")
    return public(item)


@router.get("/jobs/{job_id}/logs")
def job_logs(job_id: str, limit: Limit = 50, db: Database = Depends(get_db)) -> list[dict]:
    job_oid = identifier(job_id)
    if db.collection_jobs.find_one({"_id": job_oid}, {"_id": 1}) is None:
        raise HTTPException(404, "Collection job does not exist.")
    return public(list(db.processing_logs.find({"job_id": job_oid}).sort(
        [("created_at", -1), ("_id", -1)],
    ).limit(limit)))


@router.get("/tenders/{tender_id}/versions")
def versions(tender_id: str, limit: Limit = 20, db: Database = Depends(get_db)) -> list[dict]:
    tender_oid = identifier(tender_id)
    if db.tenders.find_one({"_id": tender_oid}, {"_id": 1}) is None:
        raise HTTPException(404, "Tender does not exist.")
    return public(list(db.tender_versions.find({"tender_id": tender_oid}).sort("number", -1).limit(limit)))
