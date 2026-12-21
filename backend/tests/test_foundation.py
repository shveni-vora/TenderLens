"""Tests for database schema registry, indexes, Swagger docs, and structured errors."""

from app.db.mongodb import COLLECTION_JSON_SCHEMAS, REQUIRED_COLLECTIONS
from app.modules import DOMAIN_MODULES


def test_collections_have_schemas_and_indexes(mock_db):
    assert len(REQUIRED_COLLECTIONS) == len(COLLECTION_JSON_SCHEMAS)
    for collection_name in REQUIRED_COLLECTIONS:
        assert collection_name in COLLECTION_JSON_SCHEMAS
        assert len(mock_db[collection_name].index_information()) >= 1


def test_all_15_domain_modules_registered():
    assert len(DOMAIN_MODULES) == 15


def test_openapi_swagger_and_request_id(client):
    docs_res = client.get("/docs")
    assert docs_res.status_code == 200

    health_res = client.get("/api/v1/health")
    assert health_res.status_code == 200
    assert "X-Request-ID" in health_res.headers


def test_structured_validation_error_envelope(client):
    res = client.post("/api/v1/auth/login", json={"email": "not-an-email"})
    assert res.status_code == 422
    body = res.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert "request_id" in body["error"]
