from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: str = Field(default="development")
    app_name: str = Field(default="Backdrop Imperia API")
    api_v1_prefix: str = Field(default="/api/v1")

    site_url: str = Field(default="http://localhost:3000")
    api_url: str = Field(default="http://localhost:8000")
    cors_origins: str = Field(default="http://localhost:3000")

    # Database (native MySQL 8.4)
    database_url: str | None = Field(default=None)
    mysql_host: str = Field(default="localhost")
    mysql_port: int = Field(default=3306)
    mysql_database: str = Field(default="backdrop")
    mysql_user: str = Field(default="backdrop_app")
    mysql_password: str = Field(default="")

    # Auth
    jwt_secret: str = Field(default="dev-only-change-me")
    jwt_refresh_secret: str = Field(default="dev-only-refresh-change-me")
    admin_totp_issuer: str = Field(default="Backdrop Imperia")

    # Media storage adapter ("local" for dev outside repo, "s3" for R2/B2 in production)
    media_storage_driver: Literal["local", "s3"] = Field(default="local")
    media_local_root: str = Field(default="../media-storage")
    media_cdn_url: str = Field(default="http://localhost:8000/api/v1/media/files")
    media_signing_secret: str = Field(default="dev-only-media-signing-change-me")
    media_max_upload_bytes: int = Field(default=26_214_400)

    # S3-compatible object storage (used when media_storage_driver == "s3")
    s3_endpoint: str = Field(default="")
    s3_region: str = Field(default="auto")
    s3_bucket: str = Field(default="backdrop-media")
    s3_access_key: str = Field(default="")
    s3_secret_key: str = Field(default="")

    # Payments (Razorpay)
    razorpay_key_id: str = Field(default="")
    razorpay_key_secret: str = Field(default="")
    razorpay_webhook_secret: str = Field(default="dev-only-webhook-secret-change-me")

    # GST & seller metadata for invoices
    seller_legal_name: str = Field(default="Backdrop Imperia")
    seller_address: str = Field(default="Surat, Gujarat, India")
    seller_state: str = Field(default="Gujarat")
    seller_gstin: str = Field(default="24AAAAA0000A1Z5")
    gst_rate_percent: int = Field(default=12)
    shipping_flat_paise: int = Field(default=0)
    # Anti-spam & notifications
    turnstile_secret_key: str = Field(default="")
    smtp_host: str = Field(default="")
    smtp_port: int = Field(default=587)
    smtp_user: str = Field(default="")
    smtp_password: str = Field(default="")
    owner_email: str = Field(default="")
    owner_whatsapp_number: str = Field(default="")
    sentry_dsn: str = Field(default="")

    # Marketing server-side events
    ga4_measurement_id: str = Field(default="")
    ga4_api_secret: str = Field(default="")
    meta_pixel_id: str = Field(default="")
    meta_capi_token: str = Field(default="")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def effective_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return (
            f"mysql+pymysql://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}?charset=utf8mb4"
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @computed_field  # type: ignore[prop-decorator]
    @property
    def resolved_media_local_root(self) -> Path:
        raw = Path(self.media_local_root)
        if raw.is_absolute():
            return raw
        return (REPO_ROOT / raw).resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
