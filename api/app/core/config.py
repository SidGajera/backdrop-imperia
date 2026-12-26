from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from pydantic import AliasChoices, Field, computed_field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
_DEV_LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "0.0.0.0", "::1"})


def _normalize_origin(raw_url: str) -> str | None:
    parsed = urlparse(raw_url.strip())
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}".lower()
    return None


def _is_https_non_local(raw_url: str) -> bool:
    parsed = urlparse(raw_url.strip())
    host = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and bool(host) and host not in _DEV_LOCAL_HOSTS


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

    # Single source of truth for every service URL.
    site_url: str = Field(default="http://localhost:3000")
    admin_url: str = Field(default="http://localhost:3000/admin")
    api_public_url: str = Field(
        default="http://localhost:8000",
        validation_alias=AliasChoices("API_PUBLIC_URL", "API_URL"),
    )
    api_internal_url: str = Field(
        default="http://127.0.0.1:8000",
        validation_alias=AliasChoices("API_INTERNAL_URL", "API_URL"),
    )
    media_base_url: str = Field(
        default="http://localhost:8000/api/v1/media/files",
        validation_alias=AliasChoices("MEDIA_BASE_URL", "MEDIA_CDN_URL"),
    )
    # Optional extra exact origins (comma-separated). Never allows "*".
    cors_origins: str = Field(default="")

    # Database (native MySQL 8.4)
    database_url: str | None = Field(default=None)
    mysql_host: str = Field(default="localhost")
    mysql_port: int = Field(default=3306)
    mysql_database: str = Field(default="backdrop")
    mysql_user: str = Field(default="backdrop_app")
    mysql_password: str = Field(default="")
    mysql_ssl_required: bool = Field(default=False)
    mysql_ssl_ca: str = Field(default="")

    # Connection pooling (serverless-safe defaults for Vercel + cloud MySQL)
    db_use_null_pool: bool = Field(default=False)
    db_pool_size: int = Field(default=2)
    db_max_overflow: int = Field(default=3)
    db_pool_timeout: int = Field(default=10)
    db_pool_recycle: int = Field(default=300)
    db_connect_timeout: int = Field(default=5)
    health_deep_token: str = Field(default="")

    # Conversion badge thresholds (real DB data only; 0 disables "New" until launch)
    badge_bestseller_min_orders: int = Field(default=5)
    badge_new_days: int = Field(default=0)

    # Append-only high-volume table retention windows (days)
    retention_days_audit_log: int = Field(default=365)
    retention_days_analytics_events: int = Field(default=90)
    retention_days_notifications: int = Field(default=180)

    # Auth
    jwt_secret: str = Field(default="dev-only-change-me")
    jwt_refresh_secret: str = Field(default="dev-only-refresh-change-me")
    admin_totp_issuer: str = Field(default="Backdrop Imperia")

    # Media storage adapter ("local" top-level /media in dev, "s3" in prod)
    media_storage_driver: Literal["local", "s3"] = Field(default="local")
    media_root: str = Field(
        default="media",
        validation_alias=AliasChoices("MEDIA_ROOT", "MEDIA_LOCAL_ROOT"),
    )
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

    # External provider endpoints (centralized so no source module hardcodes URLs)
    razorpay_api_url: str = Field(default="https://api.razorpay.com/v1/orders")
    turnstile_verify_url: str = Field(
        default="https://challenges.cloudflare.com/turnstile/v0/siteverify"
    )
    ga4_mp_url: str = Field(default="https://www.google-analytics.com/mp/collect")
    meta_graph_url: str = Field(default="https://graph.facebook.com/v20.0")
    whatsapp_share_base_url: str = Field(default="https://wa.me/")

    @model_validator(mode="after")
    def validate_urls_and_cors(self) -> "Settings":
        if "*" in self.cors_origins:
            raise ValueError("CORS_ORIGINS must not contain wildcard '*'.")

        if self.is_production:
            required_urls = {
                "SITE_URL": self.site_url,
                "ADMIN_URL": self.admin_url,
                "API_PUBLIC_URL": self.api_public_url,
                "MEDIA_BASE_URL": self.media_base_url,
            }
            for name, val in required_urls.items():
                if not val or not val.strip():
                    raise ValueError(f"{name} must be set in production.")
                if not _is_https_non_local(val):
                    raise ValueError(
                        f"{name} must use https:// and must not point to localhost in production "
                        f"(got {val!r})."
                    )
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def api_url(self) -> str:
        """Backwards-compatible alias for api_public_url."""
        return self.api_public_url

    @computed_field  # type: ignore[prop-decorator]
    @property
    def media_cdn_url(self) -> str:
        """Backwards-compatible alias for media_base_url."""
        return self.media_base_url

    @computed_field  # type: ignore[prop-decorator]
    @property
    def media_local_root(self) -> str:
        """Backwards-compatible alias for media_root."""
        return self.media_root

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
        origins: list[str] = []
        for candidate in (self.site_url, self.admin_url):
            origin = _normalize_origin(candidate)
            if origin and origin not in origins:
                origins.append(origin)
        for extra in self.cors_origins.split(","):
            origin = _normalize_origin(extra)
            if origin and origin not in origins:
                origins.append(origin)
        return origins

    @computed_field  # type: ignore[prop-decorator]
    @property
    def allowed_redirect_origins(self) -> list[str]:
        return list(self.cors_origin_list)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def resolved_media_local_root(self) -> Path:
        raw = Path(self.media_root)
        if raw.is_absolute():
            return raw
        return (REPO_ROOT / raw).resolve()

    def media_url(self, storage_key: str) -> str:
        """Delegate URL building to the dedicated `app.core.urls` module."""
        from app.core.urls import media_url as build_media_url

        return build_media_url(storage_key, settings=self)

    def is_allowed_redirect_target(self, target: str) -> bool:
        """Allow relative paths or absolute URLs matching SITE_URL / ADMIN_URL origins."""
        raw = target.strip()
        if not raw or "\x00" in raw or "\\" in raw:
            return False
        if raw.startswith("/") and not raw.startswith("//"):
            return True
        origin = _normalize_origin(raw)
        return bool(origin and origin in self.allowed_redirect_origins)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def media_url(storage_key: str) -> str:
    """Delegate to the single dedicated URL builder in `app.core.urls`."""
    from app.core.urls import media_url as build_media_url

    return build_media_url(storage_key)
