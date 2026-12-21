"""Shared field normalization and validation helpers (PROMPT.md section 1.24)."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation

_PHONE_STRIP_RE = re.compile(r"[\s\-().]+")
_IN_MOBILE_RE = re.compile(r"^[6-9]\d{9}$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PIN_RE = re.compile(r"^\d{6}$")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_BARE_PREFIXES = frozenset({"", "+", "+91", "91", "0"})


def normalize_indian_phone(raw: str) -> str:
    """Normalize Indian mobile number to +91XXXXXXXXXX or raise plain-English ValueError."""
    if not isinstance(raw, str):
        raise ValueError("Enter your 10 digit WhatsApp number.")
    compact = _PHONE_STRIP_RE.sub("", raw.strip())
    if compact in _BARE_PREFIXES:
        raise ValueError("Enter your 10 digit WhatsApp number.")
    if compact.startswith("+91"):
        digits = compact[3:]
    elif compact.startswith("91") and len(compact) == 12:
        digits = compact[2:]
    elif compact.startswith("0") and len(compact) == 11:
        digits = compact[1:]
    else:
        digits = compact
    if not digits.isdigit() or len(digits) != 10:
        raise ValueError("Enter your 10 digit WhatsApp number.")
    if not _IN_MOBILE_RE.match(digits):
        raise ValueError("Enter a valid 10 digit Indian mobile number starting with 6, 7, 8 or 9.")
    return f"+91{digits}"


def validate_optional_email(raw: str | None) -> str | None:
    if raw is None:
        return None
    clean = raw.strip().lower()
    if not clean:
        return None
    if len(clean) > 254 or not _EMAIL_RE.match(clean):
        raise ValueError("Enter a valid email address.")
    return clean


def validate_pin_code(raw: str) -> str:
    digits = _PHONE_STRIP_RE.sub("", raw.strip())
    if not _PIN_RE.match(digits):
        raise ValueError("Enter a valid 6 digit Indian PIN code.")
    return digits


def validate_dimension_ft(raw: str, label: str) -> str:
    clean = raw.strip().lower().replace("ft", "").strip()
    try:
        val = Decimal(clean)
    except InvalidOperation as exc:
        raise ValueError(f"Enter a valid positive number for {label} (in feet).") from exc
    if val <= 0 or val > 50:
        raise ValueError(f"{label} must be between 1 and 50 feet.")
    # Preserve clean numeric string without trailing .0 when whole.
    if val == val.to_integral_value():
        return str(int(val))
    return str(val.normalize())


def validate_shoot_date(raw: str | None) -> str | None:
    if raw is None:
        return None
    clean = raw.strip()
    if not clean:
        return None
    if _ISO_DATE_RE.match(clean):
        try:
            parsed = date.fromisoformat(clean)
        except ValueError as exc:
            raise ValueError("Pick a valid shoot date.") from exc
        if parsed < date.today():
            raise ValueError("Shoot date cannot be in the past.")
    return clean
