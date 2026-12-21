"""Authentication and user schemas."""

from datetime import datetime
from enum import Enum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
CompanyName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]


class UserRole(str, Enum):
    CUSTOMER = "customer"
    ADMIN = "admin"


class UserRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: FullName
    email: EmailStr
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)
    company_name: CompanyName | None = None

    @field_validator("password")
    @classmethod
    def reject_blank_password(cls, password: str) -> str:
        if not password.strip():
            raise ValueError("Password must contain a non-whitespace character.")
        return password


class UserLoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class UserResponse(BaseModel):
    id: str
    full_name: str
    email: EmailStr
    role: UserRole
    company_name: str | None = None
    is_active: bool = True
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse
