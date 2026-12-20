"""Background task updating denormalized product counters (reviews, rating, orders).

Usage:
    api/.venv/bin/python -m app.tasks.refresh_counters
"""

from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_session_factory
from app.models.catalog import Product
from app.models.order import Order, OrderItem, Review


def refresh_product_counters(session: Session) -> int:
    review_stats = {
        int(pid): (int(cnt), Decimal(str(round(float(avg_rating or 0), 2))))
        for pid, cnt, avg_rating in session.execute(
            select(
                Review.product_id,
                func.count(Review.id),
                func.avg(Review.rating),
            )
            .where(Review.status == "approved")
            .group_by(Review.product_id)
        ).all()
    }

    order_stats = {
        int(pid): int(cnt)
        for pid, cnt in session.execute(
            select(
                OrderItem.product_id,
                func.count(func.distinct(OrderItem.order_id)),
            )
            .join(Order, Order.id == OrderItem.order_id)
            .where(
                OrderItem.product_id.is_not(None),
                Order.status.in_(("paid", "printing", "shipped", "delivered")),
            )
            .group_by(OrderItem.product_id)
        ).all()
        if pid is not None
    }

    updated = 0
    for product in session.scalars(select(Product)).all():
        r_count, r_avg = review_stats.get(product.id, (0, Decimal("0.00")))
        o_count = order_stats.get(product.id, 0)
        if (
            product.review_count != r_count
            or product.rating_average != r_avg
            or product.order_count != o_count
        ):
            product.review_count = r_count
            product.rating_average = r_avg
            product.order_count = o_count
            updated += 1
    session.commit()
    return updated


def main() -> int:
    with get_session_factory()() as db:
        count = refresh_product_counters(db)
    print(f"Refreshed denormalized counters on {count} product(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
