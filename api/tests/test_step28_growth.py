"""Tests for Step 28: site settings defaults, verified reviews, and newsletter."""

from __future__ import annotations

from uuid import uuid4

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.integrations.customer_mail import clear_dev_mail_sink, get_dev_mail_sink
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy import text


def test_site_settings_cod_and_bulk_off_by_default() -> None:
    client = TestClient(app)
    res = client.get("/api/v1/site-settings")
    assert res.status_code == 200
    data = res.json()
    assert data.get("cod_enabled") == "false"
    assert data.get("bulk_discount_enabled") == "false"
    assert "cod_max_order_paise" in data
    assert "promo_bar_items_json" in data
    assert "first_order_offer_text" in data
    assert data.get("policy_shipping_title") == "Shipping and returns"
    assert data.get("policy_privacy_title") == "Privacy"
    assert data.get("policy_terms_title") == "Terms of sale"
    assert len(data.get("policy_shipping_body", "")) > 20
    assert len(data.get("policy_privacy_body", "")) > 20
    assert len(data.get("policy_terms_body", "")) > 20


def test_verified_reviews_endpoint_excludes_unverified() -> None:
    session_factory = get_session_factory()
    client = TestClient(app)
    marker = f"unverified-{uuid4().hex[:8]}"
    with session_factory() as db:
        prod_id = db.execute(text("SELECT id FROM products LIMIT 1")).scalar_one()
        cust_id = db.execute(text("SELECT id FROM customers LIMIT 1")).scalar_one_or_none()
        ord_id = db.execute(text("SELECT id FROM orders LIMIT 1")).scalar_one_or_none()
        if cust_id is None or ord_id is None:
            res = client.get("/api/v1/reviews?limit=100")
            assert res.status_code == 200
            assert isinstance(res.json()["items"], list)
            return
        db.execute(
            text(
                "INSERT INTO reviews (product_id, customer_id, order_id, reviewer_name, "
                "rating, body, is_verified_purchase, status) "
                "VALUES (:pid, :cid, :oid, :name, 5, 'Unverified body', 0, 'approved')"
            ),
            {"pid": prod_id, "cid": cust_id, "oid": ord_id, "name": marker},
        )
        db.commit()
    try:
        res = client.get("/api/v1/reviews?limit=100")
        assert res.status_code == 200
        body = res.json()
        assert isinstance(body["items"], list)
        assert all(item["reviewer_name"] != marker for item in body["items"])
    finally:
        with session_factory() as db:
            db.execute(text("DELETE FROM reviews WHERE reviewer_name = :n"), {"n": marker})
            db.commit()


def test_newsletter_double_opt_in_flow() -> None:
    clear_dev_mail_sink()
    email = f"nl-{uuid4().hex[:8]}@example.test"
    client = TestClient(app)

    try:
        # Must reject missing consent
        bad = client.post(
            "/api/v1/newsletter/subscribe",
            json={"email": email, "consent": False},
        )
        assert bad.status_code == 422

        # Subscribe with consent
        ok = client.post(
            "/api/v1/newsletter/subscribe",
            json={"email": email, "consent": True},
        )
        assert ok.status_code == 200
        assert "confirmation" in ok.json()["message"].lower()

        # Verify token written to dev mail sink
        msgs = get_dev_mail_sink(email_filter=email)
        assert len(msgs) == 1
        token = msgs[0]["meta"]["token"]
        assert token

        # Confirm subscription
        conf = client.post(f"/api/v1/newsletter/confirm?token={token}")
        assert conf.status_code == 200
        assert conf.json()["status"] == "confirmed"

        # Invalid token -> 404
        inv = client.post("/api/v1/newsletter/confirm?token=nonexistent-token-value-12345")
        assert inv.status_code == 404
    finally:
        get_settings.cache_clear()
        clear_dev_mail_sink()
        session_factory = get_session_factory()
        with session_factory() as db:
            db.execute(text("DELETE FROM newsletter_subscribers WHERE email = :e"), {"e": email})
            db.commit()
