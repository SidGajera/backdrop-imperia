"""Structured JSON logging helper that redacts sensitive/PII keys."""

import json
import logging
from typing import Any

REDACTED_KEYS = frozenset(
    {
        "password",
        "password_hash",
        "totp_code",
        "totp_secret",
        "token",
        "secret",
        "authorization",
        "cookie",
        "email",
        "phone",
        "customer_phone",
        "customer_email",
    }
)


def scrub_pii(data: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for key, value in data.items():
        if key.lower() in REDACTED_KEYS:
            cleaned[key] = "[REDACTED]"
        elif isinstance(value, dict):
            cleaned[key] = scrub_pii(value)
        else:
            cleaned[key] = value
    return cleaned


class StructuredJsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        extra_data = getattr(record, "structured_data", None)
        if isinstance(extra_data, dict):
            payload["data"] = scrub_pii(extra_data)
        return json.dumps(payload, default=str)
