"""Argon2id password hashing and purpose-bound JWTs."""

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from typing import Literal
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from bson import ObjectId
from bson.errors import InvalidId

from app.core.config import get_settings

TokenKind = Literal["access", "refresh"]
ISSUER = "tenderlens"
_password_hasher = PasswordHasher()
_dummy_hash = _password_hasher.hash(uuid4().hex)


@dataclass(frozen=True)
class TokenIdentity:
    user_id: ObjectId
    session_id: ObjectId


def hash_password(plain_password: str) -> str:
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str | None) -> bool:
    try:
        verified = _password_hasher.verify(password_hash or _dummy_hash, plain_password)
    except (VerificationError, InvalidHashError):
        return False
    return verified and bool(password_hash)


def create_token(identity: TokenIdentity, kind: TokenKind, expires_at: datetime) -> str:
    settings = get_settings()
    return jwt.encode(
        {
            "sub": str(identity.user_id),
            "sid": str(identity.session_id),
            "jti": uuid4().hex,
            "iss": ISSUER,
            "aud": f"tenderlens:{kind}",
            "iat": datetime.now(timezone.utc),
            "exp": expires_at,
        },
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
        headers={"typ": f"tenderlens-{kind}+jwt"},
    )


def read_token(token: str, kind: TokenKind) -> TokenIdentity | None:
    if len(token) > 2048:
        return None
    settings = get_settings()
    try:
        decoded = jwt.decode_complete(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            issuer=ISSUER,
            audience=f"tenderlens:{kind}",
            options={"require": ["sub", "sid", "jti", "iss", "aud", "iat", "exp"], "strict_aud": True},
        )
        if decoded["header"].get("typ") != f"tenderlens-{kind}+jwt":
            return None
        claims = decoded["payload"]
        if not isinstance(claims["sid"], str):
            return None
        return TokenIdentity(ObjectId(claims["sub"]), ObjectId(claims["sid"]))
    except (jwt.PyJWTError, InvalidId, TypeError, ValueError):
        return None


def token_digest(token: str) -> str:
    return sha256(token.encode("ascii")).hexdigest()
