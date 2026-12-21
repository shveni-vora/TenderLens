"""Verify MongoDB connectivity and provision the database schema."""

import argparse

from pymongo.errors import PyMongoError

from app.core.config import get_settings
from app.core.observability import configure_logging, logger
from app.db.mongodb import ensure_indexes, mongo_manager
from app.db.schema import apply_validators


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("ping", "init"))
    args = parser.parse_args()
    configure_logging(get_settings().LOG_LEVEL)

    try:
        db = mongo_manager.connect()
        db.command("ping")
        if args.action == "init":
            apply_validators(db)
            ensure_indexes(db)
    except PyMongoError as exc:
        logger.error("database_command_failed", extra={"event_fields": {
            "action": args.action, "error_type": type(exc).__name__,
            "error_code": getattr(exc, "code", None),
        }})
        return 1
    finally:
        mongo_manager.close()

    logger.info("database_command_succeeded", extra={"event_fields": {"action": args.action}})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
