"""Exercise private workspace APIs and MongoDB-native catalog queries."""

import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import pymupdf
from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo import MongoClient

from app.api.deps import get_db
from app.core.config import Settings
from app.db.mongodb import ensure_indexes
from app.db.schema import apply_validators
from app.main import create_app, mongo_manager
from app.modules.automation.worker import run_task
from app.modules.collection.adapters import AdapterResult, ManualAdapter, SOURCES
from app.modules.collection.repository import now
from app.modules.collection.service import run_job
from app.modules.documents import service as documents
from app.modules.documents.download import DownloadedPDF
from app.modules.workspace import clock_event, shortlist_notifications

PREFIX = "/api/v1"
SOURCE = SOURCES["rajasthan_sppp"]


def register(client, name):
    response = client.post(f"{PREFIX}/auth/register", json={
        "full_name": name, "email": f"{name}@example.com", "password": "Strong-test-password!123",
    })
    assert response.status_code == 201, response.text
    user = response.json()
    return {"Authorization": f"Bearer {user['access_token']}"}, ObjectId(user["user"]["id"])


def ingest(db, records):
    return run_job(db, SOURCE, ManualAdapter(records), limit=len(records), mode="manual")


def account_workflow(client, db):
    owner, _ = register(client, "WorkspaceOwner")
    guest, _ = register(client, "WorkspaceGuest")
    reference = "WORKSPACE-CHANGE-001"
    record = {"external_id": reference, "title": "Workspace fire systems", "status": "open",
              "submission_deadline": "21/12/2026", "source_url": "https://example.com/notice"}
    assert ingest(db, [record])["inserted"] == 1
    tender = db.tenders.find_one({"external_id": reference})
    tid = str(tender["_id"])
    saved_path = f"{PREFIX}/shortlists/{tid}"
    assert client.get(f"{PREFIX}/shortlists").status_code == 401
    assert client.put(saved_path, headers=owner).status_code == 200
    assert client.put(saved_path, headers=owner).status_code == 200
    assert db.shortlists.count_documents({"tender_id": tender["_id"]}) == 1
    assert client.patch(saved_path, headers=owner, json={"notes": "Private bid notes", "tracking_status": "preparing"}).status_code == 200
    assert client.get(saved_path, headers=guest).json() == {"saved": False, "notes": "", "tracking_status": None}
    assert client.get(saved_path + "/versions", headers=guest).status_code == 404
    assert client.patch(saved_path, headers=guest, json={"notes": "overwritten"}).status_code == 404
    assert client.get(f"{PREFIX}/admin/automation/runs", headers=owner).status_code == 403

    calendar = client.get(f"{PREFIX}/deadlines?start=2026-12-01&end=2026-12-31", headers=owner).json()
    assert calendar["items"][0]["local_date"] == "2026-12-21"
    assert calendar["items"][0]["at"] is None
    assert client.get(f"{PREFIX}/deadlines?start=9999-12-31", headers=owner).status_code == 422
    prefs = client.put(f"{PREFIX}/notification-preferences", headers=owner, json={"reminder_days": [3, 0, 3], "match_threshold": 70})
    assert prefs.json() == {"reminder_days": [3, 0], "match_threshold": 70}

    stamp = datetime(2026, 12, 18, 10, tzinfo=timezone.utc)
    rows = lambda: list(db.shortlists.find({"tender_id": tender["_id"]}))
    assert shortlist_notifications(db, rows(), stamp) == 1
    assert shortlist_notifications(db, rows(), stamp) == 0
    changed = {**record, "title": "Updated fire systems"}
    corrected = {**changed, "corrigendum_urls": ["https://example.com/corrigendum.pdf"]}
    assert ingest(db, [changed, corrected, {**corrected, "status": "cancelled"}])["updated"] == 3
    assert shortlist_notifications(db, rows(), stamp) == 3
    assert shortlist_notifications(db, rows(), stamp) == 0
    notifications = client.get(f"{PREFIX}/notifications", headers=owner).json()
    assert notifications["unread"] == 4
    assert {row["kind"] for row in notifications["items"]} == {"deadline", "modification", "corrigendum", "cancellation"}
    alert = notifications["items"][0]["id"]
    read_path = f"{PREFIX}/notifications/{alert}/read"
    assert client.patch(read_path, headers=guest).status_code == 404
    assert client.patch(read_path, headers=owner).status_code == 204
    assert client.get(f"{PREFIX}/notifications?unread_only=true", headers=owner).json()["total"] == 3
    assert client.get(f"{PREFIX}/notifications", headers=guest).json()["total"] == 0

    latest = client.get(saved_path + "/versions?limit=2", headers=owner).json()
    assert latest["total"] == 4 and latest["items"][0]["changed_fields"] == ["status"]
    items = client.get(f"{PREFIX}/shortlists", headers=owner).json()["items"]
    assert items[0]["notes"] == "Private bid notes" and items[0]["modified"]
    assert client.patch(saved_path, headers=owner, json={"mark_seen": True}).status_code == 200
    assert not client.get(f"{PREFIX}/shortlists", headers=owner).json()["items"][0]["modified"]
    assert client.delete(saved_path, headers=owner).status_code == 204
    assert client.get(f"{PREFIX}/shortlists", headers=owner).json()["total"] == 0


def test_customer_workspace(client, mock_db):
    account_workflow(client, mock_db)


def test_ist_cutoff_and_persistent_scheduler_lease(mock_db):
    midnight = datetime(2026, 12, 20, 18, 30, tzinfo=timezone.utc)
    evening = midnight + timedelta(hours=22)
    assert not clock_event("submission", midnight, "date", evening)["expired"]
    assert clock_event("submission", midnight, "minute", evening)["expired"]
    assert clock_event("submission", midnight, "date", midnight + timedelta(days=1))["expired"]
    previous = ObjectId()
    mock_db.automation_runs.insert_one({"_id": previous, "status": "running"})
    mock_db.automation_state.insert_one({"_id": "collection", "active_run": previous, "lease_until": now() + timedelta(minutes=1)})
    assert run_task(mock_db, Settings(), "collection") is None
    mock_db.automation_state.update_one({"_id": "collection"}, {"$set": {"lease_until": now() - timedelta(minutes=1)}})
    report = run_task(mock_db, Settings(COLLECTION_ENABLE_RAJASTHAN_PROBE=True), "collection")
    assert report["counts"] == {"no_permitted_sources": 1}
    assert report["status"] == "succeeded"
    assert mock_db.automation_runs.find_one({"_id": previous})["status"] == "abandoned"
    assert mock_db.collection_jobs.count_documents({}) == 0


def test_incremental_cursor_advances_only_after_clean_run(mock_db):
    record = {"external_id": "CURSOR-01", "title": "Authorized feed fixture", "source_url": "https://example.com/feed"}

    class Feed(ManualAdapter):
        def incremental_records(self, *, limit, cursor):
            assert cursor == self.expected
            yield AdapterResult({**record, "title": self.title}, cursor=self.next)
            if self.fail:
                yield AdapterResult(failure_code="fixture_failure")

    feed = Feed([])
    for expected, next_cursor, title, fail in [(None, "one", "First title", False), ("one", "two", "Updated title", True),
                                              ("one", "two", "Updated title", False)]:
        feed.expected, feed.next, feed.title, feed.fail = expected, next_cursor, title, fail
        mock_db.data_sources.update_many({}, {"$unset": {"last_network_finished": ""}})
        report = run_job(mock_db, SOURCE, feed, limit=2, mode="authorized_feed")
        assert report["status"] == ("partial" if fail else "succeeded")
        assert mock_db.data_sources.find_one()["collection_cursor"] == (expected if fail else next_cursor)
    assert report["duplicates"] == 1


def test_scheduled_pdf_extraction_and_match_alerts(client, mock_db, monkeypatch, tmp_path):
    owner, uid = register(client, "ScheduledMatch")
    assert client.post(f"{PREFIX}/businesses/me", headers=owner, json={"name": "IT Supplies", "products": ["toner"]}).status_code == 201
    assert client.put(f"{PREFIX}/notification-preferences", headers=owner, json={"reminder_days": [], "match_threshold": 0}).status_code == 200
    url = "https://diprfile.rajasthan.gov.in/nitRelease/sample.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((70, 70), "Notice Inviting Tender\nScope of work: Supply and installation of computer equipment and toner.")
        content = pdf.tobytes()
    key = hashlib.sha256(content).hexdigest()
    filename = key + ".pdf"
    (tmp_path / filename).write_bytes(content)
    monkeypatch.setattr(documents, "download", lambda *_: DownloadedPDF(key, len(content), filename))
    record = {"external_id": "JOB-001", "title": "Computer supply and toner", "status": "open",
              "submission_deadline": (now() + timedelta(days=7)).date().isoformat(),
              "source_url": url, "document_urls": [url]}
    assert ingest(mock_db, [record])["inserted"] == 1
    settings = Settings(DOCUMENT_STORAGE_DIR=tmp_path)
    processed = run_task(mock_db, settings, "documents")
    assert processed["status"] == "succeeded", processed
    assert processed["counts"]["new_insights"] == 1
    assert mock_db.extraction_runs.count_documents({"status": "completed"}) == 1
    assert mock_db.document_jobs.count_documents({"status": "extracted"}) == 1
    refreshed = run_task(mock_db, settings, "recommendations")
    assert refreshed["status"] == "succeeded", refreshed
    assert refreshed["counts"]["notifications"] == 1
    run_task(mock_db, settings, "recommendations")
    run_task(mock_db, settings, "recommendations")
    assert mock_db.notifications.count_documents({"user_id": uid, "kind": "match"}) == 1


@pytest.mark.skipif(not os.environ.get("TENDERLENS_TEST_MONGODB_URI"), reason="Set TENDERLENS_TEST_MONGODB_URI to verify native MongoDB.")
def test_real_mongodb_catalog_and_workspace(monkeypatch):
    from app.modules.matching.service import score_all

    with MongoClient(os.environ["TENDERLENS_TEST_MONGODB_URI"], tz_aware=True) as connection:
        db = connection["tenderlens_workspace_test_" + str(ObjectId())]
        try:
            apply_validators(db)
            ensure_indexes(db)
            monkeypatch.setattr(mongo_manager, "connect", lambda: db)
            monkeypatch.setattr(mongo_manager, "close", lambda: None)
            app = create_app()
            app.dependency_overrides[get_db] = lambda: db
            with TestClient(app) as client:
                account_workflow(client, db)
                headers, uid = register(client, "CatalogSearch")
                records = json.loads(Path("docs/verification/rajasthan_notice_sample.json").read_text(encoding="utf-8"))["records"]
                assert ingest(db, records)["inserted"] == 2
                route = f"{PREFIX}/tenders"
                keyword = client.get(route, params={"q": "toner", "sort": "keyword", "source": "rajasthan_sppp",
                                                   "value_max": "980000.00", "published_from": "2026-01-21",
                                                   "published_to": "2026-01-21"}, headers=headers)
                assert keyword.status_code == 200, keyword.text
                assert keyword.json()["items"][0]["external_id"] == "TOU2526GSRC00100"
                assert client.get(route, params={"q": "toner", "emd_min": 0}, headers=headers).json()["total"] == 0
                assert client.get(route, params={"reference": "27/2025", "location": "Sabla"}, headers=headers).json()["total"] == 1
                assert client.get(route, params={"department": "Commissioner Tourism"}, headers=headers).json()["total"] == 1
                assert client.get(route, params={"limit": 1, "page": 2, "sort": "value_desc"}, headers=headers).json()["items"][0]["external_id"] == "TOU2526GSRC00100"
                assert client.get(route, params={"value_min": 2, "value_max": 1}, headers=headers).status_code == 422

                profile = client.post(f"{PREFIX}/businesses/me", headers=headers, json={"name": "Tourism Supply", "products": ["toner"]})
                assert profile.status_code == 201, profile.text
                business = db.businesses.find_one({"user_id": uid})
                tender = db.tenders.find_one({"external_id": "TOU2526GSRC00100"})
                score_all(db, [tender], business, Settings(), timestamp=now())
                personal_params = {"q": "toner", "min_score": 0, "sort": "keyword", "eligibility": "requires_verification"}
                result = client.get(route, headers=headers, params=personal_params).json()
                assert "personal_score" in result["items"][0] and result["items"][0]["personal_eligibility"] == "requires_verification"
                assert client.get(route, headers=headers, params={"sort": "relevance"}).json()["total"] == 1
                other, _ = register(client, "SeparateCatalog")
                assert client.post(f"{PREFIX}/businesses/me", headers=other, json={"name": "Separate Business"}).status_code == 201
                assert client.get(route, headers=other, params=personal_params).json()["total"] == 0
                db.tenders.update_one({"_id": tender["_id"]}, {"$set": {"match_evidence_revision": "new-evidence"}})
                assert client.get(route, headers=headers, params=personal_params).json()["total"] == 0
                assert run_task(db, Settings(), "reminders")["status"] == "succeeded"
        finally:
            connection.drop_database(db.name)
