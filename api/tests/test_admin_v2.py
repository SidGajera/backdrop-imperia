"""Step 8 Admin v2 comprehensive tests on real MySQL 8.4."""

from __future__ import annotations

import io
from collections.abc import Generator
from typing import Any

import pyotp
import pytest
from app.core.database import get_session_factory
from app.core.security import (
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    REFRESH_COOKIE_NAME,
    generate_totp_secret,
    hash_password,
)
from app.core.ulid import generate_ulid
from app.main import app
from app.models.catalog import MediaAsset, Product, StoredFile
from app.models.customer import Customer
from app.models.enquiry import Redirect
from app.models.order import Order
from app.models.user import AdminSession, AuditLog, User
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import delete, select


def _make_user(
    email: str, role: str, password: str = "StrongPass!2026"
) -> tuple[int, str]:
    secret = generate_totp_secret()
    with get_session_factory()() as db:
        u = User(
            email=email,
            full_name=f"Test {role}",
            password_hash=hash_password(password),
            role=role,
            status="active",
            totp_secret=secret,
            totp_enabled=True,
        )
        db.add(u)
        db.commit()
        db.refresh(u)
        return u.id, secret


def _login(
    client: TestClient, email: str, secret: str, password: str = "StrongPass!2026"
) -> dict[str, Any]:
    code = pyotp.TOTP(secret).now()
    r = client.post(
        "/api/v1/admin/auth/login",
        headers={"X-Forwarded-For": f"10.0.0.{abs(hash(email)) % 250 + 1}"},
        json={"email": email, "password": password, "totp_code": code},
    )
    assert r.status_code == 200, r.text
    csrf = r.cookies.get(CSRF_COOKIE_NAME) or r.json()["csrf_token"]
    assert csrf
    return {"csrf": csrf, "body": r.json()}


def _make_jpeg_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (320, 240), color=(140, 120, 100)).save(buf, format="JPEG", quality=85)
    return buf.getvalue()


@pytest.fixture
def cleanup_registry() -> Generator[dict[str, list[Any]], None, None]:
    reg: dict[str, list[Any]] = {
        "user_ids": [],
        "product_ids": [],
        "order_ids": [],
        "customer_ids": [],
        "redirect_paths": [],
    }
    yield reg
    with get_session_factory()() as db:
        if reg["redirect_paths"]:
            db.execute(delete(Redirect).where(Redirect.from_path.in_(reg["redirect_paths"])))
        if reg["order_ids"]:
            db.execute(delete(Order).where(Order.id.in_(reg["order_ids"])))
        if reg["customer_ids"]:
            db.execute(delete(Customer).where(Customer.id.in_(reg["customer_ids"])))
        if reg["product_ids"]:
            for mid in db.scalars(
                select(MediaAsset.id).where(MediaAsset.product_id.in_(reg["product_ids"]))
            ).all():
                db.execute(delete(MediaAsset).where(MediaAsset.id == mid))
            db.execute(delete(Product).where(Product.id.in_(reg["product_ids"])))
        if reg["user_ids"]:
            db.execute(delete(AuditLog).where(AuditLog.actor_user_id.in_(reg["user_ids"])))
            db.execute(delete(AdminSession).where(AdminSession.user_id.in_(reg["user_ids"])))
            db.execute(delete(User).where(User.id.in_(reg["user_ids"])))
        db.commit()


def test_auth_lockout_generic_errors_and_refresh_reuse_detection(
    cleanup_registry: dict[str, list[Any]],
) -> None:
    suffix = generate_ulid().lower()[-8:]
    email = f"zz-owner-{suffix}@example.test"
    uid, secret = _make_user(email, "owner")
    cleanup_registry["user_ids"].append(uid)

    client = TestClient(app)

    # Generic error on unknown email vs wrong password (no enumeration).
    r_unknown = client.post(
        "/api/v1/admin/auth/login",
        json={"email": f"nope-{suffix}@example.test", "password": "wrong", "totp_code": "000000"},
    )
    r_wrong = client.post(
        "/api/v1/admin/auth/login",
        json={"email": email, "password": "wrong", "totp_code": "000000"},
    )
    assert r_unknown.status_code == 401
    assert r_wrong.status_code == 401
    assert r_unknown.json()["detail"] == r_wrong.json()["detail"]

    # Trigger lockout after 5 failures.
    for _ in range(4):
        client.post(
            "/api/v1/admin/auth/login",
            json={"email": email, "password": "wrong", "totp_code": "000000"},
        )
    r_locked = client.post(
        "/api/v1/admin/auth/login",
        json={"email": email, "password": "StrongPass!2026", "totp_code": pyotp.TOTP(secret).now()},
    )
    assert r_locked.status_code == 423

    # Clear lock in DB for refresh rotation test.
    with get_session_factory()() as db:
        u = db.get(User, uid)
        assert u is not None
        u.failed_login_attempts = 0
        u.locked_until = None
        db.commit()

    # Valid login + refresh rotation + reuse detection!
    _login(client, email, secret)
    old_refresh = client.cookies.get(REFRESH_COOKIE_NAME)
    assert old_refresh

    r_ref1 = client.post("/api/v1/admin/auth/refresh")
    assert r_ref1.status_code == 200
    new_refresh = client.cookies.get(REFRESH_COOKIE_NAME)
    assert new_refresh and new_refresh != old_refresh

    # Replay the OLD rotated refresh token -> entire family must be revoked!
    replay_client = TestClient(app)
    replay_client.cookies.set(REFRESH_COOKIE_NAME, old_refresh)
    r_reuse = replay_client.post("/api/v1/admin/auth/refresh")
    assert r_reuse.status_code == 401
    assert "reuse" in r_reuse.json()["detail"].lower()

    # Subsequent attempt with NEW token in the same family must ALSO fail!
    r_after = client.post("/api/v1/admin/auth/refresh")
    assert r_after.status_code == 401

    with get_session_factory()() as db:
        reuse_log = db.scalar(
            select(AuditLog).where(
                AuditLog.actor_user_id == uid,
                AuditLog.action == "refresh_reuse_detected",
            )
        )
        assert reuse_log is not None


def test_2fa_setup_recovery_codes_and_csrf(
    cleanup_registry: dict[str, list[Any]],
) -> None:
    suffix = generate_ulid().lower()[-8:]
    email = f"zz-2fa-{suffix}@example.test"
    uid, secret = _make_user(email, "owner")
    cleanup_registry["user_ids"].append(uid)

    client = TestClient(app)
    auth = _login(client, email, secret)

    # Missing CSRF header on mutating endpoint must return 403.
    r_no_csrf = client.post("/api/v1/admin/auth/2fa/setup")
    assert r_no_csrf.status_code == 403

    headers = {CSRF_HEADER_NAME: auth["csrf"]}
    r_setup = client.post("/api/v1/admin/auth/2fa/setup", headers=headers)
    assert r_setup.status_code == 200
    new_secret = r_setup.json()["secret"]
    assert r_setup.json()["qr_data_url"].startswith("data:image/png;base64,")

    r_confirm = client.post(
        "/api/v1/admin/auth/2fa/confirm",
        headers=headers,
        json={"code": pyotp.TOTP(new_secret).now()},
    )
    assert r_confirm.status_code == 200
    codes = r_confirm.json()["recovery_codes"]
    assert len(codes) == 10

    # Login with first recovery code works ONCE.
    c2 = TestClient(app)
    r_rec_ok = c2.post(
        "/api/v1/admin/auth/login",
        json={"email": email, "password": "StrongPass!2026", "totp_code": codes[0]},
    )
    assert r_rec_ok.status_code == 200

    # Reusing the same recovery code fails!
    c3 = TestClient(app)
    r_rec_fail = c3.post(
        "/api/v1/admin/auth/login",
        json={"email": email, "password": "StrongPass!2026", "totp_code": codes[0]},
    )
    assert r_rec_fail.status_code == 401


def test_rbac_permission_matrix_and_customer_masking(
    cleanup_registry: dict[str, list[Any]],
) -> None:
    suffix = generate_ulid().lower()[-8:]
    with get_session_factory()() as db:
        cust = Customer(
            full_name="Mask Test Buyer",
            phone="9876543210",
            email=f"buyer-{suffix}@example.com",
            status="active",
        )
        db.add(cust)
        db.commit()
        db.refresh(cust)
        cleanup_registry["customer_ids"].append(cust.id)

    expectations = [
        ("owner", 200, 200, 200, 200, False),
        ("manager", 403, 200, 200, 200, True),
        ("support", 403, 403, 200, 403, True),
        ("content", 403, 403, 403, 200, True),
    ]
    for role, users_code, audit_code, orders_code, products_code, masked in expectations:
        email = f"zz-{role}-{suffix}@example.test"
        uid, secret = _make_user(email, role)
        cleanup_registry["user_ids"].append(uid)
        c = TestClient(app)
        _login(c, email, secret)

        assert c.get("/api/v1/admin/users").status_code == users_code, role
        assert c.get("/api/v1/admin/audit-log").status_code == audit_code, role
        assert c.get("/api/v1/admin/orders").status_code == orders_code, role
        assert c.get("/api/v1/admin/products").status_code == 200, role

        # Verify write permission for products (validation 422 counts as authorized, 403 does not).
        csrf = c.cookies.get(CSRF_COOKIE_NAME) or ""
        w_res = c.post(
            "/api/v1/admin/products/bulk-status",
            headers={CSRF_HEADER_NAME: csrf},
            json={"product_ids": [], "status": "draft"},
        )
        if products_code == 403:
            assert w_res.status_code == 403, role
        else:
            assert w_res.status_code != 403, role

        if role in {"owner", "manager", "support"}:
            cust_res = c.get("/api/v1/admin/customers")
            assert cust_res.status_code == 200
            match = [x for x in cust_res.json()["items"] if x["id"] == cust.id][0]
            if masked:
                assert match["phone"].startswith("*")
                assert "***" in match["email"]
            else:
                assert match["phone"] == "9876543210"


def test_product_slug_redirect_order_transitions_and_media_upload(
    cleanup_registry: dict[str, list[Any]],
) -> None:
    suffix = generate_ulid().lower()[-8:]
    email = f"zz-ops-{suffix}@example.test"
    uid, secret = _make_user(email, "owner")
    cleanup_registry["user_ids"].append(uid)

    client = TestClient(app)
    auth = _login(client, email, secret)
    headers = {CSRF_HEADER_NAME: auth["csrf"]}

    # 1. Create product + slug rename auto-redirect + audit log.
    old_slug = f"zz-adm-old-{suffix}"
    new_slug = f"zz-adm-new-{suffix}"
    r_create = client.post(
        "/api/v1/admin/products",
        headers=headers,
        json={
            "slug": old_slug,
            "name": "Admin Test Backdrop",
            "occasion": "Birthday",
            "style": "Pastel",
            "short_description": "Test product created in Step 8 test suite.",
            "starting_price_paise": 149900,
            "status": "draft",
        },
    )
    assert r_create.status_code == 201, r_create.text
    pid = r_create.json()["id"]
    cleanup_registry["product_ids"].append(pid)

    r_rename = client.patch(
        f"/api/v1/admin/products/{pid}",
        headers=headers,
        json={"slug": new_slug, "status": "published"},
    )
    assert r_rename.status_code == 200
    cleanup_registry["redirect_paths"].append(f"/product/{old_slug}")

    with get_session_factory()() as db:
        redir = db.scalar(select(Redirect).where(Redirect.from_path == f"/product/{old_slug}"))
        assert redir is not None and redir.to_path == f"/product/{new_slug}"
        audit = db.scalar(
            select(AuditLog).where(
                AuditLog.entity_type == "product",
                AuditLog.entity_id == str(pid),
                AuditLog.action == "update",
            )
        )
        assert audit is not None
        assert audit.before_json is not None and audit.before_json["slug"] == old_slug
        assert audit.after_json is not None and audit.after_json["slug"] == new_slug

    # 2. Order allowed vs disallowed transitions.
    with get_session_factory()() as db:
        ord_row = Order(
            order_number=f"BI-T-{suffix.upper()}",
            customer_name="Order Flow Test",
            customer_phone="9876543210",
            shipping_address_json={"line1": "1 Test St", "city": "Surat", "state": "Gujarat"},
            status="pending_payment",
            payment_method="razorpay",
            subtotal_paise=129900,
            total_paise=129900,
        )
        db.add(ord_row)
        db.commit()
        db.refresh(ord_row)
        oid = ord_row.id
        cleanup_registry["order_ids"].append(oid)

    # Disallowed jump: pending_payment -> delivered.
    r_bad = client.patch(
        f"/api/v1/admin/orders/{oid}/status",
        headers=headers,
        json={"status": "delivered"},
    )
    assert r_bad.status_code == 409

    for nxt in ("paid", "printing", "shipped", "delivered"):
        r_ok = client.patch(
            f"/api/v1/admin/orders/{oid}/status",
            headers=headers,
            json={"status": nxt},
        )
        assert r_ok.status_code == 200, r_ok.text

    # 3. Media upload validation + valid upload + delete cleanup.
    r_fake = client.post(
        "/api/v1/admin/media/upload",
        headers=headers,
        files={"file": ("evil.jpg", b"not-a-real-image", "image/jpeg")},
        data={"alt_text": "Fake file test", "product_id": str(pid)},
    )
    assert r_fake.status_code == 415

    r_up = client.post(
        "/api/v1/admin/media/upload",
        headers=headers,
        files={"file": ("real.jpg", _make_jpeg_bytes(), "image/jpeg")},
        data={"alt_text": "Valid Step 8 backdrop photo", "product_id": str(pid)},
    )
    assert r_up.status_code == 201, r_up.text
    up_body = r_up.json()
    assert up_body["storage_key"].startswith("products/")
    assert "://" not in up_body["storage_key"]
    media_id = up_body["id"]

    r_del = client.delete(f"/api/v1/admin/media/{media_id}", headers=headers)
    assert r_del.status_code == 200
    assert r_del.json()["removed_files"] >= 1

    with get_session_factory()() as db:
        assert db.get(MediaAsset, media_id) is None
        assert db.scalar(
            select(StoredFile).where(StoredFile.storage_key == up_body["storage_key"])
        ) is None
