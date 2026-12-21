"""Indexed public catalog queries and materialized classification filters."""

from datetime import date, datetime, time, timedelta
from decimal import Decimal
import re
from typing import Literal

from bson import Decimal128
from pydantic import BaseModel, Field, field_validator, model_validator

from app.modules.collection.repository import digest
from app.modules.insights.classification import classify
from app.modules.insights.evidence import fragments
from app.modules.matching.eligibility import text_key
from app.modules.matching.service import IST, MATCHER_VERSION

FACETS = {"industry": "industries", "product_category": "product_categories",
          "service_category": "service_categories", "location": "locations"}


class Search(BaseModel):
    q: str = Field("", max_length=180)
    title: str = Field("", max_length=150)
    reference: str = Field("", max_length=150)
    department: str = Field("", max_length=150)
    industry: str = Field("", max_length=150)
    product_category: str = Field("", max_length=150)
    service_category: str = Field("", max_length=150)
    location: str = Field("", max_length=150)
    source: str = Field("", max_length=80)
    status: Literal["open", "closed", "cancelled", "awarded", "archived", "unknown"] | None = None
    value_min: Decimal | None = Field(None, ge=0, max_digits=18, decimal_places=2)
    value_max: Decimal | None = Field(None, ge=0, max_digits=18, decimal_places=2)
    emd_min: Decimal | None = Field(None, ge=0, max_digits=18, decimal_places=2)
    emd_max: Decimal | None = Field(None, ge=0, max_digits=18, decimal_places=2)
    published_from: date | None = None
    published_to: date | None = None
    deadline_from: date | None = None
    deadline_to: date | None = None
    eligibility: Literal["meets_verified_requirements", "does_not_meet_requirements", "requires_verification"] | None = None
    min_score: float | None = Field(None, ge=0, le=100)
    sort: Literal["newest", "deadline", "value_asc", "value_desc", "keyword", "relevance"] = "newest"
    page: int = Field(1, ge=1, le=500)
    limit: int = Field(20, ge=1, le=50)

    @field_validator("published_from", "published_to", "deadline_from", "deadline_to")
    @classmethod
    def supported_date(cls, value):
        if value is not None and not 1900 <= value.year <= 9998:
            raise ValueError("Date year must be between 1900 and 9998.")
        return value

    @model_validator(mode="after")
    def validate_ranges(self):
        for low, high in (("value_min", "value_max"), ("emd_min", "emd_max"),
                          ("published_from", "published_to"), ("deadline_from", "deadline_to")):
            a, b = getattr(self, low), getattr(self, high)
            if a is not None and b is not None and a > b:
                raise ValueError(f"{low} must not exceed {high}")
        if self.sort == "keyword" and not keyword_terms(self.q):
            raise ValueError("Keyword sorting requires a search term.")
        if self.q and not keyword_terms(self.q):
            raise ValueError("Enter at least one letter or number to search.")
        return self


def keyword_terms(value):
    return " ".join(re.findall(r"[^\W_]+", value, re.UNICODE)[:24])


def materialized_facets(snapshot, classification=None):
    if classification is None:
        classification = classify(fragments(snapshot, []))
    return {dimension: sorted({text_key(item["label"]) for item in entries if item["label"] != "Unclassified"})
            for dimension, entries in classification.items()}


def midnight(value):
    return datetime.combine(value, time.min, tzinfo=IST)


def conditions(params):
    match = {"is_demo": False, "status": {"$ne": "draft"}, "current_version_id": {"$type": "objectId"}}
    if params.status is not None:
        match["status"] = None if params.status == "unknown" else params.status
    if params.source:
        match["source_portal"] = params.source
    if params.q:
        match["$text"] = {"$search": keyword_terms(params.q)}
    for key, field in (("title", "title"), ("reference", "reference_number"), ("department", "government_department")):
        value = getattr(params, key)
        if value:
            # Keyword search is indexed. Specific field filters use escaped, anchored prefixes.
            pattern = re.compile("^" + re.escape(value), re.I)
            if key == "reference":
                match["$or"] = [{field: pattern}, {"external_id": pattern}]
            else:
                match[field] = pattern
    for key, dimension in FACETS.items():
        value = getattr(params, key)
        if value:
            token = text_key(value)
            if key == "location":
                match.setdefault("$and", []).append({"$or": [
                    {f"catalog_facets.{dimension}": token}, {"location": re.compile("^" + re.escape(value) + "$", re.I)},
                ]})
            else:
                match[f"catalog_facets.{dimension}"] = token
    for field, a, b in (("estimated_value", params.value_min, params.value_max), ("emd_amount", params.emd_min, params.emd_max)):
        bounds = {op: Decimal128(value) for op, value in (("$gte", a), ("$lte", b)) if value is not None}
        if bounds:
            match[field] = bounds
    for field, a, b in (("publication_date", params.published_from, params.published_to),
                        ("submission_deadline", params.deadline_from, params.deadline_to)):
        bounds = {}
        if a is not None:
            bounds["$gte"] = midnight(a)
        if b is not None:
            bounds["$lt"] = midnight(b) + timedelta(days=1)
        if bounds:
            match[field] = bounds
    return match


def search(db, params, business, weights):
    query = conditions(params)
    sort = {
        "newest": {"publication_date": -1, "_id": -1}, "deadline": {"submission_deadline": 1, "_id": 1},
        "value_asc": {"estimated_value": 1, "_id": 1}, "value_desc": {"estimated_value": -1, "_id": 1},
        "keyword": {"keyword_score": -1, "_id": 1}, "relevance": {"personal_score": -1, "_id": 1},
    }[params.sort]
    offset = (params.page - 1) * params.limit
    personalized = params.eligibility is not None or params.min_score is not None or params.sort == "relevance"
    projection = {"title": 1, "external_id": 1, "reference_number": 1, "government_department": 1,
                  "location": 1, "estimated_value": 1, "emd_amount": 1, "publication_date": 1,
                  "submission_deadline": 1, "field_status.submission_deadline": 1, "source_portal": 1,
                  "status": 1, "catalog_facets": 1, "personal_score": 1, "personal_eligibility": 1}
    if personalized and not business:
        return [], 0
    if not personalized and params.sort != "keyword":
        return list(db.tenders.find(query, projection).sort(list(sort.items())).skip(offset).limit(params.limit)), db.tenders.count_documents(query)
    pipeline = [{"$match": query}]
    if params.sort == "keyword":
        pipeline.append({"$set": {"keyword_score": {"$meta": "textScore"}}})
    if personalized:
        # Match the private row for this business and its current profile. Evidence revisions invalidate old rows.
        clauses = [
            {"$eq": ["$$m.business_id", business["_id"]]},
            {"$eq": ["$$m.business_revision_at", business.get("updated_at") or business["created_at"]]},
            {"$eq": ["$$m.tender_version_id", "$current_version_id"]},
            {"$eq": ["$$m.matcher_version", MATCHER_VERSION]}, {"$eq": ["$$m.status", "current"]},
            {"$eq": ["$$m.weights_hash", digest(weights)]},
            {"$eq": [{"$ifNull": ["$$m.evidence_revision", "legacy"]},
                     {"$ifNull": ["$match_evidence_revision", "legacy"]}]},
        ]
        if params.eligibility:
            clauses.append({"$eq": ["$$m.result.eligibility.status", params.eligibility]})
        if params.min_score is not None:
            clauses.append({"$gte": ["$$m.result.relevance.score", params.min_score]})
        pipeline.extend([
            {"$lookup": {"from": "matches", "localField": "_id", "foreignField": "tender_id", "as": "cache",
                         "pipeline": [{"$match": {"business_id": business["_id"], "status": "current"}},
                                      {"$project": {"business_id": 1, "business_revision_at": 1, "tender_version_id": 1,
                                                    "matcher_version": 1, "status": 1, "weights_hash": 1, "evidence_revision": 1,
                                                    "result.relevance.score": 1, "result.eligibility.status": 1}}]}},
            {"$set": {"eligible_cache": {"$filter": {"input": "$cache", "as": "m", "cond": {"$and": clauses}}}}},
            {"$match": {"eligible_cache.0": {"$exists": True}}},
            {"$set": {"personal_score": {"$arrayElemAt": ["$eligible_cache.result.relevance.score", 0]},
                      "personal_eligibility": {"$arrayElemAt": ["$eligible_cache.result.eligibility.status", 0]}}},
        ])
    pipeline.append({"$facet": {"items": [{"$sort": sort}, {"$skip": offset}, {"$limit": params.limit},
                                          {"$project": projection}], "count": [{"$count": "value"}]}})
    result = next(db.tenders.aggregate(pipeline), {"items": [], "count": []})
    return result["items"], result["count"][0]["value"] if result["count"] else 0
