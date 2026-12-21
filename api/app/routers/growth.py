"""Step 28 endpoints: verified-only public reviews and double opt-in newsletter."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.rate_limit import get_rate_limiter
from app.core.urls import site_url
from app.core.validation import validate_optional_email
from app.integrations.customer_mail import _send_customer_email
from app.models.catalog import Product
from app.models.order import Review

router = APIRouter(tags=["growth"])


class NewsletterSubscribeRequest(BaseModel):
    email: str = Field(max_length=254)
    consent: bool = False
    website: str = Field(default="", max_length=200)

    @field_validator("email")
    @classmethod
    def _val_email(cls, value: str) -> str:
        clean = validate_optional_email(value)
        if not clean:
            raise ValueError("Enter a valid email address.")
        return clean


def _token_hash(settings: Settings, token: str) -> str:
    key = f"newsletter-v1:{settings.jwt_secret}".encode()
    return hmac.new(key, token.encode("utf-8"), hashlib.sha256).hexdigest()


@router.get("/reviews")
def list_verified_reviews(
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Return ONLY approved, verified-purchase reviews (PROMPT.md 1.3 & 1.27)."""
    rows = db.execute(
        select(Review, Product.name, Product.slug)
        .join(Product, Product.id == Review.product_id)
        .where(Review.status == "approved", Review.is_verified_purchase.is_(True))
        .order_by(Review.created_at.desc())
        .limit(limit)
    ).all()
    count = len(rows)
    avg = round(sum(r.rating for r, _, _ in rows) / count, 2) if count > 0 else None
    return {
        "review_count": count,
        "average_rating": avg,
        "items": [
            {
                "id": r.id,
                "product_id": r.product_id,
                "product_name": prod_name,
                "product_slug": prod_slug,
                "reviewer_name": r.reviewer_name,
                "reviewer_location": r.reviewer_location,
                "rating": r.rating,
                "body": r.body,
                "created_at": r.created_at.isoformat(),
            }
            for r, prod_name, prod_slug in rows
        ],
    }


@router.post("/newsletter/subscribe")
def subscribe_newsletter(
    payload: NewsletterSubscribeRequest,
    request: Request,
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> dict[str, str]:
    msg = (
        "Check your email and click the confirmation link to finish subscribing. "
        "We never send promotional emails without confirmation."
    )
    if payload.website.strip():
        return {"status": "ok", "message": msg}
    if not payload.consent:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Please tick the consent box before subscribing.",
        )
    ip = request.client.host if request.client else "unknown"
    decision = get_rate_limiter().check(key=f"nl:{ip}", limit=8, window_seconds=600)
    if not decision.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Please wait a few minutes and try again.",
            headers={"Retry-After": str(decision.retry_after_seconds)},
        )

    raw_token = secrets.token_urlsafe(24)
    thash = _token_hash(settings, raw_token)
    existing = db.execute(
        text("SELECT id, status FROM newsletter_subscribers WHERE email = :e"),
        {"e": payload.email},
    ).fetchone()
    if existing is None:
        db.execute(
            text(
                "INSERT INTO newsletter_subscribers "
                "(email, status, confirm_token_hash, consent_version) "
                "VALUES (:e, 'pending', :h, '2026-12-v1')"
            ),
            {"e": payload.email, "h": thash},
        )
    else:
        db.execute(
            text(
                "UPDATE newsletter_subscribers SET confirm_token_hash = :h "
                "WHERE id = :id AND status = 'pending'"
            ),
            {"h": thash, "id": existing[0]},
        )
    db.commit()

    confirm_link = site_url(f"/guides?newsletter_token={raw_token}")
    _send_customer_email(
        settings,
        to_email=payload.email,
        subject="Confirm your Backdrop Imperia newsletter subscription",
        text_body=(
            f"Hello,\n\nPlease confirm your subscription by visiting:\n{confirm_link}\n\n"
            "If you did not ask to subscribe, ignore this email.\n"
        ),
        meta={"kind": "newsletter_confirm", "token": raw_token},
    )
    return {"status": "ok", "message": msg}


@router.post("/newsletter/confirm")
def confirm_newsletter(
    token: str = Query(..., min_length=16, max_length=128),
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> dict[str, str]:
    thash = _token_hash(settings, token)
    row = db.execute(
        text("SELECT id FROM newsletter_subscribers WHERE confirm_token_hash = :h"),
        {"h": thash},
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This confirmation link is invalid or expired.",
        )
    db.execute(
        text(
            "UPDATE newsletter_subscribers SET status = 'confirmed', confirmed_at = :now "
            "WHERE id = :id"
        ),
        {"now": datetime.now(UTC), "id": row[0]},
    )
    db.commit()
    return {"status": "confirmed", "message": "Thanks, you are subscribed."}
