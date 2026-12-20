import hashlib
import hmac
import secrets

CART_COOKIE_NAME = "bi_cart"


def sign_cart_token(token: str, secret: str) -> str:
    sig = hmac.new(secret.encode("utf-8"), token.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{token}.{sig}"


def verify_cart_cookie(cookie_value: str | None, secret: str) -> str | None:
    if not cookie_value or "." not in cookie_value:
        return None
    token, provided_sig = cookie_value.rsplit(".", 1)
    if not token or not provided_sig:
        return None
    expected_sig = hmac.new(
        secret.encode("utf-8"), token.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected_sig, provided_sig):
        return None
    return token


def generate_cart_token() -> str:
    return secrets.token_urlsafe(24)
