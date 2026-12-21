"""Customer authentication helpers (completely isolated from admin auth/cookies)."""

from __future__ import annotations

import contextlib
import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import Settings

CUST_ACCESS_COOKIE = "bi_cust_access"
CUST_REFRESH_COOKIE = "bi_cust_refresh"
CUST_CSRF_COOKIE = "bi_cust_csrf"
CUST_CSRF_HEADER = "x-customer-csrf-token"

ACCESS_TTL_MINUTES = 15
REFRESH_TTL_DAYS = 30
CODE_TTL_MINUTES = 10
MAX_CODE_ATTEMPTS = 5
MAX_FAILED_PASSWORDS = 5
CONSENT_VERSION = "2026-12-v1"
JWT_AUDIENCE = "backdrop-customer"

_hasher = PasswordHasher()
_DUMMY_HASH = _hasher.hash("customer-dummy-timing-equalizer-never-matches")


def _cust_signing_secret(settings: Settings) -> str:
    raw = f"customer-jwt-v1:{settings.jwt_secret}".encode()
    return hashlib.sha256(raw).hexdigest()


def hash_otp_or_token(settings: Settings, value: str) -> str:
    key = f"customer-otp-v1:{settings.jwt_secret}".encode()
    return hmac.new(key, value.strip().encode("utf-8"), hashlib.sha256).hexdigest()


def generate_login_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def generate_magic_token() -> str:
    return secrets.token_urlsafe(32)


def generate_share_token() -> str:
    return secrets.token_urlsafe(24)


def hash_customer_password(plain: str) -> str:
    return _hasher.hash(plain)


def verify_customer_password(plain: str, password_hash: str) -> bool:
    try:
        return bool(_hasher.verify(password_hash, plain))
    except (VerifyMismatchError, ValueError, TypeError):
        return False


def dummy_verify_customer_password(plain: str) -> None:
    with contextlib.suppress(VerifyMismatchError, ValueError, TypeError):
        _hasher.verify(_DUMMY_HASH, plain)


def customer_lockout_minutes(failed_attempts: int) -> int | None:
    if failed_attempts < MAX_FAILED_PASSWORDS:
        return None
    if failed_attempts < 7:
        return 1
    if failed_attempts < 9:
        return 5
    return 15


def generate_customer_csrf() -> str:
    return secrets.token_urlsafe(32)


def verify_customer_csrf(cookie_val: str | None, header_val: str | None) -> bool:
    if not cookie_val or not header_val:
        return False
    return hmac.compare_digest(cookie_val.strip(), header_val.strip())


def issue_customer_tokens(
    settings: Settings,
    customer_public_id: str,
    family_id: str | None = None,
) -> tuple[str, str, str, str, datetime]:
    """Return (access_jwt, refresh_jwt, refresh_jti, token_family_id, refresh_expires_at)."""
    now = datetime.now(UTC)
    fam = family_id or uuid4().hex
    jti = uuid4().hex
    secret = _cust_signing_secret(settings)
    access_exp = now + timedelta(minutes=ACCESS_TTL_MINUTES)
    refresh_exp = now + timedelta(days=REFRESH_TTL_DAYS)
    access_token = jwt.encode(
        {
            "sub": customer_public_id,
            "aud": JWT_AUDIENCE,
            "typ": "cust_access",
            "iat": int(now.timestamp()),
            "exp": int(access_exp.timestamp()),
        },
        secret,
        algorithm="HS256",
    )
    refresh_token = jwt.encode(
        {
            "sub": customer_public_id,
            "aud": JWT_AUDIENCE,
            "typ": "cust_refresh",
            "jti": jti,
            "fam": fam,
            "iat": int(now.timestamp()),
            "exp": int(refresh_exp.timestamp()),
        },
        secret,
        algorithm="HS256",
    )
    return access_token, refresh_token, jti, fam, refresh_exp


def decode_customer_token(settings: Settings, token: str, expected_typ: str) -> dict[str, Any]:
    secret = _cust_signing_secret(settings)
    payload: dict[str, Any] = jwt.decode(
        token,
        secret,
        algorithms=["HS256"],
        audience=JWT_AUDIENCE,
    )
    if payload.get("typ") != expected_typ:
        raise jwt.InvalidTokenError("Unexpected token type")
    return payload


def summarize_user_agent(ua: str | None) -> str:
    if not ua:
        return "Browser session"
    low = ua.lower()
    browser = (
        "Edge"
        if "edg/" in low
        else "Chrome"
        if "chrome" in low
        else "Firefox"
        if "firefox" in low
        else "Safari"
        if "safari" in low
        else "Browser"
    )
    device = (
        "iPhone"
        if "iphone" in low
        else "iPad"
        if "ipad" in low
        else "Android"
        if "android" in low
        else "Mac"
        if "mac os" in low
        else "Windows"
        if "windows" in low
        else "Device"
    )
    return f"{browser} on {device}"
