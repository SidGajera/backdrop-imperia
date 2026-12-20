from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

AdminRole = Literal["owner", "admin", "staff"]
EnquiryStatus = Literal["new", "quoted", "won", "lost"]
OrderStatus = Literal[
    "pending_payment",
    "whatsapp_enquiry",
    "paid",
    "printing",
    "shipped",
    "delivered",
    "cancelled",
]
ReviewStatus = Literal["pending", "approved", "rejected"]
CatalogStatus = Literal["draft", "published", "archived"]


class AdminLoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)
    totp_code: str = Field(min_length=6, max_length=10)


class AdminUserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    status: str
    totp_enabled: bool


class AdminVariantCreate(BaseModel):
    sku: str = Field(min_length=2, max_length=64)
    size_label: str = Field(min_length=2, max_length=40)
    width_ft: int | None = Field(default=None, gt=0)
    height_ft: int | None = Field(default=None, gt=0)
    price_paise: int = Field(gt=0)
    sort_order: int = Field(default=0, ge=0)
    status: Literal["active", "inactive"] = "active"


class AdminVariantUpdate(BaseModel):
    size_label: str | None = Field(default=None, min_length=2, max_length=40)
    price_paise: int | None = Field(default=None, gt=0)
    status: Literal["active", "inactive"] | None = None


class AdminProductCreate(BaseModel):
    slug: str = Field(min_length=2, max_length=180, pattern=r"^[a-z0-9-]+$")
    name: str = Field(min_length=2, max_length=200)
    occasion: str = Field(min_length=2, max_length=64)
    style: str | None = Field(default=None, max_length=64)
    badge: str | None = Field(default=None, max_length=32)
    short_description: str = Field(min_length=4, max_length=500)
    description: str | None = None
    hsn_code: str = Field(default="6307", min_length=4, max_length=16)
    starting_price_paise: int = Field(gt=0)
    is_featured: bool = False
    status: CatalogStatus = "draft"
    collection_slugs: list[str] = Field(default_factory=list)
    variants: list[AdminVariantCreate] = Field(default_factory=list)


class AdminProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    occasion: str | None = Field(default=None, min_length=2, max_length=64)
    style: str | None = None
    badge: str | None = None
    short_description: str | None = Field(default=None, min_length=4, max_length=500)
    description: str | None = None
    starting_price_paise: int | None = Field(default=None, gt=0)
    is_featured: bool | None = None
    status: CatalogStatus | None = None


class AdminCollectionCreate(BaseModel):
    slug: str = Field(min_length=2, max_length=180, pattern=r"^[a-z0-9-]+$")
    name: str = Field(min_length=2, max_length=160)
    collection_type: str = Field(default="occasion", max_length=32)
    intro_copy: str | None = None
    sort_order: int = Field(default=0, ge=0)
    status: CatalogStatus = "published"


class AdminCollectionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    intro_copy: str | None = None
    sort_order: int | None = Field(default=None, ge=0)
    status: CatalogStatus | None = None


class AdminMediaRegister(BaseModel):
    object_key: str = Field(min_length=1, max_length=512)
    asset_type: Literal["image", "video"] = "image"
    mime_type: str = Field(min_length=3, max_length=64)
    width: int | None = Field(default=None, gt=0)
    height: int | None = Field(default=None, gt=0)
    alt_text: str = Field(min_length=3, max_length=300)
    product_id: int | None = None
    sort_order: int = Field(default=0, ge=0)
    status: Literal["pending", "ready", "failed"] = "ready"


class AdminMediaUpdate(BaseModel):
    alt_text: str | None = Field(default=None, min_length=3, max_length=300)
    product_id: int | None = None
    sort_order: int | None = Field(default=None, ge=0)


class AdminOrderStatusUpdate(BaseModel):
    status: OrderStatus


class AdminEnquiryStatusUpdate(BaseModel):
    status: EnquiryStatus
    admin_notes: str | None = Field(default=None, max_length=1000)


class AdminReviewModeration(BaseModel):
    status: ReviewStatus


class AdminRedirectCreate(BaseModel):
    from_path: str = Field(min_length=1, max_length=512)
    to_path: str = Field(min_length=1, max_length=512)
    status_code: Literal[301, 302] = 301
    is_active: bool = True


class AdminRedirectUpdate(BaseModel):
    to_path: str | None = Field(default=None, min_length=1, max_length=512)
    status_code: Literal[301, 302] | None = None
    is_active: bool | None = None


class AuditLogOut(BaseModel):
    id: int
    actor_user_id: int | None
    action: str
    entity_type: str
    entity_id: str
    changes_json: dict[str, Any] | None
    ip_address: str | None
    created_at: datetime
