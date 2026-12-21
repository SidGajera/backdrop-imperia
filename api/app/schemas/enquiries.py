from pydantic import BaseModel, Field, field_validator

from app.core.validation import (
    normalize_indian_phone,
    validate_dimension_ft,
    validate_optional_email,
    validate_shoot_date,
)


class EnquiryResponse(BaseModel):
    status: str = "received"
    reference_id: int | None = None
    whatsapp_url: str
    email_status: str
    message: str


class StudioSetEnquiryRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    phone: str = Field(max_length=24)
    studio_name: str | None = Field(default=None, max_length=160)
    city: str | None = Field(default=None, max_length=100)
    set_tier: str = Field(min_length=1, max_length=32)
    themes_notes: str | None = Field(default=None, max_length=1000)
    floor_sizes: str | None = Field(default=None, max_length=500)
    website: str = Field(default="", max_length=200)
    turnstile_token: str | None = Field(default=None, max_length=2048)

    @field_validator("phone")
    @classmethod
    def _validate_phone(cls, value: str) -> str:
        return normalize_indian_phone(value)


class CustomEnquiryRequest(BaseModel):
    name: str | None = Field(default=None, max_length=160)
    phone: str = Field(max_length=24)
    theme_or_design: str = Field(min_length=2, max_length=200)
    width_ft: str = Field(min_length=1, max_length=24)
    height_ft: str = Field(min_length=1, max_length=24)
    shoot_date: str | None = Field(default=None, max_length=64)
    city: str = Field(min_length=2, max_length=100)
    notes: str | None = Field(default=None, max_length=1000)
    website: str = Field(default="", max_length=200)
    turnstile_token: str | None = Field(default=None, max_length=2048)

    @field_validator("phone")
    @classmethod
    def _validate_phone(cls, value: str) -> str:
        return normalize_indian_phone(value)

    @field_validator("width_ft")
    @classmethod
    def _validate_width(cls, value: str) -> str:
        return validate_dimension_ft(value, "Width")

    @field_validator("height_ft")
    @classmethod
    def _validate_height(cls, value: str) -> str:
        return validate_dimension_ft(value, "Height")

    @field_validator("shoot_date")
    @classmethod
    def _validate_shoot_date(cls, value: str | None) -> str | None:
        return validate_shoot_date(value)


class ContactMessageRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    phone: str = Field(max_length=24)
    email: str | None = Field(default=None, max_length=254)
    message: str = Field(min_length=4, max_length=2000)
    website: str = Field(default="", max_length=200)
    turnstile_token: str | None = Field(default=None, max_length=2048)

    @field_validator("phone")
    @classmethod
    def _validate_phone(cls, value: str) -> str:
        return normalize_indian_phone(value)

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str | None) -> str | None:
        return validate_optional_email(value)
