"""Server-side tests for real shipping calculation from MySQL site_settings."""

from __future__ import annotations

from uuid import uuid4

from app.core.database import get_session_factory
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy import text

SHIPPING_KEYS = (
    "shipping_flat_fee_paise",
    "free_shipping_threshold_paise",
    "shipping_city_overrides_json",
)


def _snapshot_and_set(values: dict[str, str]) -> dict[str, str | None]:
    sf = get_session_factory()
    prev: dict[str, str | None] = {}
    with sf() as db:
        for k, v in values.items():
            row = db.execute(
                text("SELECT value_text FROM site_settings WHERE setting_key = :k"),
                {"k": k},
            ).fetchone()
            prev[k] = row[0] if row else None
            if row is None:
                db.execute(
                    text(
                        "INSERT INTO site_settings (setting_key, value_text) VALUES (:k, :v)"
                    ),
                    {"k": k, "v": v},
                )
            else:
                db.execute(
                    text("UPDATE site_settings SET value_text = :v WHERE setting_key = :k"),
                    {"k": k, "v": v},
                )
        db.commit()
    return prev


def _restore(prev: dict[str, str | None]) -> None:
    sf = get_session_factory()
    with sf() as db:
        for k, v in prev.items():
            if v is None:
                db.execute(text("DELETE FROM site_settings WHERE setting_key = :k"), {"k": k})
            else:
                db.execute(
                    text("UPDATE site_settings SET value_text = :v WHERE setting_key = :k"),
                    {"k": k, "v": v},
                )
        db.commit()


def test_shipping_flat_threshold_city_override_and_razorpay_exact_match() -> None:
    prev = _snapshot_and_set(
        {
            "shipping_flat_fee_paise": "15000",  # Rs 150
            "free_shipping_threshold_paise": "300000",  # Rs 3,000
            "shipping_city_overrides_json": '{"surat": 0, "delhi": 25000}',
        }
    )
    sf = get_session_factory()
    with sf() as db:
        variant_row = db.execute(
            text(
                "SELECT id, price_paise FROM product_variants "
                "WHERE status = 'active' AND price_paise < 250000 LIMIT 1"
            )
        ).fetchone()
        assert variant_row is not None
        variant_id, unit_price = int(variant_row[0]), int(variant_row[1])

    client = TestClient(app)
    created_order_numbers: list[str] = []
    try:
        # Add 1 item
        add_res = client.post("/api/v1/cart/items", json={"variant_id": variant_id, "quantity": 1})
        assert add_res.status_code == 201
        cart = add_res.json()
        assert cart["subtotal_paise"] == unit_price
        assert cart["shipping_paise"] == 15000
        assert cart["shipping_status"] == "pending_pin"
        assert cart["total_paise"] == unit_price + 15000
        assert cart["amount_to_free_shipping_paise"] == max(0, 300000 - unit_price)

        # City override: Surat -> Free
        surat_cart = client.get("/api/v1/cart?city=Surat&pin_code=395004").json()
        assert surat_cart["shipping_paise"] == 0
        assert surat_cart["shipping_status"] == "free"
        assert surat_cart["total_paise"] == unit_price

        # City override: Delhi -> Rs 250
        delhi_cart = client.get("/api/v1/cart?city=Delhi&pin_code=110001").json()
        assert delhi_cart["shipping_paise"] == 25000
        assert delhi_cart["shipping_status"] == "calculated"
        assert delhi_cart["total_paise"] == unit_price + 25000

        # Checkout with Delhi -> order & Razorpay amount MUST match displayed total exactly
        co_res = client.post(
            "/api/v1/checkout",
            json={
                "customer_name": "Shipping Test",
                "customer_phone": "+91 98765 43210",
                "customer_email": f"ship-{uuid4().hex[:6]}@example.test",
                "address_line1": "12 Test Lane",
                "city": "Delhi",
                "state": "Delhi",
                "pin_code": "110001",
                "payment_method": "razorpay",
            },
        )
        assert co_res.status_code == 201
        co = co_res.json()
        order_num = co["order"]["order_number"]
        created_order_numbers.append(order_num)
        assert co["order"]["shipping_paise"] == 25000
        assert co["order"]["total_paise"] == delhi_cart["total_paise"]
        assert co["razorpay_amount_paise"] == delhi_cart["total_paise"]

        # Free shipping threshold met with qty 3 (>= Rs 3,000)
        client.post("/api/v1/cart/items", json={"variant_id": variant_id, "quantity": 3})
        thresh_cart = client.get("/api/v1/cart?city=Delhi&pin_code=110001").json()
        assert thresh_cart["subtotal_paise"] >= 300000
        assert thresh_cart["shipping_paise"] == 0
        assert thresh_cart["shipping_status"] == "free"
        assert thresh_cart["total_paise"] == thresh_cart["subtotal_paise"]
    finally:
        _restore(prev)
        with sf() as db:
            for onum in created_order_numbers:
                db.execute(text("DELETE FROM orders WHERE order_number = :n"), {"n": onum})
            db.commit()
