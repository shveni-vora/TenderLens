"""Multi-label categories, evidence safeguards and repeat-run caching."""

from datetime import datetime, timezone

from bson import ObjectId

from app.core.security import hash_password
from app.modules.insights.classification import INDUSTRIES, classify
from app.modules.insights.evidence import Fragment, fragments
from app.modules.insights.service import generate, read
from app.modules.insights.summarization import GROUPS, summarize
from app.modules.intelligence.engine import EvidencePage, extract

URL = "https://example.test/tender.pdf"


def test_multilabel_and_conservative_unknowns():
    page = EvidencePage(ObjectId(), URL, 4, "", (
        {"rows": [["Bid Type", "Goods"], ["Department Name", "Department of Education"],
                  ["Place of Delivery", "Pune"], ["Office Address", "Mumbai"]]},
    ))
    values = classify(fragments({"title": "Supply of computer equipment and solar panels with software development",
                                 "source_url": URL}, [page]))
    labels = lambda key: {item["label"] for item in values[key]}
    assert labels("industries") == {"Information Technology", "Energy"}
    assert labels("product_categories") == {"IT equipment and consumables", "Solar and energy equipment"}
    assert labels("service_categories") == {"Software and automation services"}
    assert labels("locations") == {"Pune"}
    assert labels("government_departments") == {"Department of Education"}
    assert labels("procurement_types") == {"Goods"}
    assert values["locations"][0]["evidence"][0]["page_number"] == 4
    assert len(INDUSTRIES) == 15
    assert classify([Fragment("Standard departmental notice", URL, "title")])["industries"][0]["label"] == "Unclassified"
    assert classify([Fragment("miscellaneous goods", URL, "title")])["industries"][0]["label"] == "Other"
    combined = classify([Fragment("Goods and Services", URL, "procurement_type")])
    assert {item["label"] for item in combined["procurement_types"]} == {"Goods", "Services"}
    assert classify([Fragment("Hardware supported by artificial intelligence and industrial automation",
                              URL, "title")])["industries"][0]["label"] == "Artificial Intelligence and Automation"


def test_summary_preserves_sources_and_excludes_unresolved_values():
    page = EvidencePage(ObjectId(), URL, 2, "Estimated cost: INR 1500\nEMD INR 200\nEMD INR 300\n"
                        "Submission deadline: 23/07/2026 at 16:00")
    fields = extract([page])
    items = [
        Fragment("Install new pumping equipment and restore the existing facility.", URL, "scope", page.document_id, 2),
        Fragment("Late submissions may be rejected.", URL, "prose", page.document_id, 2),
    ]
    output = summarize(items, fields, incomplete=True)
    assert output["automatically_generated"] and output["incomplete_evidence"]
    assert set(GROUPS).issubset(output)
    assert output["unresolved_fields"]["earnest_money_deposit"] == "conflict"
    assert output["unresolved_fields"]["mandatory_certifications"] == "missing"
    assert not output["eligibility"]
    assert output["financial_requirements"][0]["normalized_value"]["amount"] == "1500.00"
    assert output["important_deadlines"][0]["normalized_value"]["time"] == "16:00"
    assert output["key_conditions_and_risks"][0]["evidence"][0]["excerpt"] == items[1].text
    assert output["detailed_overview"][0]["evidence"][0]["document_ref"] == page.document_id
    assert "200" not in str(output["financial_requirements"])
    emd = next(field for field in fields if field["key"] == "earnest_money_deposit")
    emd["review"] = {"action": "accept_candidate", "candidate_id": emd["candidates"][1]["candidate_id"]}
    reviewed = summarize(items, fields, incomplete=False)
    assert reviewed["financial_requirements"][1]["method"] == "reviewed_field"


def seed(db):
    tender = {"_id": ObjectId(), "is_demo": False, "current_version_id": ObjectId()}
    version = {"_id": tender["current_version_id"], "tender_id": tender["_id"],
               "snapshot": {"title": "Supply of medical equipment", "source_url": URL, "document_urls": [URL]}}
    doc = {"_id": ObjectId(), "tender_id": tender["_id"], "sha256": "a" * 64, "is_demo": False,
           "extraction_id": ObjectId()}
    db.tenders.insert_one(tender)
    db.tender_versions.insert_one(version)
    db.tender_documents.insert_one(doc)
    db.document_jobs.insert_one({"tender_id": tender["_id"], "tender_version_id": version["_id"],
                                 "source_url": URL, "is_demo": False, "status": "extracted", "document_id": doc["_id"]})
    db.document_pages.insert_one({"document_id": doc["_id"], "extraction_id": doc["extraction_id"], "page_number": 3,
                                  "has_text": True, "text": "Tender fee: INR 1500", "tables": [], "headings": []})
    return tender, version, doc


def test_repeated_generation_avoids_page_reads_and_refreshes_on_review_or_hash(mock_db, monkeypatch):
    tender, version, doc = seed(mock_db)
    first, cached = generate(mock_db, tender, version)
    assert not cached and first["document_hashes"] == ["a" * 64]
    with monkeypatch.context() as patch:
        def unexpected_page_read(*args, **kwargs):
            raise AssertionError("A cache hit should not load document pages.")
        patch.setattr("app.modules.insights.service.prepare", unexpected_page_read)
        again, cached = generate(mock_db, tender, version)
        assert cached and again["_id"] == first["_id"]
        assert read(mock_db, tender, version)["_id"] == first["_id"]

    mock_db.extracted_fields.update_one({"run_id": first["extraction_run_id"], "key": "tender_document_fee"},
                                      {"$set": {"review": {"action": "reject"}}})
    assert read(mock_db, tender, version) is None
    second, cached = generate(mock_db, tender, version)
    assert not cached and second["_id"] != first["_id"]
    assert not second["summary"]["financial_requirements"]
    mock_db.tender_documents.update_one({"_id": doc["_id"]}, {"$set": {"sha256": "b" * 64}})
    third, cached = generate(mock_db, tender, version)
    assert not cached and third["_id"] != second["_id"]


def test_admin_endpoint_generates_then_returns_cached_snapshot(client, mock_db):
    tender, _, _ = seed(mock_db)
    url = f"/api/v1/admin/tenders/{tender['_id']}/insights"
    assert client.get(url).status_code == 401
    assert client.post(url).status_code == 401
    password = "TenderInsightsPassword1!"
    mock_db.users.insert_one({
        "full_name": "Insights Administrator", "email": "insights-admin@example.com",
        "password_hash": hash_password(password), "is_active": True, "role": "admin",
        "created_at": datetime.now(timezone.utc),
    })
    login = client.post("/api/v1/auth/login", json={"email": "insights-admin@example.com", "password": password})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get(url, headers=headers).status_code == 404
    generated = client.post(url, headers=headers)
    assert generated.status_code == 200 and generated.json()["cache_hit"] is False
    result = client.post(url, headers=headers).json()
    assert result["cache_hit"] is True
    assert client.get(url, headers=headers).json()["id"] == result["id"]
    assert result["classification"]["industries"][0]["label"] == "Healthcare and Pharmaceuticals"
