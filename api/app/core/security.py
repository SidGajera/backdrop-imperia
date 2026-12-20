"""Admin authentication & authorization core: Argon2id, JWT, TOTP 2FA, recovery codes, CSRF."""

import base64
import contextlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from io import BytesIO
from typing import Any
from uuid import uuid4

import jwt
import pyotp
import qrcode
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import Settings

ACCESS_COOKIE_NAME = "bi_admin_access"
REFRESH_COOKIE_NAME = "bi_admin_refresh"
CSRF_COOKIE_NAME = "bi_admin_csrf"
CSRF_HEADER_NAME = "x-csrf-token"

ACCESS_TTL_MINUTES = 15
REFRESH_TTL_DAYS = 7
MAX_FAILED_LOGINS = 5
RECOVERY_CODE_COUNT = 10

_hasher = PasswordHasher()
# Precomputed dummy hash to equalize timing when a user email is not found.
_DUMMY_HASH = _hasher.hash("dummy-timing-equalizer-never-matches-anything")


def hash_password(plain_password: str) -> str:
    return _hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bool(_hasher.verify(password_hash, plain_password))
    except (VerifyMismatchError, ValueError, TypeError):
        return False


def dummy_verify_password(plain_password: str) -> None:
    with contextlib.suppress(VerifyMismatchError, ValueError, TypeError):
        _hasher.verify(_DUMMY_HASH, plain_password)


def lockout_duration_minutes(failed_attempts: int) -> int | None:
    """Exponential backoff lockout starting after 5 failed attempts."""
    if failed_attempts < MAX_FAILED_LOGINS:
        return None
    if failed_attempts < 7:
        return 1
    if failed_attempts < 9:
        return 5
    if failed_attempts < 12:
        return 15
    return 60


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def verify_csrf_token(cookie_token: str | None, header_token: str | None) -> bool:
    if not cookie_token or not header_token:
        return False
    return hmac.compare_digest(cookie_token.strip(), header_token.strip())


def generate_totp_secret() -> str:
    return pyotp.random_base32()


def build_totp_uri(secret: str, email: str, issuer: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=issuer)


def build_totp_qr_data_url(uri: str) -> str:
    qr = qrcode.QRCode(version=1, box_size=5, border=2)
    qr.add_data(uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#14261E", back_color="#F4EFE6")
    buf = BytesIO()
    img.save(buf, format="PNG")
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def verify_totp_code(secret: str, code: str) -> bool:
    cleaned = code.strip().replace(" ", "")
    if not cleaned or not cleaned.isdigit() or len(cleaned) != 6:
        return False
    return bool(pyotp.TOTP(secret).verify(cleaned, valid_window=1))


def normalize_recovery_code(raw: str) -> str:
    return raw.strip().upper().replace("-", "").replace(" ", "")


def generate_recovery_codes(count: int = RECOVERY_CODE_COUNT) -> list[str]:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    codes: list[str] = []
    for _ in range(count):
        a = "".join(secrets.choice(alphabet) for _ in range(4))
        b = "".join(secrets.choice(alphabet) for _ in range(4))
        codes.append(f"{a}-{b}")
    return codes


def hash_recovery_code(raw_code: str) -> str:
    return _hasher.hash(normalize_recovery_code(raw_code))


def verify_recovery_code(raw_code: str, code_hash: str) -> bool:
    cleaned = normalize_recovery_code(raw_code)
    if len(cleaned) != 8:
        return False
    try:
        return bool(_hasher.verify(code_hash, cleaned))
    except (VerifyMismatchError, ValueError, TypeError):
        return False


def create_access_token(user_id: int, role: str, settings: Settings) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ACCESS_TTL_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def create_refresh_token(
    user_id: int,
    settings: Settings,
    family_id: str | None = None,
) -> tuple[str, str, str]:
    now = datetime.now(UTC)
    jti = uuid4().hex
    fam = family_id or uuid4().hex
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "jti": jti,
        "fam": fam,
        "type": "refresh",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=REFRESH_TTL_DAYS)).timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_refresh_secret, algorithm="HS256")
    return token, jti, fam


def decode_access_token(token: str, settings: Settings) -> dict[str, Any] | None:
    try:
        data: dict[str, Any] = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
        if data.get("type") != "access":
            return None
        return data
    except jwt.PyJWTError:
        return None


def decode_refresh_token(token: str, settings: Settings) -> dict[str, Any] | None:
    try:
        data: dict[str, Any] = jwt.decode(
            token, settings.jwt_refresh_secret, algorithms=["HS256"]
        )
        if data.get("type") != "refresh":
            return None
        return data
    except jwt.PyJWTError:
        return None
