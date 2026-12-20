"""Dedicated backend URL builder (PROMPT.md section 1.4).

This module and `web/src/lib/urls.ts` are the ONLY two files in the repository
allowed to build application or media URLs by joining a base URL with a path/key.
All base URLs come strictly from `app.core.config.get_settings()`.
"""

from __future__ import annotations

from app.core.config import Settings, get_settings
from app.core.storage_keys import validate_storage_key


def _join(base: str, path: str) -> str:
    clean_base = base.rstrip("/")
    clean_path = path.lstrip("/")
    return f"{clean_base}/{clean_path}" if clean_path else clean_base


def media_url(storage_key: str, settings: Settings | None = None) -> str:
    """Build the public URL for a relative storage_key."""
    cfg = settings or get_settings()
    validated = validate_storage_key(storage_key.strip().lstrip("/").lower())
    return _join(cfg.media_base_url, validated)


def site_url(path: str = "", settings: Settings | None = None) -> str:
    """Build a public storefront URL from a relative path."""
    cfg = settings or get_settings()
    return _join(cfg.site_url, path)


def api_url(path: str = "", settings: Settings | None = None) -> str:
    """Build a public API URL from a relative path."""
    cfg = settings or get_settings()
    return _join(cfg.api_public_url, path)


def admin_url(path: str = "", settings: Settings | None = None) -> str:
    """Build an admin panel URL from a relative path."""
    cfg = settings or get_settings()
    return _join(cfg.admin_url, path)
