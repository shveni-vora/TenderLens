"""Opt-in validation against an isolated database on a real MongoDB server."""

from datetime import datetime, timezone
from os import getenv
from uuid import uuid4

import pytest
from bson import ObjectId
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError, WriteError

from app.db.schema import COLLECTIONS, apply_validators


def test_live_mongodb_enforces_schema_and_indexes():
    uri = getenv("TENDERLENS_TEST_MONGODB_URI")
    if not uri:
        pytest.skip("Set TENDERLENS_TEST_MONGODB_URI to an isolated development server")

    with MongoClient(uri, timeoutMS=5000) as client:
        db = client[f"tenderlens_schema_test_{uuid4().hex}"]
        try:
            assert db.command("ping")["ok"] == 1
            for _ in range(2):
                apply_validators(db)
                for name, definition in COLLECTIONS.items():
                    db[name].create_indexes(definition.indexes)

            collections = {entry["name"]: entry["options"] for entry in db.list_collections()}
            assert collections.keys() == COLLECTIONS.keys()
            for name, definition in COLLECTIONS.items():
                assert collections[name]["validator"]
                indexes = db[name].index_information()
                assert {index.document["name"] for index in definition.indexes} <= indexes.keys()

            assert db.auth_sessions.index_information()["expires_at_1"]["expireAfterSeconds"] == 0

            now = datetime.now(timezone.utc)
            tender = {
                "source_id": ObjectId(),
                "external_id": "test-1",
                "source_url": "https://example.test/notice",
                "title": "Integration test tender",
                "status": "open",
                "ingested_at": now,
                "created_at": now,
                "updated_at": now,
            }
            with pytest.raises(WriteError) as invalid:
                db.tenders.insert_one(tender.copy())
            assert invalid.value.code == 121

            db.tenders.insert_one({**tender, "is_demo": False})
            db.tenders.insert_one({**tender, "is_demo": True})
            with pytest.raises(DuplicateKeyError):
                db.tenders.insert_one({**tender, "is_demo": False})
        finally:
            client.drop_database(db.name)
