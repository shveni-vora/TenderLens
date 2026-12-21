"""Persist, rotate, and revoke browser sessions."""

from datetime import datetime, timedelta, timezone

from bson import ObjectId
from pymongo.database import Database

from app.core.config import get_settings
from app.core.security import TokenIdentity, create_token, read_token, token_digest


def active_session(identity: TokenIdentity) -> dict:
    return {
        "_id": identity.session_id,
        "user_id": identity.user_id,
        "expires_at": {"$gt": datetime.now(timezone.utc)},
        "revoked_at": None,
    }


def start_session(db: Database, user_id: ObjectId) -> tuple[TokenIdentity, str, datetime]:
    identity = TokenIdentity(user_id, ObjectId())
    now = datetime.now(timezone.utc).replace(microsecond=0)
    expires = now + timedelta(days=get_settings().JWT_REFRESH_TOKEN_EXPIRE_DAYS)
    refresh = create_token(identity, "refresh", expires)
    db.auth_sessions.insert_one({
        "_id": identity.session_id,
        "user_id": user_id,
        "refresh_digest": token_digest(refresh),
        "created_at": now,
        "expires_at": expires,
    })
    return identity, refresh, expires


def revoke_session(db: Database, identity: TokenIdentity) -> None:
    db.auth_sessions.update_one(
        active_session(identity),
        {"$set": {"revoked_at": datetime.now(timezone.utc)}, "$unset": {"refresh_digest": ""}},
    )


def rotate_session(db: Database, raw_token: str) -> tuple[TokenIdentity, str, datetime, dict] | None:
    identity = read_token(raw_token, "refresh")
    if identity is None:
        return None
    query = active_session(identity)
    session = db.auth_sessions.find_one(query)
    if session is None:
        return None
    user = db.users.find_one({"_id": identity.user_id, "is_active": True})
    if user is None:
        revoke_session(db, identity)
        return None

    expires = session["expires_at"].replace(tzinfo=timezone.utc)
    replacement = create_token(identity, "refresh", expires)
    rotated = db.auth_sessions.update_one(
        {**query, "refresh_digest": token_digest(raw_token)},
        {"$set": {"refresh_digest": token_digest(replacement)}},
    )
    if not rotated.modified_count:
        # A still-valid JWT with a different digest was already rotated.
        revoke_session(db, identity)
        return None
    return identity, replacement, expires, user
