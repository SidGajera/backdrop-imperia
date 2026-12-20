import json
from collections.abc import Generator

from alembic import command
from alembic.config import Config
from app.core.config import get_settings
from app.core.cookies import CART_COOKIE_NAME, verify_cart_cookie
from app.core.database import get_db
from app.integrations.razorpay import (
    compute_payment_signature,
    compute_webhook_signature,
    effective_payment_secret,
    effective_webhook_secret,
)
from app.main import create_app
from app.models.catalog import ProductVariant
from app.services.gst import calculate_gst_inclusive
from fastapi.testclient import TestClient
from scripts.seed import seed_collections, seed_products
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


def _setup_client(alembic_config: Config, sqlite_engine: Engine) -> tuple[TestClient, int]:
    command.upgrade(alembic_config, "head")
    with Session(sqlite_engine) as session:
        seed_collections(session)
        seed_products(session)
        variant = session.scalar(
            select(ProductVariant).where(ProductVariant.sku == "BI-BD-JUNGLE-5X7")
        )
        assert variant is not None
        variant_id = int(variant.id)

    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        with Session(sqlite_engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app), variant_id


def test_gst_split_intrastate_and_interstate() -> None:
    intra = calculate_gst_inclusive(129900, 12, "Gujarat", "Gujarat")
    assert intra.is_intrastate is True
    assert intra.igst_paise == 0
    assert intra.cgst_paise + intra.sgst_paise + intra.taxable_paise == 129900
    assert abs(intra.cgst_paise - intra.sgst_paise) <= 1

    inter = calculate_gst_inclusive(129900, 12, "Maharashtra", "Gujarat")
    assert inter.is_intrastate is False
    assert inter.cgst_paise == 0
    assert inter.sgst_paise == 0
    assert inter.igst_paise + inter.taxable_paise == 129900


def test_cart_cookie_lifecycle_and_tamper_resistance(
    alembic_config: Config,
    sqlite_engine: Engine,
) -> None:
    client, variant_id = _setup_client(alembic_config, sqlite_engine)
    settings = get_settings()

    empty_res = client.get("/api/v1/cart")
    assert empty_res.status_code == 200
    assert empty_res.json()["item_count"] == 0
    cookie = client.cookies.get(CART_COOKIE_NAME)
    assert verify_cart_cookie(cookie, settings.jwt_secret) is not None
    assert verify_cart_cookie(f"{cookie}tampered", settings.jwt_secret) is None

    add_res = client.post("/api/v1/cart/items", json={"variant_id": variant_id, "quantity": 2})
    assert add_res.status_code == 201
    cart = add_res.json()
    assert cart["item_count"] == 2
    assert cart["subtotal_paise"] == 129900 * 2
    item_id = cart["items"][0]["id"]

    patch_res = client.patch(f"/api/v1/cart/items/{item_id}", json={"quantity": 1})
    assert patch_res.status_code == 200
    assert patch_res.json()["item_count"] == 1

    del_res = client.delete(f"/api/v1/cart/items/{item_id}")
    assert del_res.status_code == 200
    assert del_res.json()["item_count"] == 0

    empty_checkout = client.post(
        "/api/v1/checkout",
        json={
            "customer_name": "Asha Patel",
            "customer_phone": "+919876543210",
            "address_line1": "12 Ring Road",
            "city": "Surat",
            "state": "Gujarat",
            "pin_code": "395004",
            "payment_method": "razorpay",
        },
    )
    assert empty_checkout.status_code == 400


def test_razorpay_checkout_verify_idempotency_and_invoice(
    alembic_config: Config,
    sqlite_engine: Engine,
) -> None:
    client, variant_id = _setup_client(alembic_config, sqlite_engine)
    settings = get_settings()

    client.post("/api/v1/cart/items", json={"variant_id": variant_id, "quantity": 1})
    co_res = client.post(
        "/api/v1/checkout",
        json={
            "customer_name": "Meera Shah",
            "customer_phone": "+919811112222",
            "address_line1": "44 CG Road",
            "city": "Ahmedabad",
            "state": "Gujarat",
            "pin_code": "380009",
            "payment_method": "razorpay",
        },
    )
    assert co_res.status_code == 201
    co = co_res.json()
    order = co["order"]
    assert order["status"] == "pending_payment"
    assert order["invoice_number"].startswith("BI-")
    assert order["cgst_paise"] > 0 and order["sgst_paise"] > 0 and order["igst_paise"] == 0
    assert co["razorpay_mode"] == "test_simulator"

    rzp_order_id = co["razorpay_order_id"]
    rzp_payment_id = "pay_test_unit_001"

    bad_verify = client.post(
        "/api/v1/payments/razorpay/verify",
        json={
            "order_number": order["order_number"],
            "razorpay_order_id": rzp_order_id,
            "razorpay_payment_id": rzp_payment_id,
            "razorpay_signature": "bad_signature_value",
        },
    )
    assert bad_verify.status_code == 400

    valid_sig = compute_payment_signature(
        rzp_order_id,
        rzp_payment_id,
        effective_payment_secret(settings),
    )
    ok_verify = client.post(
        "/api/v1/payments/razorpay/verify",
        json={
            "order_number": order["order_number"],
            "razorpay_order_id": rzp_order_id,
            "razorpay_payment_id": rzp_payment_id,
            "razorpay_signature": valid_sig,
        },
    )
    assert ok_verify.status_code == 200
    assert ok_verify.json()["status"] == "paid"
    assert ok_verify.json()["already_processed"] is False

    dup_verify = client.post(
        "/api/v1/payments/razorpay/verify",
        json={
            "order_number": order["order_number"],
            "razorpay_order_id": rzp_order_id,
            "razorpay_payment_id": rzp_payment_id,
            "razorpay_signature": valid_sig,
        },
    )
    assert dup_verify.status_code == 200
    assert dup_verify.json()["already_processed"] is True

    inv = client.get(f"/api/v1/orders/{order['order_number']}/invoice.pdf")
    assert inv.status_code == 200
    assert inv.headers["content-type"] == "application/pdf"
    assert inv.content.startswith(b"%PDF-")
    assert len(inv.content) > 1000


def test_razorpay_webhook_signature_and_idempotency(
    alembic_config: Config,
    sqlite_engine: Engine,
) -> None:
    client, variant_id = _setup_client(alembic_config, sqlite_engine)
    settings = get_settings()

    client.post("/api/v1/cart/items", json={"variant_id": variant_id, "quantity": 1})
    co = client.post(
        "/api/v1/checkout",
        json={
            "customer_name": "Riya Verma",
            "customer_phone": "+919822223333",
            "address_line1": "10 Linking Road",
            "city": "Mumbai",
            "state": "Maharashtra",
            "pin_code": "400050",
            "payment_method": "razorpay",
        },
    ).json()
    order_number = co["order"]["order_number"]
    assert co["order"]["igst_paise"] > 0 and co["order"]["cgst_paise"] == 0

    event_payload = {
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "id": "pay_wh_001",
                    "order_id": co["razorpay_order_id"],
                }
            }
        },
    }
    raw_body = json.dumps(event_payload).encode("utf-8")

    bad_wh = client.post(
        "/api/v1/webhooks/razorpay",
        content=raw_body,
        headers={
            "Content-Type": "application/json",
            "X-Razorpay-Signature": "wrong",
            "X-Razorpay-Event-Id": "evt_001",
        },
    )
    assert bad_wh.status_code == 400

    valid_wh_sig = compute_webhook_signature(raw_body, effective_webhook_secret(settings))
    first_wh = client.post(
        "/api/v1/webhooks/razorpay",
        content=raw_body,
        headers={
            "Content-Type": "application/json",
            "X-Razorpay-Signature": valid_wh_sig,
            "X-Razorpay-Event-Id": "evt_001",
        },
    )
    assert first_wh.status_code == 200
    assert first_wh.json()["status"] == "processed"
    assert first_wh.json()["order_number"] == order_number

    order_after = client.get(f"/api/v1/orders/{order_number}").json()
    assert order_after["status"] == "paid"

    second_wh = client.post(
        "/api/v1/webhooks/razorpay",
        content=raw_body,
        headers={
            "Content-Type": "application/json",
            "X-Razorpay-Signature": valid_wh_sig,
            "X-Razorpay-Event-Id": "evt_001",
        },
    )
    assert second_wh.status_code == 200
    assert second_wh.json()["status"] == "already_processed"


def test_whatsapp_enquiry_flow_is_not_a_payment(
    alembic_config: Config,
    sqlite_engine: Engine,
) -> None:
    client, variant_id = _setup_client(alembic_config, sqlite_engine)
    client.post("/api/v1/cart/items", json={"variant_id": variant_id, "quantity": 1})

    res = client.post(
        "/api/v1/checkout",
        json={
            "customer_name": "Kiran Desai",
            "customer_phone": "+919833334444",
            "address_line1": "8 Athwa Lines",
            "city": "Surat",
            "state": "Gujarat",
            "pin_code": "395007",
            "payment_method": "whatsapp_enquiry",
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["razorpay_order_id"] is None
    assert body["order"]["status"] == "whatsapp_enquiry"
    assert body["order"]["payment_method"] == "whatsapp_enquiry"
    assert "wa.me" in body["order"]["whatsapp_url"]
