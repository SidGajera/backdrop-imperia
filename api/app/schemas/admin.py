from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

AdminRole = Literal["owner", "manager", "support", "content"]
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
    totp_code: str = Field(min_length=6, max_length=16)


class AdminTwoFactorConfirmRequest(BaseModel):
    code: str = Field(min_length=6, max_length=10)


class AdminUserOut(BaseModel):
    id: int
    public_id: str
    email: str
    full_name: str
    role: str
    status: str
    totp_enabled: bool
    permissions: list[str] = Field(default_factory=list)
    csrf_token: str | None = None
    last_login_at: datetime | None = None


class AdminUserCreate(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=12, max_length=256)
    role: AdminRole = "support"


class AdminUserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    role: AdminRole | None = None
    status: Literal["active", "disabled"] | None = None


class AdminPasswordResetRequest(BaseModel):
    new_password: str = Field(min_length=12, max_length=256)


class AdminSessionOut(BaseModel):
    public_id: str
    ip_address: str | None
    user_agent: str | None
    created_at: datetime
    expires_at: datetime
    is_current: bool = False


class AdminVariantCreate(BaseModel):
    sku: str = Field(min_length=2, max_length=64)
    size_label: str = Field(min_length=2, max_length=40)
    width_ft: int | None = Field(default=None, gt=0)
    height_ft: int | None = Field(default=None, gt=0)
    price_paise: int = Field(gt=0)
    stock_qty: int | None = Field(default=None, ge=0)
    sort_order: int = Field(default=0, ge=0)
    status: Literal["active", "inactive"] = "active"


class AdminVariantUpdate(BaseModel):
    sku: str | None = Field(default=None, min_length=2, max_length=64)
    size_label: str | None = Field(default=None, min_length=2, max_length=40)
    width_ft: int | None = Field(default=None, gt=0)
    height_ft: int | None = Field(default=None, gt=0)
    price_paise: int | None = Field(default=None, gt=0)
    stock_qty: int | None = Field(default=None, ge=0)
    sort_order: int | None = Field(default=None, ge=0)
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
    seo_title: str | None = Field(default=None, max_length=200)
    seo_description: str | None = Field(default=None, max_length=320)
    starting_price_paise: int = Field(gt=0)
    is_featured: bool = False
    status: CatalogStatus = "draft"
    collection_slugs: list[str] = Field(default_factory=list)
    variants: list[AdminVariantCreate] = Field(default_factory=list)


class AdminProductUpdate(BaseModel):
    slug: str | None = Field(default=None, min_length=2, max_length=180, pattern=r"^[a-z0-9-]+$")
    name: str | None = Field(default=None, min_length=2, max_length=200)
    occasion: str | None = Field(default=None, min_length=2, max_length=64)
    style: str | None = None
    badge: str | None = None
    short_description: str | None = Field(default=None, min_length=4, max_length=500)
    description: str | None = None
    seo_title: str | None = Field(default=None, max_length=200)
    seo_description: str | None = Field(default=None, max_length=320)
    starting_price_paise: int | None = Field(default=None, gt=0)
    is_featured: bool | None = None
    status: CatalogStatus | None = None
    collection_slugs: list[str] | None = None


class AdminBulkStatusRequest(BaseModel):
    product_ids: list[int] = Field(min_length=1, max_length=200)
    status: CatalogStatus


class AdminCollectionCreate(BaseModel):
    slug: str = Field(min_length=2, max_length=180, pattern=r"^[a-z0-9-]+$")
    name: str = Field(min_length=2, max_length=160)
    collection_type: str = Field(default="occasion", max_length=32)
    intro_copy: str | None = None
    seo_title: str | None = Field(default=None, max_length=180)
    seo_description: str | None = Field(default=None, max_length=320)
    sort_order: int = Field(default=0, ge=0)
    status: CatalogStatus = "published"


class AdminCollectionUpdate(BaseModel):
    slug: str | None = Field(default=None, min_length=2, max_length=180, pattern=r"^[a-z0-9-]+$")
    name: str | None = Field(default=None, min_length=2, max_length=160)
    intro_copy: str | None = None
    seo_title: str | None = Field(default=None, max_length=180)
    seo_description: str | None = Field(default=None, max_length=320)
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
    is_primary: bool | None = None


class AdminOrderStatusUpdate(BaseModel):
    status: OrderStatus


class AdminOrderNoteCreate(BaseModel):
    note: str = Field(min_length=2, max_length=2000)


class AdminOrderRefundCreate(BaseModel):
    amount_paise: int = Field(gt=0)
    reason: str = Field(min_length=3, max_length=500)
    reference: str | None = Field(default=None, max_length=120)


class AdminEnquiryStatusUpdate(BaseModel):
    status: EnquiryStatus
    admin_notes: str | None = Field(default=None, max_length=1000)
    assigned_to_user_id: int | None = None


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


class AdminCouponCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    discount_type: Literal["percent", "flat"]
    discount_value: int = Field(gt=0)
    min_order_paise: int = Field(default=0, ge=0)
    max_discount_paise: int | None = Field(default=None, gt=0)
    usage_limit: int | None = Field(default=None, gt=0)
    first_order_only: bool = False
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    status: Literal["active", "inactive"] = "active"


class AdminCouponUpdate(BaseModel):
    discount_type: Literal["percent", "flat"] | None = None
    discount_value: int | None = Field(default=None, gt=0)
    min_order_paise: int | None = Field(default=None, ge=0)
    max_discount_paise: int | None = Field(default=None, gt=0)
    usage_limit: int | None = Field(default=None, gt=0)
    first_order_only: bool | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    status: Literal["active", "inactive"] | None = None


class AdminSiteSettingsUpdate(BaseModel):
    settings: dict[str, str] = Field(default_factory=dict)


class AuditLogOut(BaseModel):
    id: int
    actor_user_id: int | None
    action: str
    entity_type: str
    entity_id: str
    before_json: dict[str, Any] | None = None
    after_json: dict[str, Any] | None = None
    changes_json: dict[str, Any] | None
    ip_address: str | None
    created_at: datetime
