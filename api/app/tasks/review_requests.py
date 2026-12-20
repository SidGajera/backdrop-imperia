"""Scheduled task: find delivered orders eligible for a 5-day post-delivery review request.

Run daily via cron (Linux systemd timer or crontab):
    api/.venv/bin/python -m app.tasks.review_requests
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.urls import site_url
from app.integrations.notifications import build_owner_whatsapp_link, send_owner_email
from app.models.order import Order


def find_orders_due_for_review(
    session: Session,
    days_after_delivery: int = 5,
    now: datetime | None = None,
) -> list[Order]:
    cutoff = (now or datetime.now(UTC)) - timedelta(days=days_after_delivery)
    stmt = select(Order).where(
        Order.status == "delivered",
        Order.marketing_consent.is_(True),
        Order.delivered_at.is_not(None),
        Order.delivered_at <= cutoff,
    )
    return list(session.scalars(stmt).all())


def run_review_request_batch(session: Session, dry_run: bool = False) -> list[dict[str, str]]:
    settings = get_settings()
    due_orders = find_orders_due_for_review(session)
    queued: list[dict[str, str]] = []

    for order in due_orders:
        review_url = site_url("/shop")
        message = (
            f"Hi {order.customer_name}, thank you for ordering {order.order_number} "
            f"from Backdrop Imperia. How did your shoot turn out? Leave a verified review: "
            f"{review_url}"
        )
        wa_link = build_owner_whatsapp_link(settings, message)
        status = "dry_run"
        if not dry_run:
            status = send_owner_email(
                settings,
                subject=f"[Backdrop Imperia] Review request queued for {order.order_number}",
                body=f"{message}\nWhatsApp link: {wa_link}",
            )
        queued.append(
            {
                "order_number": order.order_number,
                "status": status,
                "whatsapp_url": wa_link,
            }
        )
    return queued


if __name__ == "__main__":
    sf = get_session_factory()
    with sf() as db:
        results = run_review_request_batch(db)
    print(f"Queued {len(results)} review request(s).")
