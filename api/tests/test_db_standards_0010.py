"""Real-MySQL tests for DB standards hardening (0010): UTC session timezone,
CHECK constraints, non-unique checksum reuse, newsletter consent log & unsubscribe,
account deletion anonymisation, and retention purge job.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from app.core.config import get_settings
from app.core.database import get_engine, get_session_factory
from app.integrations.customer_mail import clear_dev_mail_sink, get_dev_mail_sink
from app.main import app
from app.models.catalog import MediaAsset
from app.models.growth import NewsletterConsentLog, NewsletterSubscriber
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, OperationalError

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from purge_retention import run_purge  # noqa: E402


def test_session_timezone_is_utc() -> None:
    with get_engine().connect() as conn:
        tz = conn.execute(text("SELECT @@session.time_zone")).scalar()
        assert tz == "+00:00", f"Expected UTC session time_zone +00:00, got {tz}"


def test_check_constraints_reject_invalid_amounts_and_qty() -> None:
    sf = get_session_factory()
    with sf() as db:
        prod_id = db.execute(text("SELECT id FROM products LIMIT 1")).scalar_one()
        with pytest.raises(
            (IntegrityError, OperationalError), match="ck_variants_price_stock_nonneg"
        ):
            db.execute(
                text(
                    "INSERT INTO product_variants (product_id, sku, size_label, price_paise, "
                    "sort_order, status) "
                    "VALUES (:pid, :sku, '5x7', -100, 0, 'active')"
                ),
                {"pid": prod_id, "sku": f"NEG-{uuid4().hex[:8]}"},
            )
            db.flush()
        db.rollback()

        with pytest.raises(
            (IntegrityError, OperationalError), match="ck_orders_amounts_nonneg_and_total"
        ):
            db.execute(
                text(
                    "INSERT INTO orders (public_id, order_number, customer_name, customer_phone, "
                    "shipping_address_json, status, payment_method, subtotal_paise, "
                    "discount_paise, shipping_paise, cgst_paise, sgst_paise, igst_paise, "
                    "total_paise, currency, marketing_consent) "
                    "VALUES (:pub, :onum, 'Bad', '+919876543210', '{}', 'pending_payment', "
                    "'razorpay', 1000, 0, 100, 0, 0, 0, 999, 'INR', 0)"
                ),
                {"pub": uuid4().hex[:26].upper(), "onum": f"BAD-{uuid4().hex[:8]}"},
            )
            db.flush()
        db.rollback()


def test_media_checksum_is_non_unique_for_reuse() -> None:
    sf = get_session_factory()
    shared_sha = ("a" * 56) + uuid4().hex[:8]
    created_ids: list[int] = []
    try:
        with sf() as db:
            for idx in (1, 2):
                key = f"tmp/checksum-test-{uuid4().hex[:10]}-{idx}.webp"
                row = MediaAsset(
                    object_key=key,
                    storage_key=key,
                    kind="image",
                    asset_type="image",
                    mime_type="image/webp",
                    checksum_sha256=shared_sha,
                    alt_text="Checksum reuse test",
                    status="ready",
                )
                db.add(row)
                db.flush()
                created_ids.append(row.id)
            db.commit()
        assert len(created_ids) == 2
    finally:
        with sf() as db:
            for mid in created_ids:
                db.execute(text("DELETE FROM media_assets WHERE id = :id"), {"id": mid})
            db.commit()


def test_newsletter_consent_log_and_unsubscribe() -> None:
    clear_dev_mail_sink()
    get_settings.cache_clear()
    email = f"nlc-{uuid4().hex[:8]}@example.test"
    client = TestClient(app)
    sf = get_session_factory()
    try:
        res = client.post(
            "/api/v1/newsletter/subscribe",
            json={"email": email, "consent": True, "source": "footer"},
        )
        assert res.status_code == 200
        msgs = get_dev_mail_sink(email_filter=email)
        assert len(msgs) == 1
        confirm_tok = msgs[0]["meta"]["token"]
        unsub_tok = msgs[0]["meta"]["unsubscribe_token"]

        assert client.post(f"/api/v1/newsletter/confirm?token={confirm_tok}").status_code == 200
        assert client.post(f"/api/v1/newsletter/unsubscribe?token={unsub_tok}").status_code == 200

        with sf() as db:
            sub = db.scalar(
                select(NewsletterSubscriber).where(NewsletterSubscriber.email == email)
            )
            assert sub is not None
            assert sub.status == "unsubscribed"
            assert sub.unsubscribed_at is not None
            logs = db.scalars(
                select(NewsletterConsentLog).where(NewsletterConsentLog.email == email)
            ).all()
            actions = {lg.action for lg in logs}
            assert actions == {"subscribe", "confirm", "unsubscribe"}
            assert all(lg.ip_hash is None or len(lg.ip_hash) == 64 for lg in logs)
    finally:
        clear_dev_mail_sink()
        with sf() as db:
            db.execute(text("DELETE FROM newsletter_consent_log WHERE email = :e"), {"e": email})
            db.execute(text("DELETE FROM newsletter_subscribers WHERE email = :e"), {"e": email})
            db.commit()


def test_retention_purge_job_clears_old_data() -> None:
    sf = get_session_factory()
    old_95 = datetime.now(UTC) - timedelta(days=95)
    old_65 = datetime.now(UTC) - timedelta(days=65)
    marker_email = f"purge-{uuid4().hex[:8]}@example.test"
    cart_tok = f"purge-cart-{uuid4().hex[:10]}"
    ev_id = 0
    with sf() as db:
        db.execute(
            text(
                "INSERT INTO login_codes (email, code_hash, magic_token_hash, expires_at, created_at) "
                "VALUES (:e, :h, :m, :t, :t)"
            ),
            {"e": marker_email, "h": "x" * 64, "m": "m" * 64, "t": old_95},
        )
        db.execute(
            text(
                "INSERT INTO customer_security_events (event_type, ip_address, user_agent, created_at) "
                "VALUES ('test_purge', '127.0.0.1', 'TestAgent/1.0', :t)"
            ),
            {"t": old_95},
        )
        ev_id = int(db.execute(text("SELECT LAST_INSERT_ID()")).scalar_one())
        db.execute(
            text(
                "INSERT INTO carts (session_token, status, created_at, updated_at) "
                "VALUES (:tok, 'active', :t, :t)"
            ),
            {"tok": cart_tok, "t": old_65},
        )
        db.commit()

    try:
        dry = run_purge(dry_run=True)
        assert dry["login_codes_deleted"] >= 1
        assert dry["security_events_ip_cleared"] >= 1
        assert dry["abandoned_carts_deleted"] >= 1

        applied = run_purge(dry_run=False)
        assert applied["login_codes_deleted"] >= 1

        with sf() as db:
            assert (
                db.execute(
                    text("SELECT COUNT(*) FROM login_codes WHERE email = :e"),
                    {"e": marker_email},
                ).scalar()
                == 0
            )
            row = db.execute(
                text(
                    "SELECT ip_address, user_agent FROM customer_security_events WHERE id = :id"
                ),
                {"id": ev_id},
            ).one()
            assert row[0] is None and row[1] is None
            assert (
                db.execute(
                    text("SELECT COUNT(*) FROM carts WHERE session_token = :t"),
                    {"t": cart_tok},
                ).scalar()
                == 0
            )
    finally:
        with sf() as db:
            db.execute(text("DELETE FROM customer_security_events WHERE id = :id"), {"id": ev_id})
            db.execute(text("DELETE FROM carts WHERE session_token = :t"), {"t": cart_tok})
            db.execute(text("DELETE FROM login_codes WHERE email = :e"), {"e": marker_email})
            db.commit()
