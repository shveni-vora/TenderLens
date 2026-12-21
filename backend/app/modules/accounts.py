"""Account creation and safe account views."""

from datetime import datetime, timezone

from pymongo.database import Database

from app.core.security import hash_password
from app.schemas.auth import UserRegisterRequest, UserRole


def create_account(db: Database, payload: UserRegisterRequest, role: UserRole) -> dict:
    now = datetime.now(timezone.utc)
    user = {
        "full_name": payload.full_name,
        "email": payload.email.lower(),
        "password_hash": hash_password(payload.password),
        "role": role.value,
        "company_name": payload.company_name,
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }
    db.users.insert_one(user)
    return user


def serialize_user(user: dict) -> dict:
    return {
        "id": str(user["_id"]),
        "full_name": user["full_name"],
        "email": user["email"],
        "role": user["role"],
        "company_name": user.get("company_name"),
        "is_active": user["is_active"],
        "created_at": user["created_at"],
    }
