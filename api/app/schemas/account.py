from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.core.validation import (
    normalize_indian_phone,
    validate_optional_email,
    validate_pin_code,
)


def _req_email(value: str) -> str:
    clean = validate_optional_email(value)
    if not clean:
        raise ValueError("Enter a valid email address.")
    return clean


class RequestCodeRequest(BaseModel):
    email: str = Field(max_length=254)
    marketing_consent: bool = False
    consent_version: str = Field(default="2026-12-v1", max_length=32)
    website: str = Field(default="", max_length=200)
    turnstile_token: str | None = Field(default=None, max_length=2048)

    @field_validator("email")
    @classmethod
    def _val_email(cls, value: str) -> str:
        return _req_email(value)


class VerifyCodeRequest(BaseModel):
    email: str = Field(max_length=254)
    code: str = Field(min_length=6, max_length=10)
    marketing_consent: bool = False
    consent_version: str = Field(default="2026-12-v1", max_length=32)

    @field_validator("email")
    @classmethod
    def _val_email(cls, value: str) -> str:
        return _req_email(value)

    @field_validator("code")
    @classmethod
    def _val_code(cls, value: str) -> str:
        digits = "".join(ch for ch in value if ch.isdigit())
        if len(digits) != 6:
            raise ValueError("Enter the 6 digit code from your email.")
        return digits


class VerifyMagicLinkRequest(BaseModel):
    token: str = Field(min_length=16, max_length=200)


class CustomerPasswordLoginRequest(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def _val_email(cls, value: str) -> str:
        return _req_email(value)


class SetPasswordRequest(BaseModel):
    new_password: str = Field(min_length=8, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    phone: str | None = Field(default=None, max_length=24)
    marketing_consent: bool | None = None
    consent_version: str = Field(default="2026-12-v1", max_length=32)

    @field_validator("phone")
    @classmethod
    def _val_phone(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return normalize_indian_phone(value)


class AddressCreateRequest(BaseModel):
    recipient_name: str = Field(min_length=2, max_length=160)
    phone: str = Field(max_length=24)
    line1: str = Field(min_length=4, max_length=255)
    line2: str | None = Field(default=None, max_length=255)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    pin_code: str = Field(max_length=16)
    is_default: bool = False

    @field_validator("phone")
    @classmethod
    def _val_phone(cls, value: str) -> str:
        return normalize_indian_phone(value)

    @field_validator("pin_code")
    @classmethod
    def _val_pin(cls, value: str) -> str:
        return validate_pin_code(value)


class AddressUpdateRequest(BaseModel):
    recipient_name: str | None = Field(default=None, min_length=2, max_length=160)
    phone: str | None = Field(default=None, max_length=24)
    line1: str | None = Field(default=None, min_length=4, max_length=255)
    line2: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, min_length=2, max_length=100)
    state: str | None = Field(default=None, min_length=2, max_length=100)
    pin_code: str | None = Field(default=None, max_length=16)
    is_default: bool | None = None

    @field_validator("phone")
    @classmethod
    def _val_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_indian_phone(value)

    @field_validator("pin_code")
    @classmethod
    def _val_pin(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_pin_code(value)


class ShortlistCreateRequest(BaseModel):
    name: str = Field(default="My Shortlist", min_length=1, max_length=120)


class ShortlistItemAddRequest(BaseModel):
    product_id: int = Field(gt=0)
    variant_id: int | None = Field(default=None, gt=0)


class ShortlistShareToggleRequest(BaseModel):
    is_public: bool


class BackInStockCreateRequest(BaseModel):
    email: str | None = Field(default=None, max_length=254)
    product_id: int = Field(gt=0)
    variant_id: int | None = Field(default=None, gt=0)

    @field_validator("email")
    @classmethod
    def _val_email(cls, value: str | None) -> str | None:
        return validate_optional_email(value)


class CustomerProfileOut(BaseModel):
    public_id: str
    email: str | None
    email_verified: bool
    full_name: str
    phone: str | None
    has_password: bool
    marketing_consent: bool
    marketing_consent_at: datetime | None
    consent_version: str | None
    linked_orders_count: int = 0
    created_at: datetime


class CustomerSessionOut(BaseModel):
    public_id: str
    device_label: str | None
    ip_address: str | None
    is_current: bool
    created_at: datetime
    expires_at: datetime


class AddressOut(BaseModel):
    id: int
    recipient_name: str
    phone: str
    line1: str
    line2: str | None
    city: str
    state: str
    pin_code: str
    country: str
    is_default: bool


class GenericMessageOut(BaseModel):
    status: str = "ok"
    message: str
    extra: dict[str, Any] | None = None
