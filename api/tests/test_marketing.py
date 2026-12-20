from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from alembic import command
from alembic.config import Config
from app.main import create_app
from app.models.order import Order
from app.tasks.review_requests import find_orders_due_for_review, run_review_request_batch
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


def test_marketing_events_blocked_without_consent() -> None:
    app = create_app()
    client = TestClient(app)

    res = client.post(
        "/api/v1/marketing/events",
        json={
            "event_name": "purchase",
            "event_id": "evt-dedup-001",
            "consent_granted": False,
            "params": {"value": 1299, "currency": "INR"},
        },
    )
    assert res.status_code == 200
    assert res.json()["status"] == "blocked_no_consent"
    assert res.json()["ga4_status"] == "blocked"
    assert res.json()["meta_capi_status"] == "blocked"


def test_marketing_events_dispatched_with_matching_event_id() -> None:
    app = create_app()
    client = TestClient(app)

    with (
        patch("app.routers.marketing.send_ga4_mp_event", return_value="sent") as mock_ga4,
        patch("app.routers.marketing.send_meta_capi_event", return_value="sent") as mock_meta,
    ):
        res = client.post(
            "/api/v1/marketing/events",
            json={
                "event_name": "add_to_cart",
                "event_id": "evt-dedup-abc123",
                "consent_granted": True,
                "params": {"value": 1299, "currency": "INR"},
            },
        )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "dispatched"
    assert body["event_id"] == "evt-dedup-abc123"
    assert mock_ga4.call_args.kwargs["event_id"] == "evt-dedup-abc123"
    assert mock_meta.call_args.kwargs["event_id"] == "evt-dedup-abc123"


def test_marketing_events_rejects_unknown_event_name() -> None:
    app = create_app()
    client = TestClient(app)
    res = client.post(
        "/api/v1/marketing/events",
        json={
            "event_name": "not_a_real_event",
            "event_id": "evt-bad-001",
            "consent_granted": True,
        },
    )
    assert res.status_code == 422


def test_review_request_automation_five_day_cutoff(
    alembic_config: Config,
    sqlite_engine: Engine,
) -> Generator[None, None, None] | None:
    command.upgrade(alembic_config, "head")
    now = datetime.now(UTC)

    with Session(sqlite_engine) as session:
        session.add_all(
            [
                Order(
                    order_number="BI-REV-DUE",
                    customer_name="Due Buyer",
                    customer_phone="+919800001001",
                    shipping_address_json={"city": "Surat"},
                    status="delivered",
                    payment_method="razorpay",
                    subtotal_paise=129900,
                    total_paise=129900,
                    marketing_consent=True,
                    delivered_at=now - timedelta(days=6),
                ),
                Order(
                    order_number="BI-REV-NOCONSENT",
                    customer_name="No Consent",
                    customer_phone="+919800001002",
                    shipping_address_json={"city": "Surat"},
                    status="delivered",
                    payment_method="razorpay",
                    subtotal_paise=129900,
                    total_paise=129900,
                    marketing_consent=False,
                    delivered_at=now - timedelta(days=10),
                ),
                Order(
                    order_number="BI-REV-RECENT",
                    customer_name="Recent Buyer",
                    customer_phone="+919800001003",
                    shipping_address_json={"city": "Surat"},
                    status="delivered",
                    payment_method="razorpay",
                    subtotal_paise=129900,
                    total_paise=129900,
                    marketing_consent=True,
                    delivered_at=now - timedelta(days=2),
                ),
            ]
        )
        session.commit()

        due = find_orders_due_for_review(session, days_after_delivery=5, now=now)
        assert [o.order_number for o in due] == ["BI-REV-DUE"]

        queued = run_review_request_batch(session, dry_run=True)
        assert len(queued) == 1
        assert queued[0]["order_number"] == "BI-REV-DUE"
        assert "wa.me" in queued[0]["whatsapp_url"]
    return None
