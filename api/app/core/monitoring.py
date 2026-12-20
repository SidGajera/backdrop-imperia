"""Optional Sentry error monitoring initializer (env-gated by SENTRY_DSN) with PII scrubbing."""

from __future__ import annotations

import logging
from typing import Any

from app.core.config import Settings

logger = logging.getLogger(__name__)

SENSITIVE_KEYS = frozenset(
    {
        "authorization",
        "cookie",
        "cookies",
        "set-cookie",
        "x-csrf-token",
        "password",
        "passwd",
        "secret",
        "token",
        "email",
        "phone",
        "customer_email",
        "customer_phone",
        "address",
        "address_line1",
        "address_line2",
        "gstin",
        "pan",
    }
)


def _scrub(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {
            k: "[REDACTED]" if str(k).lower() in SENSITIVE_KEYS else _scrub(v)
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [_scrub(item) for item in obj]
    return obj


def scrub_sentry_event(event: dict[str, Any], _hint: dict[str, Any]) -> dict[str, Any]:
    event.pop("user", None)
    if "request" in event and isinstance(event["request"], dict):
        req = event["request"]
        req.pop("cookies", None)
        req.pop("data", None)
        if "headers" in req:
            req["headers"] = _scrub(req["headers"])
    if "extra" in event:
        event["extra"] = _scrub(event["extra"])
    return event


def init_sentry(settings: Settings) -> bool:
    dsn = settings.sentry_dsn.strip()
    if not dsn:
        return False
    try:
        import sentry_sdk
    except ImportError:
        logger.warning("SENTRY_DSN is set but sentry-sdk is not installed.")
        return False

    sentry_sdk.init(
        dsn=dsn,
        environment=settings.app_env,
        release="backdrop-imperia-api@0.1.0",
        send_default_pii=False,
        before_send=scrub_sentry_event,
        traces_sample_rate=0.1 if settings.is_production else 0.0,
    )
    return True
