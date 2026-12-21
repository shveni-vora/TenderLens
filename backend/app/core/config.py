"""Typed environment configuration for the API and database utilities."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]
DEV_SECRET = "dev-only-change-before-production"


class Settings(BaseSettings):
    APP_NAME: str = "TenderLens API"
    APP_ENV: Literal["development", "test", "production"] = "development"
    APP_DEBUG: bool = False
    API_V1_PREFIX: str = Field("/api/v1", pattern=r"^(/[a-z0-9_-]+)+$")
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    MONGODB_URI: str = "mongodb://127.0.0.1:27017"
    MONGODB_DB_NAME: str = "tenderlens"
    MONGODB_TIMEOUT_MS: int = Field(5000, ge=100)
    MATCH_WEIGHTS: dict[str, int] = {
        "industry": 25, "product_service": 30, "technical": 20, "geography": 10, "tender_value": 15,
    }
    MATCH_CANDIDATE_LIMIT: int = Field(100, ge=1, le=250)

    @field_validator("MATCH_WEIGHTS")
    @classmethod
    def validate_match_weights(cls, weights):
        if set(weights) != {"industry", "product_service", "technical", "geography", "tender_value"} or (
            any(value < 0 for value in weights.values()) or sum(weights.values()) != 100
        ):
            raise ValueError("Matching weights must include all five dimensions and total 100.")
        return weights
    COLLECTION_ENABLE_RAJASTHAN_PROBE: bool = False
    COLLECTION_TIMEOUT_SECONDS: float = Field(12, ge=1, le=30)
    COLLECTION_INTERVAL_SECONDS: float = Field(5, ge=5, le=60)
    COLLECTION_RETRIES: int = Field(1, ge=0, le=2)
    COLLECTION_BACKOFF_SECONDS: float = Field(5, ge=1, le=30)
    COLLECTION_MAX_REQUESTS: int = Field(8, ge=1, le=20)
    DOCUMENT_STORAGE_DIR: Path = Path("data/downloads/documents")
    DOCUMENT_APPROVED_PDF_PREFIXES: list[str] = ["https://diprfile.rajasthan.gov.in/nitRelease/"]
    DOCUMENT_MAX_BYTES: int = Field(20_000_000, ge=5, le=100_000_000)
    DOCUMENT_DOWNLOAD_TIMEOUT_SECONDS: float = Field(20, ge=1, le=60)
    DOCUMENT_DOWNLOAD_RETRIES: int = Field(1, ge=0, le=2)
    DOCUMENT_RETRY_BACKOFF_SECONDS: float = Field(3, ge=0, le=15)
    DOCUMENT_PROCESS_TIMEOUT_SECONDS: float = Field(60, ge=1, le=180)
    DOCUMENT_MAX_PAGES: int = Field(100, ge=1, le=200)
    DOCUMENT_MAX_CHARS_PER_PAGE: int = Field(40_000, ge=100, le=100_000)
    DOCUMENT_TABLE_PAGES: int = Field(20, ge=0, le=100)
    DOCUMENT_SCAN_TEXT_THRESHOLD: int = Field(20, ge=1, le=200)

    SCHEDULE_COLLECTION_MINUTES: int = Field(60, ge=0, le=10080)
    SCHEDULE_DOCUMENTS_MINUTES: int = Field(10, ge=0, le=10080)
    SCHEDULE_RECOMMENDATIONS_MINUTES: int = Field(30, ge=0, le=10080)
    SCHEDULE_REMINDERS_MINUTES: int = Field(15, ge=0, le=10080)
    SCHEDULE_COLLECTION_LIMIT: int = Field(25, ge=1, le=100)
    SCHEDULE_DOCUMENT_LIMIT: int = Field(8, ge=1, le=25)
    SCHEDULE_MATCH_LOOKBACK_DAYS: int = Field(7, ge=1, le=30)
    SCHEDULE_SHORTLIST_BATCH_SIZE: int = Field(200, ge=1, le=1000)

    JWT_SECRET_KEY: str = DEV_SECRET
    JWT_ALGORITHM: Literal["HS256"] = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(15, ge=1, le=60)
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = Field(7, ge=1, le=30)
    CORS_ORIGINS: Annotated[list[str], NoDecode] = [
        "http://localhost:5173", "http://127.0.0.1:5173",
    ]

    model_config = SettingsConfigDict(
        env_file=(ROOT / ".env", ROOT / "backend" / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value):
        if isinstance(value, str):
            if value.strip().startswith("["):
                return json.loads(value)
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def check_production_settings(self):
        if self.APP_ENV == "production":
            if self.JWT_SECRET_KEY == DEV_SECRET or len(self.JWT_SECRET_KEY) < 32:
                raise ValueError("Production requires a strong JWT secret of at least 32 characters")
            if self.APP_DEBUG or not self.CORS_ORIGINS or any(
                not origin.startswith("https://") or "*" in origin for origin in self.CORS_ORIGINS
            ):
                raise ValueError("Production requires debug disabled and explicit HTTPS origins")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
