from unittest.mock import patch

import pytest
from app.core.cookies import CART_COOKIE_NAME
from app.core.logging import scrub_pii
from app.core.rate_limit import get_rate_limiter
from app.integrations.clamav import MalwareDetectedError, scan_bytes_with_clamav
from app.main import create_app
from fastapi.testclient import TestClient


def test_security_headers_and_no_store_on_cart() -> None:
    app = create_app()
    client = TestClient(app)

    res = client.get("/api/v1/health")
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert res.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert "camera=()" in res.headers.get("permissions-policy", "")

    cart = client.get("/api/v1/cart")
    assert cart.headers.get("cache-control") == "no-store"


def test_csrf_blocks_disallowed_origin_with_cookie() -> None:
    app = create_app()
    client = TestClient(app)
    client.cookies.set(CART_COOKIE_NAME, "signed.cookie")

    res = client.post(
        "/api/v1/cart/items",
        json={"variant_id": 1, "quantity": 1},
        headers={"Origin": "https://evil.attacker.example"},
    )
    assert res.status_code == 403
    assert "CSRF" in res.json()["detail"]


def test_webhook_exempt_from_csrf_origin_check() -> None:
    app = create_app()
    client = TestClient(app)
    client.cookies.set(CART_COOKIE_NAME, "signed.cookie")

    # Fails on signature (400), NOT CSRF (403).
    res = client.post(
        "/api/v1/webhooks/razorpay",
        content=b"{}",
        headers={
            "Content-Type": "application/json",
            "Origin": "https://razorpay.example",
            "X-Razorpay-Signature": "invalid",
        },
    )
    assert res.status_code == 400


def test_login_rate_limiting_middleware() -> None:
    get_rate_limiter().reset()
    app = create_app()
    client = TestClient(app)

    for _ in range(10):
        res = client.post(
            "/api/v1/admin/auth/login",
            json={"email": "nobody@example.com", "password": "x", "totp_code": "123456"},
        )
        assert res.status_code in {401, 429}

    blocked = client.post(
        "/api/v1/admin/auth/login",
        json={"email": "nobody@example.com", "password": "x", "totp_code": "123456"},
    )
    assert blocked.status_code == 429
    assert "retry-after" in blocked.headers


def test_scrub_pii_masks_sensitive_fields() -> None:
    cleaned = scrub_pii(
        {
            "order_number": "BI-123",
            "customer_phone": "+919876543210",
            "nested": {"password": "secret", "totp_code": "123456", "ok": True},
        }
    )
    assert cleaned["order_number"] == "BI-123"
    assert cleaned["customer_phone"] == "[REDACTED]"
    assert cleaned["nested"]["password"] == "[REDACTED]"
    assert cleaned["nested"]["totp_code"] == "[REDACTED]"
    assert cleaned["nested"]["ok"] is True


def test_clamav_hook_disabled_and_enabled_missing_binary() -> None:
    assert scan_bytes_with_clamav(b"hello", "a.jpg") == "skipped_disabled"

    with (
        patch.dict("os.environ", {"CLAMAV_SCAN": "true"}),
        patch("app.integrations.clamav.shutil.which", return_value=None),
        pytest.raises(MalwareDetectedError),
    ):
        scan_bytes_with_clamav(b"hello", "a.jpg")
