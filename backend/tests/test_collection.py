"""Collection normalization, pagination boundary, storage and authorization tests."""

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
import requests
from bson import Decimal128
from bson import ObjectId

from app.core.config import get_settings
from app.core.security import hash_password
from app.modules.collection.adapters import ManualAdapter, RajasthanAccessProbe, SOURCES
from app.modules.collection.service import run_job
from app.modules.collection.static_listing import ListingPage, ListingRecord, StaticListingAdapter
from app.modules.collection.transport import CollectionError, FetchPolicy, StaticTransport

SAMPLE = Path(__file__).resolve().parents[2] / "docs/verification/rajasthan_notice_sample.json"
SOURCE = SOURCES["rajasthan_sppp"]


def test_real_notice_import_duplicate_and_revision(mock_db):
    rows = json.loads(SAMPLE.read_text(encoding="utf-8"))["records"]
    first = run_job(mock_db, SOURCE, ManualAdapter(rows), limit=2, mode="manual")
    assert (first["inserted"], first["duplicates"], first["failed_records"]) == (2, 0, 0)
    assert first["missing_fields"] == {"emd_amount": 2, "issuing_organization": 1, "location": 1, "status": 2}
    saved = mock_db.tenders.find_one({"external_id": rows[0]["external_id"]})
    assert saved["estimated_value"] == Decimal128("8692818.00")
    assert saved["emd_amount"] is None
    assert saved["field_status"]["publication_date"] == "date_only"
    assert saved["publication_date"] == datetime(2026, 2, 3, 18, 30)

    replay = run_job(mock_db, SOURCE, ManualAdapter(rows), limit=2, mode="manual")
    assert (replay["inserted"], replay["duplicates"], replay["failed_records"]) == (0, 2, 0)
    assert mock_db.tender_versions.count_documents({}) == 2

    # Exercise revision and reversion with distinct demo records, not an invented corrigendum for a real tender.
    demo = {"external_id": "test-1", "title": "Synthetic verification record", "source_url": "https://example.test/tender"}
    change = {**demo, "submission_deadline": "31/12/2026 12:00"}
    for row in (demo, change, demo):
        result = run_job(mock_db, SOURCE, ManualAdapter([row]), limit=1, mode="demo", is_demo=True)
        assert result["records_ingested"] == 1
    stored = mock_db.tenders.find_one({"external_id": "test-1"})
    assert stored["is_demo"] is True
    revisions = list(mock_db.tender_versions.find({"tender_id": stored["_id"]}).sort("number", 1))
    assert [entry["number"] for entry in revisions] == [1, 2, 3]
    assert revisions[2]["previous_version_id"] == revisions[1]["_id"]
    assert revisions[0]["snapshot_hash"] == revisions[2]["snapshot_hash"]
    assert stored["current_version_id"] == revisions[2]["_id"]


def test_partial_row_failure_and_distinct_namespaces(mock_db):
    row = {"external_id": "sample", "source_url": "https://example.test/tender", "emd_amount": "2%"}
    report = run_job(mock_db, SOURCE, ManualAdapter([row, {}]), limit=2, mode="manual")
    assert report["status"] == "partial"
    assert report["failed_records"] == 1
    assert report["missing_fields"]["emd_amount"] == 1
    db_row = mock_db.tenders.find_one({"external_id": "sample"})
    assert db_row["field_status"]["emd_amount"] == "unrecognized"
    assert db_row["emd_amount"] is None
    assert mock_db.processing_logs.count_documents({"job_id": report["_id"]}) == 3
    run_job(mock_db, SOURCE, ManualAdapter([row]), limit=1, mode="demo", is_demo=True)
    assert mock_db.tenders.count_documents({"external_id": "sample"}) == 2


class FakeResponse:
    headers = {"Content-Type": "text/html"}
    encoding = "utf-8"

    def __init__(self, status, body=b"<html><title>Public page</title></html>"):
        self.status_code = status
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    def iter_content(self, _size):
        yield self.body


@pytest.mark.parametrize("status", [302, 401, 403, 429])
def test_transport_never_retries_access_blocks(monkeypatch, status):
    seen = []

    def get(url, **kwargs):
        seen.append((url, kwargs))
        return FakeResponse(status)

    monkeypatch.setattr(requests, "get", get)
    transport = StaticTransport(FetchPolicy("portal.example", frozenset({"/public"})))
    with pytest.raises(CollectionError) as error:
        transport.get("https://portal.example/public")
    assert error.value.blocked
    assert len(seen) == 1
    assert seen[0][1]["allow_redirects"] is False
    with pytest.raises(CollectionError):
        transport.get("https://other.example/public")
    assert len(seen) == 1


def test_probe_logs_captcha_without_collecting(mock_db, monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **kw: FakeResponse(200, b'<input name="txtcaptcha">'))
    result = run_job(mock_db, SOURCE, RajasthanAccessProbe(), limit=0, mode="access_probe")
    assert result["status"] == "blocked_by_portal"
    assert result["failure_code"] == "portal_challenge_or_login"
    assert mock_db.tenders.count_documents({}) == 0
    assert mock_db.data_sources.find_one()["last_probe_status"] == "blocked_by_portal"


def test_static_adapter_follows_reviewed_next_and_detail_links(monkeypatch):
    replies = {
        "https://portal.example/list": b'<a href="/detail">A</a><a rel="next" href="/next">Next</a>',
        "https://portal.example/detail": b'<a href="/notice.pdf">Document</a>',
        "https://portal.example/next": b'<p>B</p>',
    }
    fetched = []

    def get(url, **kwargs):
        fetched.append(url)
        return FakeResponse(200, replies[url])

    def listing(page, url):
        detail = page.select_one("a:not([rel])")
        next_page = page.select_one('a[rel="next"]')
        row = ListingRecord({"external_id": "A" if detail else "B", "source_url": url},
                            detail["href"] if detail else None)
        return ListingPage((row,), next_page["href"] if next_page else None)

    def detail(page, _url):
        return {"document_urls": [f"https://portal.example{page.a['href']}"]}

    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr("app.modules.collection.transport.sleep", lambda _: None)
    transport = StaticTransport(FetchPolicy("portal.example", frozenset({"/list", "/detail", "/next"})))
    adapter = StaticListingAdapter(transport, "https://portal.example/list", listing, detail)
    records = list(adapter.records(limit=2))
    assert [row.data["external_id"] for row in records] == ["A", "B"]
    assert records[0].data["document_urls"] == ["https://portal.example/notice.pdf"]
    assert fetched == list(replies)


def test_transport_retries_transient_response_only_up_to_limit(monkeypatch):
    replies = iter([FakeResponse(503), FakeResponse(200)])
    monkeypatch.setattr(get_settings(), "COLLECTION_RETRIES", 1)
    monkeypatch.setattr(requests, "get", lambda *a, **kw: next(replies))
    monkeypatch.setattr("app.modules.collection.transport.sleep", lambda _: None)
    transport = StaticTransport(FetchPolicy("portal.example", frozenset({"/public"})))
    assert transport.get("https://portal.example/public").title.get_text() == "Public page"
    assert transport.requests == 2


def test_admin_routes_allow_only_admin_and_report_results(client, mock_db, monkeypatch):
    root = "/api/v1/admin"
    assert client.get(f"{root}/sources").status_code == 401
    password = "CollectionPassword123!"
    customer = client.post("/api/v1/auth/register", json={
        "full_name": "Customer Person", "email": "collector-customer@example.com", "password": password,
    }).json()
    assert client.get(f"{root}/sources", headers={"Authorization": f"Bearer {customer['access_token']}"}).status_code == 403
    mock_db.users.insert_one({
        "full_name": "Collection Administrator", "email": "collection-admin@example.com",
        "password_hash": hash_password(password), "is_active": True,
        "role": "admin", "created_at": datetime.now(timezone.utc),
    })
    login = client.post("/api/v1/auth/login", json={"email": "collection-admin@example.com", "password": password})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.post(f"{root}/jobs/cppp/run", headers=headers).status_code == 409
    monkeypatch.setattr(get_settings(), "COLLECTION_ENABLE_RAJASTHAN_PROBE", False)
    assert client.post(f"{root}/jobs/rajasthan_sppp/run", headers=headers).status_code == 409
    response = client.post(f"{root}/tenders/import?source_code=rajasthan_sppp", headers=headers,
                           json=json.loads(SAMPLE.read_text(encoding="utf-8")))
    assert response.status_code == 201
    job_id = response.json()["id"]
    assert response.json()["inserted"] == 2
    assert client.get(f"{root}/jobs/{job_id}", headers=headers).json()["status"] == "succeeded"
    assert len(client.get(f"{root}/jobs/{job_id}/logs", headers=headers).json()) == 2
    tender = mock_db.tenders.find_one({"is_demo": False}, {"_id": 1})
    assert len(client.get(f"{root}/tenders/{tender['_id']}/versions", headers=headers).json()) == 1
    assert len(client.get(f"{root}/jobs?source_code=rajasthan_sppp", headers=headers).json()) == 1
    assert ObjectId.is_valid(job_id)
