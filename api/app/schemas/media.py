from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

ALLOWED_IMAGE_MIMES = frozenset(
    {
        "image/jpeg",
        "image/png",
        "image/webp",
        "image/avif",
    }
)
ALLOWED_VIDEO_MIMES = frozenset(
    {
        "video/mp4",
        "video/quicktime",
        "video/webm",
    }
)
ALLOWED_MEDIA_MIMES = ALLOWED_IMAGE_MIMES | ALLOWED_VIDEO_MIMES


class SignedUploadRequest(BaseModel):
    asset_type: Literal["images", "video"] = "images"
    asset_id: str | None = Field(
        default=None,
        min_length=4,
        max_length=64,
        pattern=r"^[a-zA-Z0-9_-]+$",
    )
    variant: str = Field(
        default="original",
        min_length=1,
        max_length=64,
        pattern=r"^[a-zA-Z0-9_-]+$",
    )
    ext: str = Field(min_length=2, max_length=10, pattern=r"^[a-zA-Z0-9]+$")
    content_type: str = Field(min_length=3, max_length=64)
    max_bytes: int = Field(gt=0)


class SignedUploadResponse(BaseModel):
    driver: str
    object_key: str
    upload_url: str
    method: str
    headers: dict[str, str]
    expires_at: int
    public_url: str


class MediaAssetRegisterRequest(BaseModel):
    object_key: str = Field(min_length=1, max_length=512)
    main_storage_key: str | None = Field(default=None, max_length=255)
    thumb_storage_key: str | None = Field(default=None, max_length=255)
    webp_quality: int | None = Field(default=None, ge=1, le=100)
    ssim_score: float | None = Field(default=None, ge=0.0, le=1.0)
    quality_flagged: bool = False
    asset_type: Literal["image", "video"]
    mime_type: str = Field(min_length=3, max_length=64)
    width: int | None = Field(default=None, gt=0)
    height: int | None = Field(default=None, gt=0)
    duration_seconds: int | None = Field(default=None, ge=0)
    alt_text: str = Field(min_length=1, max_length=300)
    blur_data_url: str | None = None
    variants_json: dict[str, Any] | None = None
    product_id: int | None = None
    sort_order: int = Field(default=0, ge=0)
    status: Literal["pending", "ready", "failed"] = "ready"


class MediaAssetResponse(BaseModel):
    id: int
    object_key: str
    main_storage_key: str | None = None
    thumb_storage_key: str | None = None
    webp_quality: int | None = None
    ssim_score: float | None = None
    quality_flagged: bool = False
    public_url: str
    thumb_url: str | None = None
    asset_type: str
    mime_type: str
    width: int | None
    height: int | None
    duration_seconds: int | None
    alt_text: str
    blur_data_url: str | None
    variants_json: dict[str, Any] | None
    product_id: int | None
    sort_order: int
    status: str
    created_at: datetime
