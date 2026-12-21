"""MongoDB validators and indexes for the phase-one collection contracts."""

from dataclasses import dataclass

from pymongo import IndexModel
from pymongo.database import Database


def bson(kind, **rules):
    return {"bsonType": kind, **rules}


def choice(*values):
    return bson("string", enum=list(values))


def array(items):
    return bson("array", items=items)


def index(*fields, unique=False, **options):
    keys = [(field.lstrip("-"), -1 if field.startswith("-") else 1) for field in fields]
    return IndexModel(keys, unique=unique, **options)


ID = bson("objectId")
DATE = bson("date")
TEXT = bson("string", minLength=1)
URL = bson("string", pattern=r"^https?://[^/\s]+")
BOOL = bson("bool")
COUNT = bson(["int", "long"], minimum=0)
POSITIVE = bson(["int", "long"], minimum=1)
DECIMAL = bson("decimal", minimum=0)
FRACTION = bson(["double", "int", "long", "decimal"], minimum=0, maximum=1)
HASH = bson("string", pattern="^[a-f0-9]{64}$")
CODE = bson("string", pattern="^[a-z][a-z0-9_-]*$")
EVIDENCE = bson(
    "object",
    required=["document_ref", "source_url", "page_number"],
    properties={"document_ref": ID, "source_url": URL, "page_number": POSITIVE, "excerpt": TEXT},
)


@dataclass(frozen=True)
class Collection:
    validator: dict
    indexes: list[IndexModel]


def collection(required, indexes, *, optional=None, legacy_updated_at=False):
    properties = {"_id": ID, "created_at": DATE, "updated_at": DATE, **required, **(optional or {})}
    required_fields = ["_id", "created_at", *required]
    if not legacy_updated_at:
        required_fields.append("updated_at")
    return Collection(
        {"$jsonSchema": bson("object", required=required_fields, properties=properties)},
        indexes,
    )


COLLECTIONS = {
    "auth_sessions": Collection(
        {"$jsonSchema": bson(
            "object",
            required=["_id", "user_id", "created_at", "expires_at"],
            properties={"_id": ID, "user_id": ID, "created_at": DATE, "expires_at": DATE,
                        "revoked_at": DATE, "refresh_digest": HASH},
        )},
        [index("expires_at", expireAfterSeconds=0), index("user_id")],
    ),
    "users": collection(
        {"email": bson("string", pattern=r"^[^\s@A-Z]+@[^\s@A-Z]+\.[^\s@A-Z]+$"), "full_name": TEXT,
         "password_hash": TEXT, "role": choice("customer", "admin"), "is_active": BOOL},
        [index("email", unique=True), index("role")],
        optional={"company_name": bson(["string", "null"])}, legacy_updated_at=True,
    ),
    "businesses": collection(
        {"user_id": ID, "name": TEXT, "status": choice("draft", "active", "archived")},
        [index("user_id", unique=True), index("industry")],
        optional={"business_type": TEXT, "industry": TEXT, "products": array(TEXT),
                  "services": array(TEXT), "locations": array(TEXT), "certifications": array(TEXT),
                  "annual_turnover_inr": DECIMAL, "experience_years": COUNT,
                  "technical_capabilities": array(TEXT), "preferred_locations": array(TEXT),
                  "preferred_tender_min_inr": DECIMAL, "preferred_tender_max_inr": DECIMAL,
                  "registration_status": choice("msme", "other", "pending", "unregistered"),
                  "other_registration": TEXT},
    ),
    "tenders": collection(
        {"source_id": ID, "external_id": TEXT, "source_url": URL, "title": bson(["string", "null"]), "is_demo": BOOL,
         "status": bson(["string", "null"], enum=["draft", "open", "closed", "cancelled", "awarded", "archived", None]),
         "ingested_at": DATE},
        [index("is_demo", "source_id", "external_id", unique=True),
         index("is_demo", "status", "submission_deadline", "_id"),
         index("is_demo", "category_id", "submission_deadline", "_id")],
        optional={"current_version_id": ID, "category_id": ID, "submission_deadline": bson(["date", "null"]),
                  "buyer": TEXT, "location": bson(["string", "null"]), "value_inr": DECIMAL},
    ),
    "tender_documents": collection(
        {"tender_id": ID, "source_url": URL, "sha256": HASH, "storage_key": TEXT, "is_demo": BOOL,
         "kind": choice("notice", "corrigendum", "boq", "other"),
         "status": choice("stored", "processing", "processed", "needs_review", "failed", "quarantined")},
        [index("tender_id", "sha256", unique=True), index("status", "updated_at")],
        optional={"page_count": POSITIVE, "failure_code": CODE, "size_bytes": POSITIVE,
                  "source_urls": array(URL), "extraction_id": ID, "result": bson("object")},
    ),
    "document_jobs": collection(
        {"tender_id": ID, "source_url": URL, "tender_version_key": TEXT, "is_demo": BOOL, "attempts": COUNT,
         "status": choice("discovered", "download_pending", "downloaded", "processing",
                          "extracted", "requires_review", "failed")},
        [index("tender_id", "source_url", "tender_version_key", unique=True), index("status", "-updated_at")],
        optional={"document_id": ID, "tender_version_id": ID, "lease_token": ID,
                  "lease_until": DATE, "error_code": CODE, "finished_at": DATE,
                  "retryable": BOOL, "result": bson("object")},
    ),
    "document_pages": collection(
        {"document_id": ID, "extraction_id": ID, "page_number": POSITIVE, "text": bson("string"),
         "headings": array(bson("object")), "tables": array(bson("object")),
         "has_text": BOOL, "issues": array(CODE)},
        [index("document_id", "extraction_id", "page_number", unique=True)],
        optional={"sections": array(bson("object"))},
    ),
    "tender_versions": collection(
        {"tender_id": ID, "number": POSITIVE, "content_hash": HASH, "source_url": URL,
         "is_demo": BOOL, "document_ids": array(ID), "snapshot": bson("object"),
         "status": choice("pending", "published", "superseded", "needs_review")},
        [index("tender_id", "number", unique=True), index("tender_id", "content_hash", unique=True)],
        optional={"previous_version_id": ID, "published_at": DATE},
    ),
    "categories": collection(
        {"slug": CODE, "name": TEXT, "status": choice("active", "retired")},
        [index("slug", unique=True), index("parent_id")],
        optional={"parent_id": ID},
    ),
    "extraction_runs": collection(
        {"tender_id": ID, "tender_version_id": ID, "extractor_version": TEXT, "rule_version": TEXT,
         "is_demo": BOOL, "status": choice("running", "completed", "failed"), "inputs": array(bson("object")),
         "incomplete_evidence": BOOL, "page_count": COUNT},
        [index("tender_version_id", "extractor_version", unique=True), index("tender_id", "-created_at")],
    ),
    "extracted_fields": collection(
        {"tender_version_id": ID, "key": CODE, "extractor_version": TEXT, "is_demo": BOOL,
         "status": choice("found", "missing", "not_applicable", "conflict", "needs_review"),
         "candidates": array(bson("object", required=["value", "evidence"],
                                  properties={"evidence": {**array(EVIDENCE), "minItems": 1}}))},
        [index("tender_version_id", "extractor_version", "key", unique=True)],
        optional={"confidence": FRACTION, "run_id": ID, "review": bson("object"),
                  "review_history": array(bson("object"))},
    ),
    "tender_insights": collection(
        {"tender_id": ID, "tender_version_id": ID, "is_demo": BOOL, "input_hash": HASH,
         "classifier_version": TEXT, "summarizer_version": TEXT, "extraction_run_id": ID,
         "document_hashes": array(HASH), "status": choice("processing", "completed", "failed")},
        [index("tender_version_id", "input_hash", unique=True), index("tender_id", "-created_at")],
        optional={"lease_until": DATE, "lease_token": ID, "classification": bson("object"), "summary": bson("object")},
    ),
    "tender_summaries": collection(
        {"tender_version_id": ID, "generator_version": TEXT, "is_demo": BOOL,
         "status": choice("draft", "ready", "needs_review", "failed"),
         "field_ids": array(ID),
         "claims": array(bson("object", required=["text", "evidence"],
                              properties={"text": TEXT, "evidence": {**array(EVIDENCE), "minItems": 1}}))},
        [index("tender_version_id", "generator_version", unique=True)],
    ),
    "matches": collection(
        {"business_id": ID, "business_revision_at": DATE, "tender_version_id": ID,
         "matcher_version": TEXT, "is_demo": BOOL, "score": FRACTION,
         "reasons": array(TEXT), "eligibility_gaps": array(TEXT),
         "status": choice("current", "stale", "needs_review")},
        [index("business_id", "business_revision_at", "tender_version_id", "matcher_version", unique=True),
         index("business_id", "is_demo", "status", "-score")],
        optional={"tender_id": ID, "input_hash": HASH, "computed_at": DATE, "result": bson("object"),
                  "weights_hash": HASH, "evidence_revision": ID},
    ),
    "shortlists": collection(
        {"user_id": ID, "tender_id": ID, "is_demo": BOOL,
         "status": choice("active", "archived")},
        [index("user_id", "tender_id", unique=True), index("user_id", "is_demo", "status", "-created_at")],
        optional={"notes": bson("string", maxLength=2000),
                  "tracking_status": choice("saved", "reviewing", "preparing", "submitted", "passed"),
                  "version_seen": ID, "version_notified": ID},
    ),
    "notifications": collection(
        {"user_id": ID, "dedupe_key": TEXT, "kind": choice("deadline", "corrigendum", "match", "modification", "cancellation"),
         "is_demo": BOOL, "scheduled_at": DATE,
         "status": choice("pending", "sent", "read", "failed", "cancelled")},
        [index("user_id", "dedupe_key", unique=True), index("status", "scheduled_at"),
         index("user_id", "is_demo", "-created_at")],
        optional={"tender_version_id": ID, "sent_at": DATE, "read_at": DATE},
    ),
    "notification_preferences": Collection(
        {"$jsonSchema": bson("object", required=["_id", "reminder_days", "match_threshold"],
                              properties={"_id": ID, "reminder_days": array(bson(["int", "long"], minimum=0, maximum=90)),
                                          "match_threshold": bson(["int", "long"], minimum=0, maximum=100),
                                          "updated_at": DATE})}, [index("updated_at")],
    ),
    "automation_state": Collection(
        {"$jsonSchema": bson("object", required=["_id"], properties={"_id": TEXT, "lease_until": DATE,
                                                                   "lease_token": ID, "active_run": ID})}, [index("lease_until")],
    ),
    "automation_runs": collection(
        {"job": CODE, "status": choice("running", "succeeded", "partial", "failed", "abandoned"), "started_at": DATE},
        [index("job", "-started_at"), index("-started_at")],
    ),
    "collection_jobs": collection(
        {"source_id": ID, "run_key": TEXT, "is_demo": BOOL,
         "mode": choice("manual", "public_connector", "authorized_feed", "demo", "access_probe"),
         "status": choice("queued", "running", "succeeded", "partial", "failed", "blocked_by_portal", "cancelled")},
        [index("source_id", "run_key", unique=True), index("status", "created_at"),
         index("source_id", "-created_at")],
        optional={"started_at": DATE, "finished_at": DATE, "records_ingested": COUNT, "failure_code": CODE},
    ),
    "data_sources": collection(
        {"slug": CODE, "name": TEXT, "base_url": URL, "status": choice("disabled", "enabled", "paused"),
         "access_mode": choice("manual", "public_connector", "authorized_feed", "demo")},
        [index("slug", unique=True), index("status", "access_mode")],
        optional={"last_run_at": DATE, "last_success_at": DATE},
    ),
    "processing_logs": collection(
        {"job_id": ID, "stage": CODE, "event": CODE, "is_demo": BOOL,
         "level": choice("info", "warning", "error"), "correlation_id": TEXT},
        [index("job_id", "created_at"), index("correlation_id", "created_at")],
        optional={"tender_version_id": ID, "document_id": ID, "failure_code": CODE},
    ),
}


def apply_validators(db: Database) -> None:
    """Install validators before indexes, using an explicit schema-management role."""
    existing = set(db.list_collection_names())
    for name, definition in COLLECTIONS.items():
        options = {"validator": definition.validator, "validationLevel": "strict", "validationAction": "error"}
        if name in existing:
            db.command("collMod", name, **options)
        else:
            db.create_collection(name, **options)
