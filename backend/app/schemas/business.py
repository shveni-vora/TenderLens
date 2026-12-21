"""Private business-profile input and response models."""

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, model_validator

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
ListItem = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Items = Annotated[list[ListItem], Field(max_length=50)]
Money = Annotated[
    Decimal, Field(ge=0, max_digits=18, decimal_places=2),
    AfterValidator(lambda amount: amount.quantize(Decimal("0.01"))),
]


class RegistrationStatus(str, Enum):
    MSME = "msme"
    OTHER = "other"
    PENDING = "pending"
    UNREGISTERED = "unregistered"


class BusinessProfileInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Label
    business_type: Label | None = None
    industry: Label | None = None
    products: Items = Field(default_factory=list)
    services: Items = Field(default_factory=list)
    locations: Items = Field(default_factory=list)
    experience_years: Annotated[int, Field(strict=True, ge=0, le=200)] | None = None
    annual_turnover_inr: Money | None = None
    certifications: Items = Field(default_factory=list)
    technical_capabilities: Items = Field(default_factory=list)
    preferred_tender_min_inr: Money | None = None
    preferred_tender_max_inr: Money | None = None
    preferred_locations: Items = Field(default_factory=list)
    registration_status: RegistrationStatus | None = None
    other_registration: Label | None = None

    @model_validator(mode="after")
    def validate_preferences(self):
        minimum, maximum = self.preferred_tender_min_inr, self.preferred_tender_max_inr
        if minimum is not None and maximum is not None and minimum > maximum:
            raise ValueError("The minimum tender value must be at most the maximum tender value.")
        if self.registration_status == RegistrationStatus.OTHER and self.other_registration is None:
            raise ValueError("Enter the other registration type.")
        if self.registration_status != RegistrationStatus.OTHER and self.other_registration is not None:
            raise ValueError("Select Other to specify another registration type.")
        return self


class BusinessProfileResponse(BusinessProfileInput):
    id: str
    created_at: datetime
    updated_at: datetime
