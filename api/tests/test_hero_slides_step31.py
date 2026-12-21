"""Real-MySQL tests for Step 31 Hero Slider (PROMPT.md 1.28, 1.30)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pyotp
from app.core.database import get_session_factory
from app.core.security import hash_password
from app.main import app
from app.models.catalog import Product, ProductVariant
from app.models.cms import HeroSlide
from app.models.user import User
from app.routers.admin import CSRF_COOKIE_NAME
from fastapi.testclient import TestClient
from sqlalchemy import select, text


def _make_admin_client(role: str) -> tuple[TestClient, int]:
    sf = get_session_factory()
    email = f"hero-{role}-{uuid4().hex[:8]}@example.test"
    password = "StrongTestPassword!123"
    secret = pyotp.random_base32()
    with sf() as db:
        u = User(
            email=email,
            password_hash=hash_password(password),
            full_name=f"Hero {role}",
            role=role,
            status="active",
            totp_enabled=True,
            totp_secret=secret,
        )
        db.add(u)
        db.commit()
        db.refresh(u)
        uid = u.id

    client = TestClient(app)
    res = client.post(
        "/api/v1/admin/auth/login",
        json={"email": email, "password": password, "totp_code": pyotp.TOTP(secret).now()},
    )
    assert res.status_code == 200, res.text
    csrf = client.cookies.get(CSRF_COOKIE_NAME) or ""
    client.headers.update({"X-CSRF-Token": csrf})
    return client, uid


def _cleanup_user_and_slides(uid: int, slide_ids: list[int], product_ids: list[int]) -> None:
    sf = get_session_factory()
    with sf() as db:
        for sid in slide_ids:
            db.execute(text("DELETE FROM hero_slides WHERE id = :id"), {"id": sid})
        for pid in product_ids:
            db.execute(text("DELETE FROM product_variants WHERE product_id = :id"), {"id": pid})
            db.execute(text("DELETE FROM products WHERE id = :id"), {"id": pid})
        db.execute(text("DELETE FROM audit_log WHERE actor_user_id = :id"), {"id": uid})
        db.execute(text("DELETE FROM admin_sessions WHERE user_id = :id"), {"id": uid})
        db.execute(text("DELETE FROM users WHERE id = :id"), {"id": uid})
        db.commit()


def test_public_hero_slides_default_fallback() -> None:
    client = TestClient(app)
    res = client.get("/api/v1/hero-slides")
    assert res.status_code == 200
    body = res.json()
    assert body["enabled"] is True
    assert body["auto_advance"] is False
    assert 1 <= len(body["slides"]) <= 6
    first = body["slides"][0]
    assert first["price_paise"] > 0
    assert first["canonical_url"].endswith(f"/product/{first['product_slug']}")
    assert "wa.me" in first["whatsapp_url"]
    assert first["media"]["object_key"]


def test_admin_hero_slides_crud_rbac_reorder_soft_delete_and_skip_invalid() -> None:
    c_client, c_uid = _make_admin_client("content")
    s_client, s_uid = _make_admin_client("support")
    slide_ids: list[int] = []
    temp_product_ids: list[int] = []

    try:
        # Support cannot edit hero slides or settings
        assert (
            s_client.patch(
                "/api/v1/admin/hero-slides/settings",
                json={"enabled": True, "auto_advance": False, "interval_ms": 6000},
            ).status_code
            == 403
        )

        # Grab a real published product with photo
        sf = get_session_factory()
        with sf() as db:
            valid_product = db.scalar(
                select(Product)
                .where(
                    Product.status == "published",
                    Product.deleted_at.is_(None),
                    Product.primary_media_id.is_not(None),
                )
                .order_by(Product.id.asc())
            )
            assert valid_product is not None
            valid_pid = valid_product.id

            # Create an archived product & an out-of-stock product & a photo-less product
            suffix = uuid4().hex[:6]
            archived = Product(
                slug=f"test-archived-{suffix}",
                name="Archived Backdrop",
                occasion="birthday",
                short_description="Test archived",
                starting_price_paise=129900,
                status="archived",
            )
            oos = Product(
                slug=f"test-oos-{suffix}",
                name="Out of Stock Backdrop",
                occasion="birthday",
                short_description="Test OOS",
                starting_price_paise=129900,
                status="published",
                primary_media_id=valid_product.primary_media_id,
            )
            nophoto = Product(
                slug=f"test-nophoto-{suffix}",
                name="No Photo Backdrop",
                occasion="birthday",
                short_description="Test no photo",
                starting_price_paise=129900,
                status="published",
                primary_media_id=None,
            )
            db.add_all([archived, oos, nophoto])
            db.flush()
            db.add(
                ProductVariant(
                    product_id=oos.id,
                    sku=f"SKU-OOS-{suffix}",
                    size_label="5 x 7 ft",
                    price_paise=129900,
                    stock_qty=0,
                    status="active",
                )
            )
            db.add(
                ProductVariant(
                    product_id=nophoto.id,
                    sku=f"SKU-NP-{suffix}",
                    size_label="5 x 7 ft",
                    price_paise=129900,
                    stock_qty=5,
                    status="active",
                )
            )
            db.commit()
            temp_product_ids.extend([archived.id, oos.id, nophoto.id])

        # Create valid slide + invalid slides (archived, OOS, no photo, future-scheduled)
        r_valid = c_client.post(
            "/api/v1/admin/hero-slides",
            json={
                "product_id": valid_pid,
                "occasion_label": "Featured Test",
                "title": "Test Valid Hero Slide",
                "cta_set": "full",
                "is_visible": True,
                "status": "published",
            },
        )
        assert r_valid.status_code == 201, r_valid.text
        valid_sid = r_valid.json()["id"]
        slide_ids.append(valid_sid)

        for bad_pid, label in [
            (temp_product_ids[0], "Archived"),
            (temp_product_ids[1], "OOS"),
            (temp_product_ids[2], "NoPhoto"),
        ]:
            rr = c_client.post(
                "/api/v1/admin/hero-slides",
                json={
                    "product_id": bad_pid,
                    "occasion_label": label,
                    "is_visible": True,
                    "status": "published",
                },
            )
            assert rr.status_code == 201, rr.text
            slide_ids.append(rr.json()["id"])

        future_start = (datetime.now(UTC) + timedelta(days=2)).isoformat()
        r_future = c_client.post(
            "/api/v1/admin/hero-slides",
            json={
                "product_id": valid_pid,
                "occasion_label": "Future",
                "starts_at": future_start,
                "is_visible": True,
                "status": "published",
            },
        )
        assert r_future.status_code == 201, r_future.text
        slide_ids.append(r_future.json()["id"])

        # Public endpoint MUST return only the 1 valid slide and skip all 4 invalid slides
        pub = c_client.get("/api/v1/hero-slides")
        assert pub.status_code == 200
        pub_data = pub.json()
        assert pub_data["source"] == "admin"
        assert len(pub_data["slides"]) == 1
        assert pub_data["slides"][0]["occasion_label"] == "Featured Test"

        # Reorder works
        r_re = c_client.post(
            "/api/v1/admin/hero-slides/reorder",
            json={"ids": list(reversed(slide_ids))},
        )
        assert r_re.status_code == 200

        # Toggle auto_advance & enabled settings and restore defaults
        s_upd = c_client.patch(
            "/api/v1/admin/hero-slides/settings",
            json={"enabled": False, "auto_advance": True, "interval_ms": 7000},
        )
        assert s_upd.status_code == 200
        assert c_client.get("/api/v1/hero-slides").json()["enabled"] is False
        c_client.patch(
            "/api/v1/admin/hero-slides/settings",
            json={"enabled": True, "auto_advance": False, "interval_ms": 6000},
        )

        # Soft delete & restore
        assert c_client.delete(f"/api/v1/admin/hero-slides/{valid_sid}").status_code == 200
        with sf() as db:
            deleted_row = db.scalar(select(HeroSlide).where(HeroSlide.id == valid_sid))
            assert deleted_row is not None and deleted_row.deleted_at is not None
        assert (
            c_client.post(f"/api/v1/admin/hero-slides/{valid_sid}/restore").status_code == 200
        )

        # Audit entries recorded for writes
        with sf() as db:
            cnt = db.execute(
                text(
                    "SELECT COUNT(*) FROM audit_log "
                    "WHERE actor_user_id = :uid AND action LIKE 'hero_slide%'"
                ),
                {"uid": c_uid},
            ).scalar_one()
            assert cnt >= 6
    finally:
        _cleanup_user_and_slides(c_uid, slide_ids, temp_product_ids)
        _cleanup_user_and_slides(s_uid, [], [])
