"""FastAPI dependencies for database access and server-side authorization."""

from collections.abc import Callable

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.database import Database

from app.core.security import read_token
from app.db.mongodb import mongo_manager
from app.modules.accounts import serialize_user
from app.modules.sessions import active_session
from app.schemas.auth import UserRole

bearer_scheme = HTTPBearer(auto_error=False)


def get_db() -> Database:
    return mongo_manager.connect()


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Database = Depends(get_db),
) -> dict:
    identity = read_token(credentials.credentials, "access") if credentials else None
    if identity is None or db.auth_sessions.find_one(active_session(identity), {"_id": 1}) is None:
        raise HTTPException(401, "Missing, expired, or revoked access token.", headers={"WWW-Authenticate": "Bearer"})

    user = db.users.find_one({"_id": identity.user_id})
    if user is None or not user.get("is_active"):
        raise HTTPException(403, "User account is unavailable.")
    return serialize_user(user)


def require_role(*allowed_roles: UserRole) -> Callable:
    allowed_values = {role.value for role in allowed_roles}

    def role_guard(current_user: dict = Depends(get_current_user)) -> dict:
        if current_user["role"] not in allowed_values:
            raise HTTPException(403, "You do not have permission to access this resource.")
        return current_user

    return role_guard
