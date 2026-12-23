"""Step 28 & DB standards endpoints: verified-only reviews & double opt-in newsletter
with append-only consent proof log and unsubscribe support.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.rate_limit import get_rate_limiter
from app.core.urls import site_url
from app.core.validation import validate_optional_email
from app.integrations.customer_mail import _send_customer_email
from app.models.catalog import Product
from app.models.growth import NewsletterConsentLog, NewsletterSubscriber
from app.models.order import Coupon, Review
from app.models.user import SiteSetting

router = APIRouter(tags=["growth"])

CONSENT_VERSION = "2026-12-v1"
CONSENT_TEXT = (
    "Yes, email me new backdrop drops and studio guides (double opt-in). "
    "Unsubscribe anytime."
)


class NewsletterSubscribeRequest(BaseModel):
    email: str = Field(max_length=254)
    consent: bool = False
    source: str = Field(default="footer", max_length=64)
    website: str = Field(default="", max_length=200)

    @field_validator("email")
    @classmethod
    def _val_email(cls, value: str) -> str:
        clean = validate_optional_email(value)
        if not clean:
            raise ValueError("Enter a valid email address.")
        return clean


def _hash_value(settings: Settings, purpose: str, raw: str) -> str:
    key = f"{purpose}:{settings.jwt_secret}".encode()
    return hmac.new(key, raw.encode("utf-8"), hashlib.sha256).hexdigest()


@router.get("/reviews")
def list_verified_reviews(
    limit: int = Query(default=30, ge=1, le=100),
    product_slug: str | None = Query(default=None, max_length=180),
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Return ONLY approved, verified-purchase reviews (PROMPT.md 1.3 & 1.27)."""
    stmt = (
        select(Review, Product.name, Product.slug)
        .join(Product, Product.id == Review.product_id)
        .where(Review.status == "approved", Review.is_verified_purchase.is_(True))
    )
    if product_slug and product_slug.strip():
        stmt = stmt.where(Product.slug == product_slug.strip())
    rows = db.execute(stmt.order_by(Review.created_at.desc()).limit(limit)).all()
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


@router.get("/coupons/active")
def list_active_coupons(db: Session = Depends(get_db)) -> dict[str, Any]:  # noqa: B008
    """Return real active, non-expired coupons from MySQL (never fabricated)."""
    now = datetime.now(UTC)
    rows = list(
        db.scalars(
            select(Coupon)
            .where(Coupon.status == "active")
            .order_by(Coupon.ends_at.is_(None).asc(), Coupon.ends_at.asc(), Coupon.id.desc())
            .limit(8)
        )
    )
    items: list[dict[str, Any]] = []
    for c in rows:
        starts = (
            c.starts_at.replace(tzinfo=UTC)
            if c.starts_at and c.starts_at.tzinfo is None
            else c.starts_at
        )
        ends = (
            c.ends_at.replace(tzinfo=UTC)
            if c.ends_at and c.ends_at.tzinfo is None
            else c.ends_at
        )
        if starts is not None and now < starts:
            continue
        if ends is not None and now > ends:
            continue
        if c.usage_limit is not None and c.used_count >= c.usage_limit:
            continue
        items.append(
            {
                "code": c.code,
                "discount_type": c.discount_type,
                "discount_value": c.discount_value,
                "min_order_paise": c.min_order_paise,
                "max_discount_paise": c.max_discount_paise,
                "first_order_only": c.first_order_only,
                "ends_at": ends.isoformat() if ends else None,
            }
        )
    return {"items": items}


@router.get("/shipping/estimate")
def estimate_shipping_by_pin(
    pin_code: str = Query(min_length=6, max_length=10),
    subtotal_paise: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Dynamic delivery estimate using live date, PIN zone, and MySQL site_settings."""
    clean = "".join(ch for ch in pin_code if ch.isdigit())
    if len(clean) != 6 or clean.startswith("0"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Enter a valid 6-digit Indian PIN code.",
        )

    rows = list(
        db.scalars(
            select(SiteSetting).where(
                SiteSetting.setting_key.in_(
                    ["shipping_flat_fee_paise", "free_shipping_threshold_paise"]
                )
            )
        )
    )
    kv = {r.setting_key: r.value_text for r in rows}
    try:
        flat_fee_paise = max(0, int(kv.get("shipping_flat_fee_paise", "0") or "0"))
    except ValueError:
        flat_fee_paise = 0
    try:
        free_threshold_paise = max(
            0, int(kv.get("free_shipping_threshold_paise", "0") or "0")
        )
    except ValueError:
        free_threshold_paise = 0

    now_ist = datetime.now(UTC) + timedelta(hours=5, minutes=30)
    if clean.startswith(("395", "394")):
        zone = "Surat local area"
        min_days, max_days = 2, 3
    elif clean.startswith(("36", "37", "38", "39", "40", "41", "42", "43", "44")):
        zone = "Gujarat & West India"
        min_days, max_days = 4, 6
    elif clean.startswith(("11", "12", "20", "30", "50", "56", "60", "70")):
        zone = "Metro courier zone"
        min_days, max_days = 5, 7
    else:
        zone = "Pan-India courier zone"
        min_days, max_days = 6, 9

    earliest = (now_ist + timedelta(days=min_days)).date()
    latest = (now_ist + timedelta(days=max_days)).date()
    is_free = free_threshold_paise > 0 and subtotal_paise >= free_threshold_paise
    shipping_paise = 0 if is_free else flat_fee_paise

    return {
        "pin_code": clean,
        "zone": zone,
        "estimated_from": earliest.isoformat(),
        "estimated_to": latest.isoformat(),
        "shipping_paise": shipping_paise,
        "is_free": is_free,
        "free_shipping_threshold_paise": free_threshold_paise,
        "note": (
            f"Printed to order in Surat. Estimated arrival for {zone}: "
            f"{earliest.strftime('%d %b')} to {latest.strftime('%d %b')}."
        ),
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
    raw_unsub = secrets.token_urlsafe(24)
    thash = _hash_value(settings, "newsletter-confirm-v1", raw_token)
    uhash = _hash_value(settings, "newsletter-unsub-v1", raw_unsub)
    ip_hash = _hash_value(settings, "ip-v1", ip) if ip != "unknown" else None

    sub = db.scalar(
        select(NewsletterSubscriber).where(NewsletterSubscriber.email == payload.email)
    )
    if sub is None:
        sub = NewsletterSubscriber(
            email=payload.email,
            status="pending",
            confirm_token_hash=thash,
            unsubscribe_token_hash=uhash,
            consent_version=CONSENT_VERSION,
            source=payload.source,
        )
        db.add(sub)
    elif sub.status in {"pending", "unsubscribed"}:
        sub.status = "pending"
        sub.confirm_token_hash = thash
        sub.unsubscribe_token_hash = uhash
        sub.consent_version = CONSENT_VERSION
        sub.source = payload.source
        sub.unsubscribed_at = None

    db.add(
        NewsletterConsentLog(
            email=payload.email,
            action="subscribe",
            consent_version=CONSENT_VERSION,
            consent_text_snapshot=CONSENT_TEXT,
            source=payload.source,
            ip_hash=ip_hash,
        )
    )
    db.commit()

    confirm_link = site_url(f"/guides?newsletter_token={raw_token}")
    unsub_link = site_url(f"/guides?newsletter_unsub={raw_unsub}")
    _send_customer_email(
        settings,
        to_email=payload.email,
        subject="Confirm your Backdrop Imperia newsletter subscription",
        text_body=(
            f"Hello,\n\nPlease confirm your subscription by visiting:\n{confirm_link}\n\n"
            f"Unsubscribe anytime:\n{unsub_link}\n\n"
            "If you did not ask to subscribe, ignore this email.\n"
        ),
        meta={
            "kind": "newsletter_confirm",
            "token": raw_token,
            "unsubscribe_token": raw_unsub,
        },
    )
    return {"status": "ok", "message": msg}


@router.post("/newsletter/confirm")
def confirm_newsletter(
    token: str = Query(..., min_length=16, max_length=128),
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> dict[str, str]:
    thash = _hash_value(settings, "newsletter-confirm-v1", token)
    sub = db.scalar(
        select(NewsletterSubscriber).where(NewsletterSubscriber.confirm_token_hash == thash)
    )
    if sub is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This confirmation link is invalid or expired.",
        )
    sub.status = "confirmed"
    sub.confirmed_at = datetime.now(UTC)
    db.add(
        NewsletterConsentLog(
            email=sub.email,
            action="confirm",
            consent_version=sub.consent_version,
            consent_text_snapshot=CONSENT_TEXT,
            source=sub.source or "email_link",
        )
    )
    db.commit()
    return {"status": "confirmed", "message": "Thanks, you are subscribed."}


@router.post("/newsletter/unsubscribe")
def unsubscribe_newsletter(
    token: str = Query(..., min_length=16, max_length=128),
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> dict[str, str]:
    uhash = _hash_value(settings, "newsletter-unsub-v1", token)
    sub = db.scalar(
        select(NewsletterSubscriber).where(NewsletterSubscriber.unsubscribe_token_hash == uhash)
    )
    if sub is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This unsubscribe link is invalid.",
        )
    sub.status = "unsubscribed"
    sub.unsubscribed_at = datetime.now(UTC)
    db.add(
        NewsletterConsentLog(
            email=sub.email,
            action="unsubscribe",
            consent_version=sub.consent_version,
            consent_text_snapshot="Unsubscribed via token link.",
            source="email_link",
        )
    )
    db.commit()
    return {"status": "unsubscribed", "message": "You have been unsubscribed."}
