"""Real-MySQL tests for Step 30 Admin Content Management (CMS, RBAC, versioning, audit)."""

from __future__ import annotations

from uuid import uuid4

import pyotp
from app.core.database import get_session_factory
from app.core.security import hash_password
from app.main import app
from app.models.user import User
from app.routers.admin import CSRF_COOKIE_NAME
from fastapi.testclient import TestClient
from sqlalchemy import text


def _make_admin_client(role: str) -> tuple[TestClient, int, str]:
    sf = get_session_factory()
    email = f"cms-{role}-{uuid4().hex[:8]}@example.test"
    password = "StrongTestPassword!123"
    secret = pyotp.random_base32()
    with sf() as db:
        u = User(
            email=email,
            password_hash=hash_password(password),
            full_name=f"CMS {role}",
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
    totp = pyotp.TOTP(secret).now()
    res = client.post(
        "/api/v1/admin/auth/login",
        json={"email": email, "password": password, "totp_code": totp},
    )
    assert res.status_code == 200, res.text
    csrf = client.cookies.get(CSRF_COOKIE_NAME) or ""
    client.headers.update({"X-CSRF-Token": csrf})
    return client, uid, email


def _cleanup_user(uid: int) -> None:
    sf = get_session_factory()
    with sf() as db:
        db.execute(text("DELETE FROM audit_log WHERE actor_user_id = :id"), {"id": uid})
        db.execute(text("DELETE FROM admin_sessions WHERE user_id = :id"), {"id": uid})
        db.execute(text("DELETE FROM users WHERE id = :id"), {"id": uid})
        db.commit()


def test_public_cms_endpoints_return_seeded_content() -> None:
    client = TestClient(app)
    bundle = client.get("/api/v1/content/bundle")
    assert bundle.status_code == 200
    data = bundle.json()
    assert len(data["menus"]["header_main"]) == 5
    assert len(data["trust_stats"]) >= 3
    assert len(data["home_faqs"]) >= 4
    assert data["feature_flags"]["cod_enabled"] is False
    assert data["feature_flags"]["bulk_discount_enabled"] is False

    faqs = client.get("/api/v1/content/faqs")
    assert faqs.status_code == 200 and len(faqs.json()) >= 12

    guides = client.get("/api/v1/content/guides")
    assert guides.status_code == 200 and len(guides.json()) >= 3

    home = client.get("/api/v1/content/homepage")
    assert home.status_code == 200 and len(home.json()) >= 11

    about = client.get("/api/v1/content/pages/about")
    assert about.status_code == 200 and about.json()["slug"] == "about"


def test_cms_rbac_content_vs_support_and_orders_isolation() -> None:
    c_client, c_uid, _ = _make_admin_client("content")
    s_client, s_uid, _ = _make_admin_client("support")
    created_faq_id = 0
    try:
        # Content CAN create, soft-delete, and restore a FAQ
        add = c_client.post(
            "/api/v1/admin/cms/faqs",
            json={
                "group_name": "Delivery",
                "question": "Step 30 test question?",
                "answer": "Step 30 test answer.",
                "show_on_home": False,
                "sort_order": 99,
            },
        )
        assert add.status_code == 201, add.text
        created_faq_id = add.json()["id"]

        assert c_client.delete(f"/api/v1/admin/cms/faqs/{created_faq_id}").status_code == 200
        assert (
            c_client.post(f"/api/v1/admin/cms/faqs/{created_faq_id}/restore").status_code == 200
        )

        # Content CANNOT read orders
        assert c_client.get("/api/v1/admin/orders").status_code == 403

        # Support CAN read CMS but CANNOT write CMS or settings
        assert s_client.get("/api/v1/admin/cms/faqs").status_code == 200
        assert (
            s_client.post(
                "/api/v1/admin/cms/faqs",
                json={"group_name": "Test", "question": "Blocked?", "answer": "No"},
            ).status_code
            == 403
        )
        assert (
            s_client.put("/api/v1/admin/settings", json={"settings": {"gstin": "X"}}).status_code
            == 403
        )

        # Verify audit log recorded content writes
        sf = get_session_factory()
        with sf() as db:
            cnt = db.execute(
                text(
                    "SELECT COUNT(*) FROM audit_log "
                    "WHERE actor_user_id = :id AND entity_type = 'cms_faq'"
                ),
                {"id": c_uid},
            ).scalar_one()
            assert int(cnt) >= 3
    finally:
        if created_faq_id:
            with get_session_factory()() as db:
                db.execute(text("DELETE FROM cms_faqs WHERE id = :id"), {"id": created_faq_id})
                db.commit()
        _cleanup_user(c_uid)
        _cleanup_user(s_uid)


def test_cms_page_versioning_and_restore() -> None:
    client, uid, _ = _make_admin_client("owner")
    sf = get_session_factory()
    orig_title = ""
    page_id = 0
    try:
        pages = client.get("/api/v1/admin/cms/pages").json()
        about = next(p for p in pages if p["slug"] == "about")
        page_id = about["id"]
        orig_title = about["title"]

        upd = client.patch(
            f"/api/v1/admin/cms/pages/{page_id}",
            json={
                "title": "Temporary About Title V2",
                "eyebrow": about["eyebrow"],
                "body_text": about["body_text"],
                "seo_title": about["seo_title"],
                "seo_description": about["seo_description"],
                "status": "published",
            },
        )
        assert upd.status_code == 200
        assert upd.json()["title"] == "Temporary About Title V2"

        versions = client.get(f"/api/v1/admin/cms/pages/{page_id}/versions").json()
        assert len(versions) >= 2
        v1 = next(v for v in versions if v["version_number"] == 1)

        restored = client.post(
            f"/api/v1/admin/cms/pages/{page_id}/versions/{v1['id']}/restore"
        )
        assert restored.status_code == 200
        assert restored.json()["title"] == orig_title
    finally:
        if page_id:
            with sf() as db:
                db.execute(
                    text(
                        "DELETE FROM cms_page_versions "
                        "WHERE page_id = :pid AND version_number > 1"
                    ),
                    {"pid": page_id},
                )
                db.commit()
        _cleanup_user(uid)
