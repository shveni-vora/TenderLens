"""Account entry points and browser session cookies."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.api.deps import bearer_scheme, get_current_user, get_db
from app.core.config import get_settings
from app.core.security import TokenIdentity, create_token, read_token, verify_password
from app.modules.accounts import create_account, serialize_user
from app.modules.sessions import revoke_session, rotate_session, start_session
from app.schemas.auth import TokenResponse, UserLoginRequest, UserRegisterRequest, UserResponse, UserRole

COOKIE = "tenderlens_refresh"
router = APIRouter(prefix="/auth", tags=["authentication"])


def require_trusted_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin is not None and origin not in get_settings().CORS_ORIGINS:
        raise HTTPException(403, "Request origin is not allowed.")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Cross-site session requests are not allowed.")


def cookie_options() -> dict:
    settings = get_settings()
    return {
        "path": f"{settings.API_V1_PREFIX}/auth",
        "secure": settings.APP_ENV == "production",
        "httponly": True,
        "samesite": "strict",
    }


def clear_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE, **cookie_options())
    response.headers["Cache-Control"] = "no-store"


def session_response(
    response: Response, user: dict, identity: TokenIdentity, refresh: str, expires: datetime,
) -> TokenResponse:
    now = datetime.now(timezone.utc).replace(microsecond=0)
    access_expires = min(expires, now + timedelta(minutes=get_settings().JWT_ACCESS_TOKEN_EXPIRE_MINUTES))
    response.set_cookie(COOKIE, refresh, max_age=int((expires - now).total_seconds()), **cookie_options())
    response.headers["Cache-Control"] = "no-store"
    return TokenResponse(
        access_token=create_token(identity, "access", access_expires),
        expires_in=int((access_expires - now).total_seconds()),
        user=UserResponse(**serialize_user(user)),
    )


@router.post("/register", response_model=TokenResponse, status_code=201, dependencies=[Depends(require_trusted_origin)])
def register_customer(
    payload: UserRegisterRequest, response: Response, db: Database = Depends(get_db),
) -> TokenResponse:
    try:
        user = create_account(db, payload, UserRole.CUSTOMER)
    except DuplicateKeyError:
        raise HTTPException(409, "An account with this email already exists.") from None
    return session_response(response, user, *start_session(db, user["_id"]))


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(require_trusted_origin)])
def login_user(
    payload: UserLoginRequest, response: Response, db: Database = Depends(get_db),
) -> TokenResponse:
    user = db.users.find_one({"email": payload.email.lower()})
    verified = verify_password(payload.password, user["password_hash"] if user else None)
    if not verified or user is None or not user.get("is_active"):
        raise HTTPException(401, "Invalid email or password.")
    return session_response(response, user, *start_session(db, user["_id"]))


@router.post("/refresh", response_model=TokenResponse, dependencies=[Depends(require_trusted_origin)])
def refresh_session(
    response: Response, refresh: str | None = Cookie(default=None, alias=COOKIE), db: Database = Depends(get_db),
) -> TokenResponse | Response:
    rotated = rotate_session(db, refresh) if refresh else None
    if rotated is None:
        clear_cookie(response)
        raise HTTPException(401, "Session expired. Sign in again.", headers=dict(response.headers))
    identity, replacement, expires, user = rotated
    return session_response(response, user, identity, replacement, expires)


@router.post("/logout", status_code=204, dependencies=[Depends(require_trusted_origin)])
def logout(
    response: Response,
    refresh: str | None = Cookie(default=None, alias=COOKIE),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Database = Depends(get_db),
) -> None:
    identities = {
        read_token(refresh, "refresh") if refresh else None,
        read_token(credentials.credentials, "access") if credentials else None,
    }
    for identity in identities - {None}:
        revoke_session(db, identity)
    clear_cookie(response)


@router.get("/me", response_model=UserResponse)
def read_current_user(response: Response, current_user: dict = Depends(get_current_user)) -> UserResponse:
    response.headers["Cache-Control"] = "no-store"
    return UserResponse(**current_user)
