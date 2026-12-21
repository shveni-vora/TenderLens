"""Verify the phase-one health and schema contracts."""

import mongomock
import pytest
from fastapi.testclient import TestClient
from pymongo.errors import ServerSelectionTimeoutError

from app.api.deps import get_db
from app.db.mongodb import ensure_indexes
from app.db.schema import COLLECTIONS
from app.main import create_app


@pytest.fixture(scope="module")
def foundation_client():
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("app.main.verify_database", lambda: None)
        with TestClient(create_app()) as client:
            yield client


def test_readiness_reports_database_failure(foundation_client):
    class UnavailableDatabase:
        def command(self, _command):
            raise ServerSelectionTimeoutError("offline")

    foundation_client.app.dependency_overrides[get_db] = UnavailableDatabase
    assert foundation_client.get("/api/v1/health/live").status_code == 200
    for endpoint in ("/api/v1/health", "/api/v1/health/ready"):
        response = foundation_client.get(endpoint)
        assert response.status_code == 503
        assert response.json()["database"] == "unavailable"
        assert response.headers["X-Request-ID"]


def test_all_collection_indexes_can_be_applied_twice():
    db = mongomock.MongoClient().tenderlens
    ensure_indexes(db)
    ensure_indexes(db)

    assert set(db.list_collection_names()) == set(COLLECTIONS)
    assert db.users.index_information()["email_1"]["unique"]


def test_validation_error_omits_submitted_password(foundation_client):
    foundation_client.app.dependency_overrides[get_db] = lambda: mongomock.MongoClient().tenderlens
    response = foundation_client.post("/api/v1/auth/register", json={"password": "private"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert response.json()["error"]["request_id"] == response.headers["X-Request-ID"]
    assert "private" not in response.text
