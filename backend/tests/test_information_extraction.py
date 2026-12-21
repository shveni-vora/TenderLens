"""Field rules, evidence validation, and administrator decisions."""

from datetime import datetime, timezone

from bson import ObjectId
from pydantic import ValidationError
import pytest

from app.api.routes.extraction import Review
from app.core.security import hash_password
from app.modules.intelligence.engine import EvidencePage, extract
from app.modules.intelligence.normalization import date_value, measure, money
from app.modules.intelligence.rules import FIELDS
from app.modules.intelligence.service import publish


def results(text, tables=()):
    page = EvidencePage(ObjectId(), "https://example.test/tender.pdf", 5, text, tables)
    return {field["key"]: field for field in extract([page])}


def test_all_fields_receive_a_result_and_explicit_evidence():
    fields = results("""
Estimated cost: Rs.12,30,000/-
EMD: Not applicable
Tender fee: ₹200
Performance security: 5% of contract value
Payment terms: Paid within 30 days of acceptance
Minimum annual turnover: Rs. 2 crore
Publication date: 14/06/2026
Pre-bid meeting: 16/06/2026 at 11:30 AM
Submission deadline: 19/06/2026 at 16:30
Bid opening date: 19/06/2026 at 17:00
Period of contract: six months after acceptance
Minimum experience: 3 years
Mandatory certifications: Active ISO 9001 certification
Registration requirements: Valid GST registration
MSE bidders are exempt from paying the document fee subject to registration.
Previous project experience: Two successfully delivered similar projects
Geographical restrictions: Bidders must operate an office within Pune
Product specifications: Rated at 400 V with enclosure
Service requirements: Daily inspection and maintenance
Quantity: 12 sets
Scope of work: Replace the external pumps on site
Delivery requirements: Deliver to the specified depot within 30 days
Technical qualifications: Licensed electrical engineering supervisor
""")
    assert set(fields) == set(FIELDS)
    for key, result in fields.items():
        assert result["status"] == ("not_applicable" if key == "earnest_money_deposit" else "found"), (key, result)
        candidate = result["candidates"][0]
        assert candidate["original_value"] and candidate["extraction_method"]
        assert candidate["confidence_indicator"] in {"high", "medium", "low"}
        assert candidate["evidence"][0]["page_number"] == 5
        assert candidate["evidence"][0]["excerpt"]
    assert fields["minimum_turnover"]["normalized_value"]["amount"] == "20000000.00"
    assert fields["performance_security"]["normalized_value"] == {"rate_percent": "5", "basis": "contract value"}
    assert fields["earnest_money_deposit"]["normalized_value"] is None


def test_missing_and_conflicting_values_are_never_selected():
    fields = results("EMD Rs. 1500\nEMD: Rs.2000\nPublication date: 21/06/2026\nSubmission deadline: 20/06/2026")
    assert fields["earnest_money_deposit"]["status"] == "conflict"
    assert len(fields["earnest_money_deposit"]["candidates"]) == 2
    assert fields["earnest_money_deposit"]["normalized_value"] is None
    assert fields["submission_deadline"]["issue"] == "date_sequence"
    assert fields["mandatory_certifications"]["status"] == "missing"
    assert fields["mandatory_certifications"]["candidates"] == []
    assert results("EMD: Exempted for MSME")["earnest_money_deposit"]["status"] == "needs_review"
    assert results("Scope of work: Refer to Annexure A")["scope_of_work"]["status"] == "needs_review"


def test_validation_and_precise_dates():
    assert money("USD 20", False) is None
    assert money("-Rs. 250", False) is None
    assert money("Rs. 2 to 10", False) is None
    assert money("Rs. 12.999", False) is None
    assert date_value("31/02/2026") is None
    assert date_value("20/06/2026 at 25:00") is None
    assert measure("-5 years", "experience") is None
    assert measure("3-5 years", "experience") is None
    fields = results("Publication date: 20/06/2026\nPublication date: 20/06/2026 at 11:00")
    assert fields["publication_date"]["normalized_value"]["time"] == "11:00"
    with pytest.raises(ValidationError):
        Review(action="accept_candidate", reason="No selection")


def make_inputs(db):
    tender = {"_id": ObjectId(), "is_demo": False}
    versions = [ObjectId(), ObjectId()]
    url = "https://example.test/notice.pdf"
    version = {"_id": versions[0], "tender_id": tender["_id"], "snapshot": {"document_urls": [url]}}
    tender["current_version_id"] = version["_id"]
    db.tenders.insert_one(tender)
    db.tender_versions.insert_one(version)
    # A job on a different revision must never populate this one.
    artifact = {"_id": ObjectId(), "extraction_id": ObjectId(), "tender_id": tender["_id"], "is_demo": False}
    db.tender_documents.insert_one(artifact)
    db.document_jobs.insert_one({
        "tender_id": tender["_id"], "tender_version_id": versions[1], "is_demo": False,
        "tender_version_key": str(versions[1]),
        "source_url": url, "status": "extracted", "document_id": artifact["_id"],
    })
    db.document_pages.insert_one({
        "document_id": artifact["_id"], "extraction_id": artifact["extraction_id"], "page_number": 4,
        "has_text": True, "text": "EMD: Rs. 400\nEMD: Rs. 600", "tables": [], "headings": [],
    })
    return tender, version, artifact, url


def test_revision_isolation_and_idempotent_publication(mock_db):
    tender, version, artifact, url = make_inputs(mock_db)
    first = publish(mock_db, tender, version)
    assert first["incomplete_evidence"] and first["page_count"] == 0
    old = mock_db.extracted_fields.find_one({"run_id": first["_id"], "key": "earnest_money_deposit"})
    assert old["status"] == "missing"
    mock_db.document_jobs.insert_one({
        "tender_id": tender["_id"], "tender_version_id": version["_id"], "is_demo": False,
        "tender_version_key": str(version["_id"]),
        "source_url": url, "status": "requires_review", "document_id": artifact["_id"],
    })
    fresh = publish(mock_db, tender, version)
    assert fresh["_id"] != first["_id"] and fresh["page_count"] == 1 and fresh["incomplete_evidence"]
    assert publish(mock_db, tender, version)["_id"] == fresh["_id"]
    assert mock_db.extracted_fields.count_documents({"run_id": fresh["_id"]}) == len(FIELDS)


def test_admin_accepts_a_cited_candidate_without_overwriting_machine_result(client, mock_db):
    tender, version, artifact, url = make_inputs(mock_db)
    mock_db.document_jobs.insert_one({
        "tender_id": tender["_id"], "tender_version_id": version["_id"], "is_demo": False,
        "tender_version_key": str(version["_id"]),
        "source_url": url, "status": "extracted", "document_id": artifact["_id"],
    })
    endpoint = f"/api/v1/admin/tenders/{tender['_id']}/extraction-runs"
    assert client.post(endpoint).status_code == 401
    password = "ExtractionPassword123!"
    for role in ("customer", "admin"):
        email = f"extraction-{role}@example.com"
        mock_db.users.insert_one({
            "full_name": "Extraction Reviewer", "email": email, "password_hash": hash_password(password),
            "role": role, "is_active": True, "created_at": datetime.now(timezone.utc),
        })
        login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        response = client.post(endpoint, headers=headers)
        assert response.status_code == (403 if role == "customer" else 201)
    run_id = response.json()["id"]
    path = f"/api/v1/admin/extraction-runs/{run_id}/fields"
    field, = client.get(path, params={"status": "conflict"}, headers=headers).json()
    review_path = f"{path}/{field['key']}/review"
    assert client.patch(review_path, headers=headers, json={
        "action": "accept_candidate", "candidate_id": "a" * 24, "reason": "Select verified clause",
    }).status_code == 422
    accepted = client.patch(review_path, headers=headers, json={
        "action": "accept_candidate", "candidate_id": field["candidates"][1]["candidate_id"],
        "reason": "Confirmed against the official corrigendum during review",
    }).json()
    assert accepted["status"] == "conflict"
    assert accepted["review"]["reviewer_id"]
    assert len(accepted["review_history"]) == 1
