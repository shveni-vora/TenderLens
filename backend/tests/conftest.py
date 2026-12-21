"""Pytest fixtures for TenderLens backend tests."""

import mongomock
import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_db
from app.db.mongodb import REQUIRED_COLLECTIONS, ensure_indexes
from app.main import create_app, mongo_manager


@pytest.fixture(scope="session")
def _mock_mongo_client():
    client = mongomock.MongoClient()
    yield client
    client.close()


@pytest.fixture()
def mock_db(_mock_mongo_client):
    """Provide a clean in-memory MongoDB database via mongomock for each test."""
    db = _mock_mongo_client["tenderlens_test"]
    for name in REQUIRED_COLLECTIONS:
        db[name].delete_many({})
    ensure_indexes(db)
    return db


@pytest.fixture(scope="session")
def client(_mock_mongo_client):
    """Provide a session-scoped FastAPI TestClient to avoid Windows socketpair churn."""
    db = _mock_mongo_client["tenderlens_test"]
    ensure_indexes(db)

    orig_connect = mongo_manager.connect
    orig_close = mongo_manager.close
    mongo_manager.connect = lambda: db
    mongo_manager.close = lambda: None

    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    mongo_manager.connect = orig_connect
    mongo_manager.close = orig_close
