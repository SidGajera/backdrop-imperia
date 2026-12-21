from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.core.validation import (
    normalize_indian_phone,
    validate_optional_email,
    validate_pin_code,
)


class CartItemAddRequest(BaseModel):
    variant_id: int = Field(gt=0)
    quantity: int = Field(default=1, ge=1, le=50)


class CartItemUpdateRequest(BaseModel):
    quantity: int = Field(ge=0, le=50)


class CartItemOut(BaseModel):
    id: int
    product_id: int
    product_slug: str
    product_name: str
    variant_id: int
    sku: str
    size_label: str
    quantity: int
    unit_price_paise: int
    line_total_paise: int
    media_key: str | None = None
    media_alt: str | None = None


class CartOut(BaseModel):
    items: list[CartItemOut]
    item_count: int
    subtotal_paise: int
    shipping_paise: int
    shipping_status: Literal["free", "calculated", "pending_pin"] = "calculated"
    free_shipping_threshold_paise: int = 0
    amount_to_free_shipping_paise: int = 0
    total_paise: int


class CheckoutRequest(BaseModel):
    customer_name: str = Field(min_length=2, max_length=160)
    customer_phone: str = Field(max_length=24)
    customer_email: str | None = Field(default=None, max_length=254)
    address_line1: str = Field(min_length=4, max_length=255)
    address_line2: str | None = Field(default=None, max_length=255)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    pin_code: str = Field(max_length=16)
    gstin: str | None = Field(default=None, max_length=20)
    payment_method: Literal["razorpay", "whatsapp_enquiry"] = "razorpay"
    notes: str | None = Field(default=None, max_length=500)
    utm_source: str | None = Field(default=None, max_length=120)
    utm_medium: str | None = Field(default=None, max_length=120)
    utm_campaign: str | None = Field(default=None, max_length=160)
    fbclid: str | None = Field(default=None, max_length=255)
    gclid: str | None = Field(default=None, max_length=255)
    marketing_consent: bool = False

    @field_validator("customer_phone")
    @classmethod
    def _validate_customer_phone(cls, value: str) -> str:
        return normalize_indian_phone(value)

    @field_validator("customer_email")
    @classmethod
    def _validate_customer_email(cls, value: str | None) -> str | None:
        return validate_optional_email(value)

    @field_validator("pin_code")
    @classmethod
    def _validate_pin_code(cls, value: str) -> str:
        return validate_pin_code(value)


class OrderItemOut(BaseModel):
    title_snapshot: str
    size_label_snapshot: str
    sku_snapshot: str
    hsn_code: str
    quantity: int
    unit_price_paise: int
    line_total_paise: int


class OrderSummaryOut(BaseModel):
    order_number: str
    invoice_number: str | None
    status: str
    payment_method: str
    subtotal_paise: int
    discount_paise: int
    shipping_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    total_paise: int
    currency: str
    place_of_supply: str | None
    items: list[OrderItemOut]
    whatsapp_url: str | None = None
    invoice_url: str
    created_at: datetime


class CheckoutResponse(BaseModel):
    order: OrderSummaryOut
    razorpay_order_id: str | None = None
    razorpay_key_id: str | None = None
    razorpay_amount_paise: int | None = None
    razorpay_mode: str | None = None
    test_signature_preview: str | None = None


class RazorpayVerifyRequest(BaseModel):
    order_number: str = Field(min_length=3, max_length=40)
    razorpay_order_id: str = Field(min_length=3, max_length=128)
    razorpay_payment_id: str = Field(min_length=3, max_length=128)
    razorpay_signature: str = Field(min_length=8, max_length=256)


class PaymentVerifyResponse(BaseModel):
    order_number: str
    status: str
    payment_status: str
    already_processed: bool = False


class WebhookResponse(BaseModel):
    status: str
    event_id: str | None = None
    order_number: str | None = None
