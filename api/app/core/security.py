"""Admin authentication & authorization core: Argon2id, JWT, TOTP 2FA."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import jwt
import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import Settings

ACCESS_COOKIE_NAME = "bi_admin_access"
REFRESH_COOKIE_NAME = "bi_admin_refresh"
ACCESS_TTL_MINUTES = 15
REFRESH_TTL_DAYS = 7
MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 15

_hasher = PasswordHasher()


def hash_password(plain_password: str) -> str:
    return _hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bool(_hasher.verify(password_hash, plain_password))
    except (VerifyMismatchError, ValueError, TypeError):
        return False


def generate_totp_secret() -> str:
    return pyotp.random_base32()


def build_totp_uri(secret: str, email: str, issuer: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=issuer)


def verify_totp_code(secret: str, code: str) -> bool:
    cleaned = code.strip().replace(" ", "")
    if not cleaned or not cleaned.isdigit() or len(cleaned) != 6:
        return False
    return bool(pyotp.TOTP(secret).verify(cleaned, valid_window=1))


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


def create_refresh_token(user_id: int, settings: Settings) -> tuple[str, str]:
    now = datetime.now(UTC)
    jti = uuid4().hex
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "jti": jti,
        "type": "refresh",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=REFRESH_TTL_DAYS)).timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_refresh_secret, algorithm="HS256")
    return token, jti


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
