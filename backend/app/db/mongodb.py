"""MongoDB connection management, collection registry, and index initialization."""

from typing import Dict, List, Optional

from pymongo import ASCENDING, DESCENDING, TEXT, MongoClient
from pymongo.database import Database

from app.core.config import get_settings
from app.db.schema import COLLECTIONS

REQUIRED_COLLECTIONS: List[str] = [
    "users",
    "auth_sessions",
    "businesses",
    "tenders",
    "tender_documents",
    "document_jobs",
    "document_pages",
    "tender_versions",
    "categories",
    "extracted_fields",
    "extraction_runs",
    "tender_summaries",
    "tender_insights",
    "matches",
    "shortlists",
    "notifications",
    "notification_preferences",
    "automation_state",
    "automation_runs",
    "collection_jobs",
    "data_sources",
    "processing_logs",
]

COLLECTION_JSON_SCHEMAS: Dict[str, Dict] = {
    "users": {
        "bsonType": "object",
        "required": ["full_name", "email", "password_hash", "role", "is_active", "created_at"],
    },
    "businesses": COLLECTIONS["businesses"].validator["$jsonSchema"],
    "auth_sessions": COLLECTIONS["auth_sessions"].validator["$jsonSchema"],
    "tenders": {
        "bsonType": "object",
        "required": ["source_portal", "external_id", "title", "source_url", "is_demo", "status", "created_at"],
    },
    "tender_documents": {
        "bsonType": "object",
        "required": ["tender_id", "file_hash", "document_ref", "status", "created_at"],
    },
    "document_jobs": COLLECTIONS["document_jobs"].validator["$jsonSchema"],
    "document_pages": COLLECTIONS["document_pages"].validator["$jsonSchema"],
    "tender_versions": {
        "bsonType": "object",
        "required": ["tender_id", "version_number", "created_at"],
    },
    "categories": {
        "bsonType": "object",
        "required": ["name", "slug", "status"],
    },
    "extracted_fields": COLLECTIONS["extracted_fields"].validator["$jsonSchema"],
    "extraction_runs": COLLECTIONS["extraction_runs"].validator["$jsonSchema"],
    "tender_insights": COLLECTIONS["tender_insights"].validator["$jsonSchema"],
    "tender_summaries": {
        "bsonType": "object",
        "required": ["tender_id", "summary_text", "created_at"],
    },
    "matches": {
        "bsonType": "object",
        "required": ["business_id", "tender_id", "score", "computed_at"],
    },
    "shortlists": {
        "bsonType": "object",
        "required": ["user_id", "tender_id", "status", "created_at"],
    },
    "notifications": {
        "bsonType": "object",
        "required": ["user_id", "title", "is_read", "created_at"],
    },
    "notification_preferences": COLLECTIONS["notification_preferences"].validator["$jsonSchema"],
    "automation_state": COLLECTIONS["automation_state"].validator["$jsonSchema"],
    "automation_runs": COLLECTIONS["automation_runs"].validator["$jsonSchema"],
    "collection_jobs": {
        "bsonType": "object",
        "required": ["source_id", "status", "started_at"],
    },
    "data_sources": {
        "bsonType": "object",
        "required": ["code", "name", "base_url", "classification", "status"],
    },
    "processing_logs": {
        "bsonType": "object",
        "required": ["level", "message", "created_at"],
    },
}


class MongoManager:
    """Manages the PyMongo client lifecycle."""

    def __init__(self) -> None:
        self.client: Optional[MongoClient] = None
        self.db: Optional[Database] = None

    def connect(self) -> Database:
        """Connect to MongoDB Atlas / MongoDB and ensure required indexes."""
        if self.db is not None:
            return self.db
        settings = get_settings()
        self.client = MongoClient(
            settings.MONGODB_URI,
            serverSelectionTimeoutMS=settings.MONGODB_TIMEOUT_MS,
            timeoutMS=settings.MONGODB_TIMEOUT_MS,
            tz_aware=True,
        )
        db = self.client[settings.MONGODB_DB_NAME]
        try:
            ensure_indexes(db)
        except Exception:
            self.client.close()
            self.client = None
            raise
        self.db = db
        return self.db

    def close(self) -> None:
        """Close the MongoDB client connection."""
        if self.client is not None:
            self.client.close()
        self.client = None
        self.db = None


def ensure_indexes(db: Database) -> None:
    """Create baseline indexes across the TenderLens collections."""
    # 1. users
    db["users"].create_index([("email", ASCENDING)], unique=True)
    db["users"].create_index([("role", ASCENDING)])
    db["auth_sessions"].create_indexes(COLLECTIONS["auth_sessions"].indexes)

    # 2. businesses
    db["businesses"].create_index([("user_id", ASCENDING)], unique=True)
    db["businesses"].create_index([("industry", ASCENDING)])

    # 3. tenders
    db["tenders"].create_index([("source_portal", ASCENDING), ("external_id", ASCENDING)], unique=True)
    db["tenders"].create_index([("submission_deadline", ASCENDING)])
    db["tenders"].create_index([("is_demo", ASCENDING), ("status", ASCENDING)])
    db["tenders"].create_index([("is_demo", ASCENDING), ("submission_deadline", ASCENDING), ("_id", ASCENDING)])
    db["tenders"].create_index(
        [("title", TEXT), ("reference_number", TEXT), ("external_id", TEXT), ("government_department", TEXT)],
        name="tender_keyword_text", default_language="none",
        weights={"title": 8, "reference_number": 10, "external_id": 10, "government_department": 4},
    )
    for field in ("publication_date", "estimated_value", "emd_amount", "source_portal"):
        db["tenders"].create_index([("is_demo", ASCENDING), (field, ASCENDING), ("_id", ASCENDING)])
    for facet in ("industries", "product_categories", "service_categories", "locations"):
        db["tenders"].create_index([("is_demo", ASCENDING), ("catalog_facets." + facet, ASCENDING)])

    # 4. tender_documents
    db["tender_documents"].create_index([("tender_id", ASCENDING), ("file_hash", ASCENDING)], unique=True)
    db["tender_documents"].create_index([("status", ASCENDING)])
    db["document_jobs"].create_indexes(COLLECTIONS["document_jobs"].indexes)
    db["document_jobs"].create_index("tender_version_id")
    db["document_pages"].create_indexes(COLLECTIONS["document_pages"].indexes)

    # 5. tender_versions
    db["tender_versions"].create_index([("tender_id", ASCENDING), ("version_number", ASCENDING)], unique=True)

    # 6. categories
    db["categories"].create_index([("slug", ASCENDING)], unique=True)

    # 7. extracted_fields
    db["extracted_fields"].create_index(
        [("run_id", ASCENDING), ("key", ASCENDING)], unique=True,
        partialFilterExpression={"run_id": {"$exists": True}},
    )
    db["extraction_runs"].create_indexes(COLLECTIONS["extraction_runs"].indexes)
    db["extracted_fields"].create_index([("tender_id", ASCENDING), ("field_name", ASCENDING), ("page_number", ASCENDING)])
    db["extracted_fields"].create_index([("validation_status", ASCENDING)])

    # 8. tender_summaries
    db["tender_insights"].create_indexes(COLLECTIONS["tender_insights"].indexes)
    db["tender_summaries"].create_index([("tender_id", ASCENDING)], unique=True)

    # 9. matches
    db["matches"].create_index([("business_id", ASCENDING), ("tender_id", ASCENDING)], unique=True)
    db["matches"].create_index([("business_id", ASCENDING), ("score", DESCENDING)])
    db["matches"].create_index("tender_id")

    # 10. shortlists
    db["shortlists"].create_index([("user_id", ASCENDING), ("tender_id", ASCENDING)], unique=True)
    db["shortlists"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    db["shortlists"].create_index([("status", ASCENDING), ("_id", ASCENDING)])
    db["shortlists"].create_index([("user_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING), ("_id", DESCENDING)])

    # 11. notifications
    db["notifications"].create_index([("user_id", ASCENDING), ("is_read", ASCENDING), ("created_at", DESCENDING)])
    db["notifications"].create_index([("user_id", ASCENDING), ("is_demo", ASCENDING), ("created_at", DESCENDING), ("_id", DESCENDING)])
    db["notifications"].create_index([("user_id", ASCENDING), ("is_demo", ASCENDING), ("is_read", ASCENDING), ("created_at", DESCENDING), ("_id", DESCENDING)])
    db["notifications"].create_index([("user_id", ASCENDING), ("dedupe_key", ASCENDING)], unique=True,
                                     partialFilterExpression={"dedupe_key": {"$exists": True}}, name="notification_dedupe")
    db["automation_runs"].create_indexes(COLLECTIONS["automation_runs"].indexes)
    db["notification_preferences"].create_indexes(COLLECTIONS["notification_preferences"].indexes)
    db["automation_state"].create_indexes(COLLECTIONS["automation_state"].indexes)

    # 12. collection_jobs
    db["collection_jobs"].create_index([("source_id", ASCENDING), ("started_at", DESCENDING)])
    db["collection_jobs"].create_index([("source_code", ASCENDING), ("created_at", DESCENDING), ("_id", DESCENDING)])

    # 13. data_sources
    db["data_sources"].create_index([("code", ASCENDING)], unique=True)

    # 14. processing_logs
    db["processing_logs"].create_index([("job_id", ASCENDING), ("created_at", DESCENDING)])
    db["processing_logs"].create_index([("level", ASCENDING)])


mongo_manager = MongoManager()
