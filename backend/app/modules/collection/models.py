"""Adapter input and normalization shared with manual imports."""

import re
import unicodedata
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Annotated

from bson import Decimal128
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints, field_validator

IST = timezone(timedelta(hours=5, minutes=30))
Text = Annotated[str, StringConstraints(max_length=4000)]
MISSING = {"", "-", "—", "n/a", "na", "not available", "not specified"}
DATE_FIELDS = {"publication_date", "submission_deadline", "opening_date"}
AMOUNT_FIELDS = {"estimated_value", "emd_amount"}
STATUS_MAP = {
    "active": "open", "open": "open", "closed": "closed", "awarded": "awarded",
    "cancelled": "cancelled", "canceled": "cancelled", "withdrawn": "cancelled",
    "archived": "archived", "draft": "draft",
}


def clean(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).split())


class RawTender(BaseModel):
    model_config = ConfigDict(extra="forbid")

    external_id: str = Field(min_length=1, max_length=200)
    source_url: HttpUrl
    reference_number: Text | None = None
    title: Text | None = None
    issuing_organization: Text | None = None
    government_department: Text | None = None
    publication_date: Text | None = None
    submission_deadline: Text | None = None
    opening_date: Text | None = None
    location: Text | None = None
    category: Text | None = None
    estimated_value: Text | None = None
    emd_amount: Text | None = None
    status: Text | None = None
    document_urls: list[HttpUrl] | None = Field(default=None, max_length=100)
    corrigendum_urls: list[HttpUrl] | None = Field(default=None, max_length=25)

    @field_validator("external_id")
    @classmethod
    def normalize_identifier(cls, value: str) -> str:
        value = clean(value)
        if value.casefold() in MISSING:
            raise ValueError("A portal-assigned tender identifier is required")
        return value

    @field_validator("source_url", "document_urls", "corrigendum_urls")
    @classmethod
    def exclude_url_credentials(cls, value):
        urls = value if isinstance(value, list) else [value]
        if any(url is not None and (url.username or url.password) for url in urls):
            raise ValueError("URLs must not contain credentials")
        return value


class ManualImport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    records: list[dict] = Field(min_length=1, max_length=50)
    is_demo: bool = False


def parse_date(value: str) -> tuple[datetime | None, str]:
    date_only = bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{4}", value))
    parsed = None
    try:
        if re.match(r"^\d{4}-\d{2}-\d{2}(?:$|[ T])", value):
            parsed = datetime.fromisoformat(value)
    except ValueError:
        pass
    if parsed is None:
        for pattern in ("%d/%m/%Y", "%d-%m-%Y", "%d/%m/%Y %H:%M", "%d-%m-%Y %H:%M",
                        "%d/%m/%Y %I:%M %p", "%d-%m-%Y %I:%M %p"):
            try:
                parsed = datetime.strptime(value, pattern)
                break
            except ValueError:
                continue
    if parsed is None:
        return None, "unrecognized"
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=IST)
    status = "date_only" if date_only else "present"
    return parsed.astimezone(timezone.utc).replace(microsecond=parsed.microsecond // 1000 * 1000), status


def parse_amount(value: str) -> Decimal128 | None:
    value = re.sub(r"^(?:₹|(?:inr|rs\.?)\s*)\s*", "", value, flags=re.I).removesuffix("/-").strip()
    if not re.fullmatch(r"(?:\d{1,18}|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3})(?:\.\d{1,2})?", value):
        return None
    digits = value.replace(",", "")
    if len(digits.split(".")[0]) > 18:
        return None
    return Decimal128(Decimal(digits).quantize(Decimal("0.01")))


def normalize(raw: RawTender) -> dict:
    result = {"external_id": raw.external_id, "source_url": str(raw.source_url)}
    statuses = {}
    for field, original in raw.model_dump(exclude={"external_id", "source_url"}).items():
        if field == "corrigendum_urls":
            continue
        value = clean(original) if isinstance(original, str) else original
        status = "present"
        if value is None or isinstance(value, str) and value.casefold() in MISSING:
            value, status = None, "missing"
        elif field in DATE_FIELDS:
            value, status = parse_date(value)
        elif field in AMOUNT_FIELDS:
            value = parse_amount(value)
            status = "present" if value is not None else "unrecognized"
        elif field == "status":
            value = STATUS_MAP.get(value.casefold())
            status = "present" if value is not None else "unrecognized"
        elif field == "document_urls":
            value = sorted({str(url) for url in value})
        result[field] = value
        statuses[field] = status
    if raw.corrigendum_urls:
        result["corrigendum_urls"] = sorted({str(url) for url in raw.corrigendum_urls})
        result["document_urls"] = sorted(set(result["document_urls"] or []) | set(result["corrigendum_urls"]))
        statuses["document_urls"] = "present"
    result["field_status"] = statuses
    return result
