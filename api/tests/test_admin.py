from collections.abc import Generator

import pyotp
from alembic import command
from alembic.config import Config
from app.core.cache import get_cache
from app.core.database import get_db
from app.core.security import (
    ACCESS_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    generate_totp_secret,
    hash_password,
)
from app.main import create_app
from app.models.order import Order
from app.models.user import User
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


def _setup_admin_env(
    alembic_config: Config,
    sqlite_engine: Engine,
) -> tuple[TestClient, str, str, int]:
    command.upgrade(alembic_config, "head")
    get_cache().clear()
    owner_secret = generate_totp_secret()
    staff_secret = generate_totp_secret()

    with Session(sqlite_engine) as session:
        session.add(
            User(
                email="owner@backdropimperia.com",
                full_name="Owner Admin",
                password_hash=hash_password("StrongOwnerPass123!"),
                role="owner",
                status="active",
                totp_secret=owner_secret,
                totp_enabled=True,
            )
        )
        session.add(
            User(
                email="staff@backdropimperia.com",
                full_name="Staff Member",
                password_hash=hash_password("StrongStaffPass123!"),
                role="staff",
                status="active",
                totp_secret=staff_secret,
                totp_enabled=True,
            )
        )
        order = Order(
            order_number="BI-ADM-TEST1",
            customer_name="Test Buyer",
            customer_phone="+919800001234",
            shipping_address_json={"line1": "10 Main St", "city": "Surat", "state": "Gujarat"},
            status="pending_payment",
            payment_method="razorpay",
            subtotal_paise=129900,
            total_paise=129900,
        )
        session.add(order)
        session.commit()
        order_id = int(order.id)

    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        with Session(sqlite_engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app), owner_secret, staff_secret, order_id


def test_admin_login_2fa_refresh_rotation_and_audit(
    alembic_config: Config,
    sqlite_engine: Engine,
) -> None:
    client, owner_secret, _, order_id = _setup_admin_env(alembic_config, sqlite_engine)

    unauth = client.get("/api/v1/admin/auth/me")
    assert unauth.status_code == 401

    bad_totp = client.post(
        "/api/v1/admin/auth/login",
        json={
            "email": "owner@backdropimperia.com",
            "password": "StrongOwnerPass123!",
            "totp_code": "000000",
        },
    )
    assert bad_totp.status_code == 401

    valid_code = pyotp.TOTP(owner_secret).now()
    login = client.post(
        "/api/v1/admin/auth/login",
        json={
            "email": "owner@backdropimperia.com",
            "password": "StrongOwnerPass123!",
            "totp_code": valid_code,
        },
    )
    assert login.status_code == 200
    assert login.json()["role"] == "owner"
    set_cookie_header = " ".join(login.headers.get_list("set-cookie")).lower()
    assert "httponly" in set_cookie_header
    assert "samesite=strict" in set_cookie_header
    assert ACCESS_COOKIE_NAME in client.cookies
    old_refresh = client.cookies.get(REFRESH_COOKIE_NAME)

    # Refresh rotates token and revokes old refresh token.
    ref = client.post("/api/v1/admin/auth/refresh")
    assert ref.status_code == 200
    new_refresh = client.cookies.get(REFRESH_COOKIE_NAME)
    assert new_refresh != old_refresh

    client.cookies.set(REFRESH_COOKIE_NAME, old_refresh or "")
    replay = client.post("/api/v1/admin/auth/refresh")
    assert replay.status_code == 401

    # Re-login to execute write operations.
    client.post(
        "/api/v1/admin/auth/login",
        json={
            "email": "owner@backdropimperia.com",
            "password": "StrongOwnerPass123!",
            "totp_code": pyotp.TOTP(owner_secret).now(),
        },
    )

    prod_res = client.post(
        "/api/v1/admin/products",
        json={
            "slug": "admin-added-arch",
            "name": "Admin Added Arch",
            "occasion": "Newborn",
            "style": "Pastel",
            "short_description": "Added via admin dashboard for testing.",
            "starting_price_paise": 139900,
            "status": "published",
            "variants": [
                {
                    "sku": "BI-ADM-5X7",
                    "size_label": "5 x 7 ft",
                    "width_ft": 5,
                    "height_ft": 7,
                    "price_paise": 139900,
                }
            ],
        },
    )
    assert prod_res.status_code == 201
    product_id = prod_res.json()["id"]

    # Register media with required alt text.
    bad_media = client.post(
        "/api/v1/admin/media/register",
        json={
            "object_key": "media/images/2026/12/test1/1280.webp",
            "mime_type": "image/webp",
            "alt_text": "",
            "product_id": product_id,
        },
    )
    assert bad_media.status_code == 422

    ok_media = client.post(
        "/api/v1/admin/media/register",
        json={
            "object_key": "media/images/2026/12/test1/1280.webp",
            "mime_type": "image/webp",
            "width": 1280,
            "height": 960,
            "alt_text": "Admin added arch backdrop",
            "product_id": product_id,
        },
    )
    assert ok_media.status_code == 201

    # Confirm visible live on public storefront catalog API.
    public_prod = client.get("/api/v1/products/admin-added-arch")
    assert public_prod.status_code == 200
    assert len(public_prod.json()["media"]) == 1

    # Change order status.
    status_res = client.patch(
        f"/api/v1/admin/orders/{order_id}/status",
        json={"status": "printing"},
    )
    assert status_res.status_code == 200
    assert status_res.json()["status"] == "printing"

    # Confirm redirect CRUD.
    redir = client.post(
        "/api/v1/admin/redirects",
        json={"from_path": "/old-page", "to_path": "/shop", "status_code": 301},
    )
    assert redir.status_code == 201

    # Audit log recorded every write.
    audit_rows = client.get("/api/v1/admin/audit-log").json()
    actions = {row["action"] for row in audit_rows}
    assert {"login", "create", "register", "status_change"}.issubset(actions)


def test_admin_rbac_and_lockout(
    alembic_config: Config,
    sqlite_engine: Engine,
) -> None:
    client, _, staff_secret, order_id = _setup_admin_env(alembic_config, sqlite_engine)

    # Staff can log in and update order status, but cannot create products or read audit log.
    login = client.post(
        "/api/v1/admin/auth/login",
        json={
            "email": "staff@backdropimperia.com",
            "password": "StrongStaffPass123!",
            "totp_code": pyotp.TOTP(staff_secret).now(),
        },
    )
    assert login.status_code == 200

    assert (
        client.patch(f"/api/v1/admin/orders/{order_id}/status", json={"status": "paid"}).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/admin/products",
            json={
                "slug": "staff-blocked",
                "name": "Blocked",
                "occasion": "Birthday",
                "short_description": "Should be forbidden for staff.",
                "starting_price_paise": 129900,
            },
        ).status_code
        == 403
    )
    assert client.get("/api/v1/admin/audit-log").status_code == 403

    # Lockout after 5 failed attempts.
    for _ in range(5):
        client.post(
            "/api/v1/admin/auth/login",
            json={
                "email": "owner@backdropimperia.com",
                "password": "wrong-password",
                "totp_code": "123456",
            },
        )
    locked = client.post(
        "/api/v1/admin/auth/login",
        json={
            "email": "owner@backdropimperia.com",
            "password": "wrong-password",
            "totp_code": "123456",
        },
    )
    assert locked.status_code == 423
