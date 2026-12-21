"""Eligibility gates, relevance weights, matching cache and customer API isolation."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from bson import Decimal128, ObjectId
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.security import hash_password
from app.modules.intelligence.engine import EvidencePage, extract
from app.modules.intelligence.service import publish
from app.modules.matching.eligibility import FAILS, MEETS, VERIFY, evaluate_eligibility
from app.modules.matching.relevance import calculate
from app.modules.matching.service import candidate_filter, deadline, score_all

URL = "https://example.test/official.pdf"
WEIGHTS = Settings().MATCH_WEIGHTS
CLAUSES = """Minimum annual turnover: INR 500000
Minimum experience: 4 years
Mandatory certifications: ISO 9001:2015
Registration requirements: GST registration
Geographical restrictions: Bidders must operate in Maharashtra
Previous project experience: Not applicable
Technical qualifications: Not applicable
Scope of work: Install fire protection and commission sprinkler pumps."""
PROFILE = {
    "industry": "Construction and Infrastructure", "products": ["sprinkler pumps"],
    "services": ["fire protection"], "technical_capabilities": ["commission sprinkler pumps"],
    "locations": ["Maharashtra"], "experience_years": 6, "annual_turnover_inr": Decimal128("450000"),
    "certifications": ["ISO 9001:2015"], "registration_status": "other", "other_registration": "GST",
    "preferred_locations": ["Maharashtra"], "preferred_tender_min_inr": Decimal128("500000"),
    "preferred_tender_max_inr": Decimal128("2000000"),
}


def evidence(text):
    page = EvidencePage(ObjectId(), URL, 5, text)
    return {field["key"]: field for field in extract([page])}


def test_mandatory_failure_survives_perfect_relevance():
    fields = evidence(CLAUSES)
    classification = {key: [{"label": label}] for key, label in {
        "industries": "Construction and Infrastructure", "locations": "Maharashtra",
        "product_categories": "sprinkler pumps",
    }.items()}
    relevance = calculate(PROFILE, {"title": "Sprinkler pumps", "estimated_value": "1500000"},
                          fields, classification, WEIGHTS)
    assert relevance["score"] == 100
    assert sum(part["points"] for part in relevance["breakdown"]) == 100
    blocked = evaluate_eligibility(fields, PROFILE, False)
    assert blocked["status"] == FAILS
    turnover = blocked["checks"][0]
    assert turnover["evidence"][0]["page_number"] == 5 and turnover["reported"]["amount"] == "450000"
    qualified = {**PROFILE, "annual_turnover_inr": Decimal128("600000")}
    assert evaluate_eligibility(fields, qualified, False)["status"] == MEETS
    assert evaluate_eligibility(fields, qualified, True)["status"] == VERIFY
    assert evaluate_eligibility(fields, {**qualified, "registration_status": "unregistered"}, False)["status"] == FAILS
    assert evaluate_eligibility(fields, {**qualified, "locations": ["Gujarat"]}, False)["status"] == FAILS


def test_missing_values_average_and_conflict_stay_unknown():
    fields = evidence("Minimum annual turnover: INR 500000\nMinimum annual turnover: INR 600000")
    result = evaluate_eligibility(fields, PROFILE, False)
    assert result["status"] == VERIFY
    assert len(result["checks"][0]["evidence"]) == 2
    average = evidence("Minimum average annual turnover: INR 500000")
    assert evaluate_eligibility(average, PROFILE, False)["checks"][0]["status"] == VERIFY
    no_certs = {**PROFILE, "annual_turnover_inr": Decimal("600000"), "certifications": []}
    assert evaluate_eligibility(evidence(CLAUSES), no_certs, False)["status"] == VERIFY
    insufficient_scope = evidence(CLAUSES.replace("4 years", "4 years in industrial engineering"))
    assert evaluate_eligibility(insufficient_scope, no_certs, False)["checks"][1]["status"] == VERIFY
    with pytest.raises(ValidationError):
        Settings(MATCH_WEIGHTS={**WEIGHTS, "industry": 26})


def test_final_day_for_date_only_and_conflicting_deadlines():
    stamp = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)
    expression = candidate_filter(stamp, False)
    midnight = datetime(2026, 12, 20, 18, 30, tzinfo=timezone.utc)
    assert expression["$or"][1]["submission_deadline"]["$gte"] == midnight
    snapshot = {"submission_deadline": midnight, "field_status": {"submission_deadline": "date_only"}}
    refined = deadline(snapshot, evidence("Submission deadline: 21/12/2026 at 17:30"))
    assert refined[1] == "minute" and refined[0].astimezone(timezone.utc).hour == 12
    assert deadline(snapshot, evidence("Submission deadline: 22/12/2026")) == (None, None, True)


def seed_tender(db, title, closing, *, is_demo=False, document=False):
    tender_id, version_id = ObjectId(), ObjectId()
    snapshot = {"external_id": title, "title": title, "source_url": URL, "category": "Construction and Infrastructure",
                "submission_deadline": closing, "document_urls": [URL] if document else [],
                "location": "Maharashtra", "estimated_value": Decimal128("1500000")}
    tender = {"_id": tender_id, "current_version_id": version_id, "is_demo": is_demo, "status": "open", **snapshot}
    version = {"_id": version_id, "tender_id": tender_id, "is_demo": is_demo, "snapshot": snapshot}
    db.tenders.insert_one(tender)
    db.tender_versions.insert_one(version)
    if document:
        artifact, generation = ObjectId(), ObjectId()
        db.tender_documents.insert_one({"_id": artifact, "tender_id": tender_id, "extraction_id": generation,
                                        "sha256": "a" * 64, "is_demo": is_demo})
        db.document_jobs.insert_one({"tender_id": tender_id, "tender_version_id": version_id, "status": "extracted",
                                     "document_id": artifact, "source_url": URL, "is_demo": is_demo})
        db.document_pages.insert_one({"document_id": artifact, "extraction_id": generation, "page_number": 2,
                                      "text": CLAUSES + "\nThe bidder must provide OEM authorization.",
                                      "tables": [], "headings": [], "has_text": True})
        publish(db, tender, version)
    return tender


def test_cache_used_on_unchanged_inputs_and_invalidated_by_profile_or_evidence(mock_db, monkeypatch):
    stamp = datetime.now(timezone.utc)
    tender = seed_tender(mock_db, "Sprinkler pumps", stamp + timedelta(days=3), document=True)
    business = {"_id": ObjectId(), "created_at": stamp, "updated_at": stamp, **PROFILE}
    fresh, = score_all(mock_db, [tender], business, Settings())
    assert fresh["match"]["eligibility"]["status"] == FAILS
    obligations = next(check for check in fresh["match"]["eligibility"]["checks"] if check["key"] == "bidder_obligations")
    assert obligations["evidence"][0]["page_number"] == 2
    with monkeypatch.context() as patch:
        def unexpected(*args, **kwargs):
            raise AssertionError("Unchanged matches should reuse scoring.")
        patch.setattr("app.modules.matching.service.calculate", unexpected)
        assert score_all(mock_db, [tender], {**business, "updated_at": stamp + timedelta(days=1)}, Settings()) == [fresh]
    updated = {**business, "annual_turnover_inr": Decimal128("750000")}
    assert score_all(mock_db, [tender], updated, Settings())[0]["match"]["eligibility"]["status"] == VERIFY
    mock_db.extracted_fields.update_one({"key": "minimum_turnover"}, {"$set": {"review": {"action": "reject"}}})
    output, = score_all(mock_db, [tender], business, Settings())
    assert output["match"]["eligibility"]["status"] == VERIFY
    assert mock_db.matches.count_documents({}) == 1


def test_customer_filters_private_matches_and_hides_demo_and_expired(client, mock_db):
    stamp = datetime.now(timezone.utc)
    active = seed_tender(mock_db, "Sprinkler pumps", stamp + timedelta(days=2), document=True)
    expired = seed_tender(mock_db, "Past sprinklers", stamp - timedelta(days=4))
    demo = seed_tender(mock_db, "Demo", stamp + timedelta(days=1), is_demo=True)
    endpoint = "/api/v1/matches"
    assert client.get(endpoint).status_code == 401

    def authenticate(role, name, profile=None):
        email, password = f"{name}@example.com", "MatchingVerification123!"
        user_id = mock_db.users.insert_one({
            "full_name": "Matching Tests", "email": email, "password_hash": hash_password(password),
            "role": role, "is_active": True, "created_at": stamp,
        }).inserted_id
        if profile:
            mock_db.businesses.insert_one({"user_id": user_id, "status": "active", "created_at": stamp,
                                           "updated_at": stamp, **profile})
        result = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        return {"Authorization": f"Bearer {result.json()['access_token']}"}

    a = authenticate("customer", "match-a", PROFILE)
    b = authenticate("customer", "match-b", {**PROFILE, "annual_turnover_inr": Decimal128("760000")})
    no_profile = authenticate("customer", "match-empty")
    admin = authenticate("admin", "match-admin")
    assert client.get(endpoint, headers=admin).status_code == 403
    assert client.get(endpoint, headers=no_profile).json()["profile_required"]
    rows = client.get(endpoint, headers=a).json()["items"]
    assert [row["tender"]["id"] for row in rows] == [str(active["_id"])]
    assert rows[0]["match"]["eligibility"]["status"] == FAILS
    assert client.get(endpoint, headers=a, params={"eligibility": VERIFY}).json()["items"] == []
    high = client.get(endpoint, headers=a, params={"min_score": 100, "include_expired": True}).json()["items"]
    assert [row["tender"]["id"] for row in high] == [str(active["_id"])]
    assert high[0]["match"]["eligibility"]["status"] == FAILS
    archive = client.get(endpoint, headers=a, params={"include_expired": True}).json()["items"]
    assert {row["tender"]["id"] for row in archive} == {str(active["_id"]), str(expired["_id"])}
    detail = f"/api/v1/tenders/{active['_id']}/match"
    assert client.get(detail, headers=b).json()["match"]["eligibility"]["status"] == VERIFY
    assert client.get(detail, headers=a).json()["match"]["eligibility"]["status"] == FAILS
    assert client.get(f"/api/v1/tenders/{demo['_id']}/match", headers=a).status_code == 404
    assert client.get(detail, headers=a).headers["Cache-Control"] == "no-store"
