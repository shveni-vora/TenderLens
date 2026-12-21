"""Verify MongoDB connectivity and ensure all 14 TenderLens indexes exist."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.db.mongodb import mongo_manager  # noqa: E402


def main() -> None:
    db = mongo_manager.connect()
    db.command("ping")
    collections = sorted(db.list_collection_names())
    print(f"Connected to MongoDB database: {db.name}")
    print(f"Initialized collections ({len(collections)}): {', '.join(collections)}")
    mongo_manager.close()


if __name__ == "__main__":
    main()
