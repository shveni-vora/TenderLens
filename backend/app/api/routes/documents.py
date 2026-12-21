"""Administrative tender document discovery, processing, and evidence inspection."""

from typing import Annotated

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo.database import Database

from app.api.deps import get_db, require_role
from app.api.routes.collection import identifier, public
from app.modules.documents.service import JobUnavailable, discover, process
from app.schemas.auth import UserRole

router = APIRouter(prefix="/admin", tags=["document processing"], dependencies=[Depends(require_role(UserRole.ADMIN))])
Limit = Annotated[int, Query(ge=1, le=100)]


def job_view(job: dict) -> dict:
    return public({key: value for key, value in job.items() if key != "lease_token"})


def get_job(db: Database, job_id: str) -> dict:
    job = db.document_jobs.find_one({"_id": identifier(job_id)})
    if job is None:
        raise HTTPException(404, "Document job does not exist.")
    return job


@router.post("/tenders/{tender_id}/documents/discover")
def discover_documents(tender_id: str, db: Database = Depends(get_db)) -> list[dict]:
    tender = db.tenders.find_one({"_id": identifier(tender_id)})
    if tender is None:
        raise HTTPException(404, "Tender does not exist.")
    return [job_view(job) for job in discover(db, tender)]


@router.get("/document-jobs")
def document_jobs(
    tender_id: str | None = None, status: str | None = None, limit: Limit = 30, db: Database = Depends(get_db),
) -> list[dict]:
    query = {}
    if tender_id is not None:
        query["tender_id"] = identifier(tender_id)
    if status is not None:
        query["status"] = status
    return [job_view(job) for job in db.document_jobs.find(query).sort("updated_at", -1).limit(limit)]


@router.get("/document-jobs/{job_id}")
def document_job(job_id: str, db: Database = Depends(get_db)) -> dict:
    job = get_job(db, job_id)
    if job.get("document_id"):
        artifact = db.tender_documents.find_one(
            {"_id": job["document_id"]}, {"sha256": 1, "size_bytes": 1, "source_urls": 1, "status": 1},
        )
        job["document"] = artifact
    return job_view(job)


def run(db: Database, job_id: str, retry: bool) -> dict:
    job = get_job(db, job_id)
    try:
        return job_view(process(db, job["_id"], retry=retry))
    except JobUnavailable:
        raise HTTPException(409, "The document job is already running or cannot be started in its current state.") from None


@router.post("/document-jobs/{job_id}/process")
def process_document(job_id: str, db: Database = Depends(get_db)) -> dict:
    return run(db, job_id, retry=False)


@router.post("/document-jobs/{job_id}/retry")
def retry_document(job_id: str, db: Database = Depends(get_db)) -> dict:
    return run(db, job_id, retry=True)


@router.get("/document-jobs/{job_id}/logs")
def document_logs(job_id: str, limit: Limit = 50, db: Database = Depends(get_db)) -> list[dict]:
    job = get_job(db, job_id)
    return public(list(db.processing_logs.find(
        {"job_id": job["_id"], "stage": "document_processing"},
    ).sort([("created_at", -1), ("_id", -1)]).limit(limit)))


def evidence_query(db: Database, job: dict) -> dict:
    if job.get("status") not in {"extracted", "requires_review", "failed"} or not job.get("document_id"):
        return {}
    artifact = db.tender_documents.find_one({"_id": job["document_id"]})
    if not artifact or not artifact.get("extraction_id"):
        return {}
    return {"document_id": artifact["_id"], "extraction_id": artifact["extraction_id"]}


def page_view(page: dict, job: dict) -> dict:
    data = {key: value for key, value in page.items() if key != "extraction_id"}
    data["evidence"] = {
        "document_ref": page["document_id"], "source_url": job["source_url"], "page_number": page["page_number"],
    }
    return public(data)


@router.get("/document-jobs/{job_id}/pages")
def document_pages(
    job_id: str, after: Annotated[int, Query(ge=0)] = 0, limit: Limit = 30, db: Database = Depends(get_db),
) -> list[dict]:
    job = get_job(db, job_id)
    query = evidence_query(db, job)
    if not query:
        return []
    pages = db.document_pages.find(
        {**query, "page_number": {"$gt": after}}, {"text": 0, "tables": 0},
    ).sort("page_number").limit(limit)
    return [page_view(page, job) for page in pages]


@router.get("/document-jobs/{job_id}/pages/{page_number}")
def document_page(job_id: str, page_number: int, db: Database = Depends(get_db)) -> dict:
    job = get_job(db, job_id)
    query = evidence_query(db, job)
    page = db.document_pages.find_one({**query, "page_number": page_number}) if query else None
    if page is None:
        raise HTTPException(404, "Extracted page does not exist.")
    return page_view(page, job)
