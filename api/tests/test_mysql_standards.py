import os
from urllib.parse import quote_plus

import pytest
from app.core.config import Settings, get_settings
from app.core.storage_keys import validate_storage_key
from app.core.urls import api_url, media_url, site_url
from pydantic import ValidationError
from sqlalchemy import create_engine, text


def test_storage_key_validation_rules() -> None:
    assert (
        validate_storage_key("images/2026/12/01abc/960.webp")
        == "images/2026/12/01abc/960.webp"
    )
    for bad in (
        "",
        "/images/a.webp",
        "images/Upper.webp",
        "images/has space.webp",
        "images/../secret.txt",
        "https://cdn.example.com/a.webp",
        "images/port:8080/a.webp",
        "a" * 256,
    ):
        with pytest.raises(ValueError):
            validate_storage_key(bad)


def test_dedicated_url_builders() -> None:
    assert media_url("images/2026/12/abc/960.webp").endswith("/images/2026/12/abc/960.webp")
    assert site_url("/shop").endswith("/shop")
    assert api_url("/api/v1/health").endswith("/api/v1/health")


def test_production_settings_reject_http_and_localhost() -> None:
    with pytest.raises(ValidationError):
        Settings(
            app_env="production",
            site_url="http://backdropimperia.com",
            admin_url="https://backdropimperia.com/admin",
            api_public_url="https://backdropimperia.com",
            media_base_url="https://media.backdropimperia.com",
        )
    with pytest.raises(ValidationError):
        Settings(
            app_env="production",
            site_url="https://localhost:3000",
            admin_url="https://backdropimperia.com/admin",
            api_public_url="https://backdropimperia.com",
            media_base_url="https://media.backdropimperia.com",
        )
    with pytest.raises(ValidationError):
        Settings(
            app_env="development",
            cors_origins="*",
        )


def test_media_url_and_redirect_allowlist() -> None:
    s = Settings(
        app_env="production",
        site_url="https://backdropimperia.com",
        admin_url="https://admin.backdropimperia.com",
        api_public_url="https://api.backdropimperia.com",
        media_base_url="https://media.backdropimperia.com/",
        cors_origins="",
    )
    assert s.media_url("images/2026/12/abc/1280.webp") == (
        "https://media.backdropimperia.com/images/2026/12/abc/1280.webp"
    )
    with pytest.raises(ValueError):
        s.media_url("https://cdn.example.com/evil.jpg")

    assert s.cors_origin_list == [
        "https://backdropimperia.com",
        "https://admin.backdropimperia.com",
    ]
    assert s.is_allowed_redirect_target("/shop") is True
    assert s.is_allowed_redirect_target("https://backdropimperia.com/collections/newborn") is True
    assert s.is_allowed_redirect_target("https://evil.example.com/phish") is False
    assert s.is_allowed_redirect_target("//evil.example.com/phish") is False


def test_live_mysql_standards_and_fulltext() -> None:
    settings = get_settings()
    pw = quote_plus(settings.mysql_password)
    if not pw:
        pytest.skip("MySQL password not configured in environment.")
    url = (
        os.getenv("TEST_DATABASE_URL")
        or f"mysql+pymysql://{settings.mysql_user}:{pw}"
        f"@{settings.mysql_host}:{settings.mysql_port}/{settings.mysql_database}?charset=utf8mb4"
    )
    engine = create_engine(url, future=True)
    try:
        with engine.connect() as conn:
            ver = conn.execute(text("SELECT VERSION()")).scalar()
            assert ver is not None

            collation = conn.execute(
                text(
                    "SELECT TABLE_COLLATION FROM information_schema.TABLES "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'products'"
                )
            ).scalar()
            assert collation == "utf8mb4_0900_ai_ci"

            # Verify no full URLs are stored in media_assets or media_variants
            bad_assets = conn.execute(
                text("SELECT COUNT(*) FROM media_assets WHERE storage_key LIKE 'http%'")
            ).scalar()
            bad_variants = conn.execute(
                text("SELECT COUNT(*) FROM media_variants WHERE storage_key LIKE 'http%'")
            ).scalar()
            assert bad_assets == 0
            assert bad_variants == 0

            # Verify real MySQL FULLTEXT search executes cleanly
            rows = conn.execute(
                text(
                    "SELECT slug FROM products "
                    "WHERE MATCH(name, short_description, description) "
                    "AGAINST('Backdrop' IN NATURAL LANGUAGE MODE) LIMIT 5"
                )
            ).fetchall()
            assert len(rows) >= 1

            # Verify lookup join tables and media child tables exist and are populated
            assert (conn.execute(text("SELECT COUNT(*) FROM occasions")).scalar() or 0) >= 1
            assert (conn.execute(text("SELECT COUNT(*) FROM styles")).scalar() or 0) >= 1
            assert (conn.execute(text("SELECT COUNT(*) FROM media_variants")).scalar() or 0) >= 1
            assert (conn.execute(text("SELECT COUNT(*) FROM product_media")).scalar() or 0) >= 1
    finally:
        engine.dispose()
