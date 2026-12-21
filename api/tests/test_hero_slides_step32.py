"""Real-MySQL tests for Step 32 Hero Slider v2 (PROMPT.md 1.28, 1.31)."""

from __future__ import annotations

from uuid import uuid4

import pyotp
from app.core.database import get_session_factory
from app.core.security import hash_password
from app.main import app
from app.models.catalog import Product
from app.models.user import User
from app.routers.admin import CSRF_COOKIE_NAME
from fastapi.testclient import TestClient
from sqlalchemy import select, text


def _make_content_admin() -> tuple[TestClient, int]:
    sf = get_session_factory()
    email = f"hero-v2-{uuid4().hex[:8]}@example.test"
    password = "StrongTestPassword!123"
    secret = pyotp.random_base32()
    with sf() as db:
        u = User(
            email=email,
            password_hash=hash_password(password),
            full_name="Hero V2 Admin",
            role="content",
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


def test_public_hero_slides_v2_fallback_keeps_original_hero_copy() -> None:
    client = TestClient(app)
    res = client.get("/api/v1/hero-slides")
    assert res.status_code == 200
    body = res.json()
    assert len(body["slides"]) >= 2
    s0 = body["slides"][0]
    assert s0["eyebrow"] == "Photography backdrops, printed to order"
    assert s0["headline"] == "Where every first photo begins."
    assert s0["accent_word"] == "begins."
    assert s0["primary_link"] == "/shop"
    assert s0["secondary_link"] == "/custom"
    # v1 fields stay intact
    assert s0["price_paise"] > 0
    assert "wa.me" in s0["whatsapp_url"]
    assert s0["media"]["object_key"]


def test_hero_slides_v2_validation_and_duplicate() -> None:
    client, uid = _make_content_admin()
    slide_ids: list[int] = []
    sf = get_session_factory()
    try:
        with sf() as db:
            prod = db.scalar(
                select(Product)
                .where(
                    Product.status == "published",
                    Product.deleted_at.is_(None),
                    Product.primary_media_id.is_not(None),
                )
                .order_by(Product.id.asc())
            )
            assert prod is not None
            pid = prod.id

        # Reject accent word missing from headline
        bad_accent = client.post(
            "/api/v1/admin/hero-slides",
            json={
                "product_id": pid,
                "headline": "Soft tones for baby shoots",
                "accent_word": "missingword",
                "status": "draft",
            },
        )
        assert bad_accent.status_code == 422

        # Reject unsafe primary_link
        bad_link = client.post(
            "/api/v1/admin/hero-slides",
            json={
                "product_id": pid,
                "headline": "Safe tones",
                "primary_link": "javascript:alert(1)",
                "status": "draft",
            },
        )
        assert bad_link.status_code == 422

        # Create valid v2 slide
        created = client.post(
            "/api/v1/admin/hero-slides",
            json={
                "product_id": pid,
                "eyebrow": "Studio edit",
                "headline": "Crafted for calm frames.",
                "accent_word": "calm",
                "description": "Printed in Surat on washable matte fabric.",
                "primary_label": "Explore collection",
                "primary_link": "/shop",
                "secondary_label": "Plan size",
                "secondary_link": "/planner",
                "show_quick_add": True,
                "show_whatsapp": True,
                "image_caption": "Studio edit caption",
                "occasion_label": "Calm Edit",
                "status": "published",
                "is_visible": True,
            },
        )
        assert created.status_code == 201, created.text
        sid = created.json()["id"]
        slide_ids.append(sid)

        # Duplicate slide creates draft copy
        dup = client.post(f"/api/v1/admin/hero-slides/{sid}/duplicate")
        assert dup.status_code == 201, dup.text
        dup_data = dup.json()
        slide_ids.append(dup_data["id"])
        assert dup_data["status"] == "draft"
        assert dup_data["headline"] == "Crafted for calm frames."
        assert dup_data["accent_word"] == "calm"

        # Public returns v2 fields cleanly while preserving v1 fields
        pub = client.get("/api/v1/hero-slides").json()
        assert pub["source"] == "admin"
        s0 = pub["slides"][0]
        assert s0["eyebrow"] == "Studio edit"
        assert s0["headline"] == "Crafted for calm frames."
        assert s0["accent_word"] == "calm"
        assert s0["primary_label"] == "Explore collection"
        assert s0["secondary_link"] == "/planner"
        assert s0["image_caption"] == "Studio edit caption"
        assert s0["title"]
    finally:
        with sf() as db:
            for s in slide_ids:
                db.execute(text("DELETE FROM hero_slides WHERE id = :id"), {"id": s})
            db.execute(text("DELETE FROM audit_log WHERE actor_user_id = :id"), {"id": uid})
            db.execute(text("DELETE FROM admin_sessions WHERE user_id = :id"), {"id": uid})
            db.execute(text("DELETE FROM users WHERE id = :id"), {"id": uid})
            db.commit()
