"""Step 31 & 32 Hero Slider API (PROMPT.md 1.28, 1.30, 1.31).

Public endpoint returns valid, published, in-stock slides with live pricing/variants
and full v2 hero block fields (eyebrow, headline, accent_word, description, primary
and secondary CTAs, quick_add/whatsapp toggles, image_caption).
Falls back to featured in-stock products when hero_slides is empty or all invalid.
Admin endpoints follow 1.28: RBAC (cms:read / cms:write), strict validation,
duplicate, soft delete with restore, drag-and-drop reorder, audit log, and cache bump.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.ulid import generate_ulid
from app.core.urls import site_url
from app.integrations.notifications import build_owner_whatsapp_link
from app.models.catalog import Collection, MediaAsset, Product, ProductMedia, ProductVariant
from app.models.cms import HeroSlide
from app.models.user import SiteSetting, User
from app.routers.admin import require_permission
from app.routers.cms import _bump_cache_version
from app.services.audit import record_audit_log

public_hero_slides_router = APIRouter(prefix="/hero-slides", tags=["hero-slides-public"])
admin_hero_slides_router = APIRouter(prefix="/admin/hero-slides", tags=["hero-slides-admin"])

_VALID_STATUSES = {"draft", "published", "archived"}
_VALID_PRICE_SOURCES = {"product", "starting_price"}
_VALID_CTA_SETS = {"full", "view_whatsapp", "view_only"}

SETTING_ENABLED = "hero_slider_enabled"
SETTING_AUTO_ADVANCE = "hero_slider_auto_advance"
SETTING_INTERVAL_MS = "hero_slider_interval_ms"

MAX_PUBLIC_SLIDES = 6
DEFAULT_INTERVAL_MS = 6000


class HeroSlidePayload(BaseModel):
    product_id: int | None = None
    collection_id: int | None = None
    media_asset_id: int | None = None
    title: str | None = Field(default=None, max_length=160)
    short_line: str | None = Field(default=None, max_length=280)
    occasion_label: str | None = Field(default=None, max_length=60)
    eyebrow: str | None = Field(default=None, max_length=120)
    headline: str | None = Field(default=None, max_length=140)
    accent_word: str | None = Field(default=None, max_length=60)
    description: str | None = Field(default=None, max_length=320)
    primary_label: str | None = Field(default=None, max_length=60)
    primary_link: str | None = Field(default=None, max_length=300)
    secondary_label: str | None = Field(default=None, max_length=60)
    secondary_link: str | None = Field(default=None, max_length=300)
    show_quick_add: bool = True
    show_whatsapp: bool = True
    image_caption: str | None = Field(default=None, max_length=160)
    price_source: str = "product"
    cta_set: str = "full"
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    sort_order: int = 0
    is_visible: bool = True
    status: str = "published"


class HeroSlideReorderPayload(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=100)


class HeroSliderSettingsPayload(BaseModel):
    enabled: bool = True
    auto_advance: bool = False
    interval_ms: int = Field(default=DEFAULT_INTERVAL_MS, ge=3000, le=20000)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _is_within_schedule(
    starts_at: datetime | None,
    ends_at: datetime | None,
    now: datetime,
) -> bool:
    s = _as_utc(starts_at)
    e = _as_utc(ends_at)
    if s is not None and now < s:
        return False
    return not (e is not None and now > e)


def _is_safe_link(url: str) -> bool:
    clean = url.strip()
    if not clean:
        return True
    if clean.startswith(("/", "#", "?")):
        return not clean.startswith("//")
    parsed = urlparse(clean)
    return parsed.scheme == "https" and bool(parsed.netloc)


def _accent_in_headline(accent: str, headline: str) -> bool:
    clean_accent = accent.strip()
    if not clean_accent:
        return True
    pattern = re.escape(clean_accent)
    return re.search(rf"(?<!\w){pattern}(?!\w)", headline, re.IGNORECASE) is not None


def _parse_bool(raw: str | None, default: bool) -> bool:
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _load_slider_settings(db: Session) -> dict[str, Any]:
    rows = list(
        db.scalars(
            select(SiteSetting).where(
                SiteSetting.setting_key.in_(
                    [SETTING_ENABLED, SETTING_AUTO_ADVANCE, SETTING_INTERVAL_MS]
                )
            )
        )
    )
    kv = {r.setting_key: r.value_text for r in rows}
    enabled = _parse_bool(kv.get(SETTING_ENABLED), True)
    auto_advance = _parse_bool(kv.get(SETTING_AUTO_ADVANCE), False)
    raw_ms = kv.get(SETTING_INTERVAL_MS, str(DEFAULT_INTERVAL_MS))
    try:
        interval_ms = max(3000, min(20000, int(raw_ms)))
    except (TypeError, ValueError):
        interval_ms = DEFAULT_INTERVAL_MS
    return {
        "enabled": enabled,
        "auto_advance": auto_advance,
        "interval_ms": interval_ms,
    }


def _upsert_setting(db: Session, key: str, value: str, user_id: int | None) -> None:
    row = db.scalar(select(SiteSetting).where(SiteSetting.setting_key == key))
    if row is None:
        db.add(
            SiteSetting(
                setting_key=key,
                value_text=value,
                updated_by_user_id=user_id,
            )
        )
    else:
        row.value_text = value
        row.updated_by_user_id = user_id


def _in_stock_variants(product: Product) -> list[ProductVariant]:
    active = [v for v in product.variants if v.status == "active"]
    available = [v for v in active if v.stock_qty is None or v.stock_qty > 0]
    return sorted(available, key=lambda v: (v.sort_order, v.price_paise, v.id))


def _resolve_media(
    db: Session,
    product: Product,
    explicit_media_id: int | None,
) -> MediaAsset | None:
    if explicit_media_id is not None:
        asset = db.scalar(
            select(MediaAsset).where(
                MediaAsset.id == explicit_media_id,
                MediaAsset.deleted_at.is_(None),
            )
        )
        if asset is not None and (asset.main_storage_key or asset.storage_key or asset.object_key):
            return asset

    if product.primary_media_id is not None:
        asset = db.scalar(
            select(MediaAsset).where(
                MediaAsset.id == product.primary_media_id,
                MediaAsset.deleted_at.is_(None),
            )
        )
        if asset is not None and (asset.main_storage_key or asset.storage_key or asset.object_key):
            return asset

    link = db.scalar(
        select(ProductMedia)
        .where(ProductMedia.product_id == product.id)
        .order_by(ProductMedia.is_primary.desc(), ProductMedia.sort_order.asc())
    )
    if link is not None:
        asset = db.scalar(
            select(MediaAsset).where(
                MediaAsset.id == link.asset_id,
                MediaAsset.deleted_at.is_(None),
            )
        )
        if asset is not None and (asset.main_storage_key or asset.storage_key or asset.object_key):
            return asset
    return None


def _short_chip_label(product: Product) -> str:
    label = product.name.split(" Backdrop")[0].split(" for ")[0].strip()
    if len(label) > 28:
        cut = label[:28].rsplit(" ", 1)[0].rstrip(",.- ")
        label = cut if len(cut) >= 10 else label[:27].rstrip()
    return label or product.occasion.title()


def _clean_opt(val: str | None) -> str | None:
    if val is None:
        return None
    stripped = val.strip()
    return stripped or None


def _serialize_public_slide(
    db: Session,
    *,
    slide_id: str,
    product: Product,
    media: MediaAsset,
    variants: list[ProductVariant],
    title_override: str | None,
    short_line_override: str | None,
    occasion_override: str | None,
    price_source: str,
    cta_set: str,
    eyebrow: str | None = None,
    headline: str | None = None,
    accent_word: str | None = None,
    description: str | None = None,
    primary_label: str | None = None,
    primary_link: str | None = None,
    secondary_label: str | None = None,
    secondary_link: str | None = None,
    show_quick_add: bool = True,
    show_whatsapp: bool = True,
    image_caption: str | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    title = _clean_opt(title_override) or product.name
    short_line = _clean_opt(short_line_override) or product.short_description
    occasion_label = _clean_opt(occasion_override) or _short_chip_label(product)
    min_price = min(v.price_paise for v in variants) if variants else product.starting_price_paise
    canonical_product_url = site_url(f"/product/{product.slug}", settings)
    wa_msg = (
        f"Hello Backdrop Imperia, I would like to ask about {product.name}.\n"
        f"{canonical_product_url}"
    )
    wa_url = build_owner_whatsapp_link(settings, wa_msg, db=db)

    main_key = media.main_storage_key or media.storage_key or media.object_key
    thumb_key = media.thumb_storage_key or main_key

    resolved_headline = _clean_opt(headline) or _clean_opt(title_override) or product.name
    resolved_description = _clean_opt(description)
    resolved_caption = _clean_opt(image_caption) or title

    return {
        "id": slide_id,
        "product_id": product.id,
        "product_slug": product.slug,
        "product_name": product.name,
        "title": title,
        "short_line": short_line,
        "occasion_label": occasion_label,
        "eyebrow": _clean_opt(eyebrow),
        "headline": resolved_headline,
        "accent_word": _clean_opt(accent_word),
        "description": resolved_description,
        "primary_label": _clean_opt(primary_label),
        "primary_link": _clean_opt(primary_link),
        "secondary_label": _clean_opt(secondary_label),
        "secondary_link": _clean_opt(secondary_link),
        "show_quick_add": show_quick_add,
        "show_whatsapp": show_whatsapp,
        "image_caption": resolved_caption,
        "price_source": price_source,
        "price_paise": min_price,
        "cta_set": cta_set,
        "canonical_url": canonical_product_url,
        "whatsapp_url": wa_url,
        "media": {
            "id": media.id,
            "object_key": main_key,
            "thumb_key": thumb_key,
            "alt_text": media.alt_text or product.name,
            "blur_data_url": media.blur_data_url,
            "width": media.width or 960,
            "height": media.height or 1200,
        },
        "variants": [
            {
                "id": v.id,
                "sku": v.sku,
                "size_label": v.size_label,
                "price_paise": v.price_paise,
                "stock_qty": v.stock_qty,
            }
            for v in variants
        ],
    }


def _fetch_featured_fallback(db: Session, limit: int = 4) -> list[dict[str, Any]]:
    products = list(
        db.scalars(
            select(Product)
            .where(
                Product.status == "published",
                Product.deleted_at.is_(None),
            )
            .options(selectinload(Product.variants))
            .order_by(
                Product.is_featured.desc(),
                (Product.slug == "newborn-boho").desc(),
                Product.order_count.desc(),
                Product.id.asc(),
            )
            .limit(30)
        )
    )
    slides: list[dict[str, Any]] = []
    seen_blurs: set[str] = set()
    for product in products:
        variants = _in_stock_variants(product)
        if not variants:
            continue
        media = _resolve_media(db, product, None)
        if media is None:
            continue
        if media.blur_data_url and media.blur_data_url in seen_blurs:
            continue
        if media.blur_data_url:
            seen_blurs.add(media.blur_data_url)

        idx = len(slides)
        min_rupees = round(min(v.price_paise for v in variants) / 100)
        occ_title = (product.occasion or "Featured").strip().title()

        accent_word: str | None
        if idx == 0:
            # Slide 1 matches the original homepage hero copy verbatim (Step 32 B4)
            eyebrow = "Photography backdrops, printed to order"
            headline = "Where every first photo begins."
            accent_word = "begins."
            description = (
                "Washable, wrinkle resistant fabric backdrops for newborn, birthday "
                "and maternity shoots. Hang it, shoot it, wash it, shoot again."
            )
            primary_label = f"Shop backdrops from ₹{min_rupees:,}"
            primary_link = "/shop"
            secondary_label = "Send us your wall size"
            secondary_link = "/custom"
        else:
            short_name = _short_chip_label(product).rstrip(".")
            words = short_name.split()
            headline = short_name
            accent_word = words[-1] if words else None
            eyebrow = f"{occ_title} collection"
            description = (product.short_description or "").strip()[:220] or (
                "Printed on washable, matte, wrinkle resistant fabric in Surat."
            )
            primary_label = "View backdrop"
            primary_link = f"/product/{product.slug}"
            secondary_label = f"Shop {occ_title}"
            secondary_link = f"/collections/{product.occasion.lower()}"

        slides.append(
            _serialize_public_slide(
                db,
                slide_id=f"featured-{product.slug}",
                product=product,
                media=media,
                variants=variants,
                title_override=product.name,
                short_line_override=product.short_description,
                occasion_override=_short_chip_label(product),
                price_source="product",
                cta_set="full",
                eyebrow=eyebrow,
                headline=headline,
                accent_word=accent_word,
                description=description,
                primary_label=primary_label,
                primary_link=primary_link,
                secondary_label=secondary_label,
                secondary_link=secondary_link,
                show_quick_add=True,
                show_whatsapp=True,
                image_caption=product.name,
            )
        )
        if len(slides) >= limit:
            break
    return slides


@public_hero_slides_router.get("")
def get_public_hero_slides(db: Session = Depends(get_db)) -> dict[str, Any]:  # noqa: B008
    cfg = _load_slider_settings(db)
    now = datetime.now(UTC)

    configured = list(
        db.scalars(
            select(HeroSlide)
            .where(
                HeroSlide.status == "published",
                HeroSlide.is_visible.is_(True),
                HeroSlide.deleted_at.is_(None),
            )
            .order_by(HeroSlide.sort_order.asc(), HeroSlide.id.asc())
        )
    )

    valid_slides: list[dict[str, Any]] = []
    for row in configured:
        if not _is_within_schedule(row.starts_at, row.ends_at, now):
            continue
        if row.product_id is None:
            continue
        product = db.scalar(
            select(Product)
            .where(
                Product.id == row.product_id,
                Product.status == "published",
                Product.deleted_at.is_(None),
            )
            .options(selectinload(Product.variants))
        )
        if product is None:
            continue
        variants = _in_stock_variants(product)
        if not variants:
            continue
        media = _resolve_media(db, product, row.media_asset_id)
        if media is None:
            continue
        valid_slides.append(
            _serialize_public_slide(
                db,
                slide_id=row.public_id,
                product=product,
                media=media,
                variants=variants,
                title_override=row.title,
                short_line_override=row.short_line,
                occasion_override=row.occasion_label,
                price_source=row.price_source,
                cta_set=row.cta_set,
                eyebrow=row.eyebrow,
                headline=row.headline,
                accent_word=row.accent_word,
                description=row.description,
                primary_label=row.primary_label,
                primary_link=row.primary_link,
                secondary_label=row.secondary_label,
                secondary_link=row.secondary_link,
                show_quick_add=row.show_quick_add,
                show_whatsapp=row.show_whatsapp,
                image_caption=row.image_caption,
            )
        )
        if len(valid_slides) >= MAX_PUBLIC_SLIDES:
            break

    if configured and valid_slides:
        source = "admin"
        slides = valid_slides
    else:
        source = "featured_fallback"
        slides = _fetch_featured_fallback(db, limit=4)

    return {
        "enabled": cfg["enabled"],
        "auto_advance": cfg["auto_advance"],
        "interval_ms": cfg["interval_ms"],
        "source": source,
        "slides": slides,
    }


def _serialize_admin_slide(db: Session, row: HeroSlide) -> dict[str, Any]:
    product = (
        db.scalar(
            select(Product)
            .where(Product.id == row.product_id)
            .options(selectinload(Product.variants))
        )
        if row.product_id is not None
        else None
    )
    media = (
        _resolve_media(db, product, row.media_asset_id)
        if product is not None
        else (
            db.scalar(select(MediaAsset).where(MediaAsset.id == row.media_asset_id))
            if row.media_asset_id is not None
            else None
        )
    )
    variants = _in_stock_variants(product) if product is not None else []
    min_price = (
        min(v.price_paise for v in variants)
        if variants
        else (product.starting_price_paise if product is not None else None)
    )
    now = datetime.now(UTC)
    issues: list[str] = []
    if row.deleted_at is not None:
        issues.append("deleted")
    elif not row.is_visible:
        issues.append("hidden")
    elif row.status != "published":
        issues.append(row.status)
    elif not _is_within_schedule(row.starts_at, row.ends_at, now):
        issues.append("outside_schedule")
    if product is None:
        issues.append("no_product")
    else:
        if product.deleted_at is not None or product.status != "published":
            issues.append("product_not_published")
        if not variants:
            issues.append("out_of_stock")
    if media is None:
        issues.append("no_photo")

    return {
        "id": row.id,
        "public_id": row.public_id,
        "product_id": row.product_id,
        "product_slug": product.slug if product else None,
        "product_name": product.name if product else None,
        "product_status": product.status if product else None,
        "collection_id": row.collection_id,
        "media_asset_id": row.media_asset_id,
        "thumb_key": (
            (
                media.thumb_storage_key
                or media.main_storage_key
                or media.storage_key
                or media.object_key
            )
            if media
            else None
        ),
        "alt_text": media.alt_text if media else None,
        "title": row.title,
        "short_line": row.short_line,
        "occasion_label": row.occasion_label,
        "eyebrow": row.eyebrow,
        "headline": row.headline,
        "accent_word": row.accent_word,
        "description": row.description,
        "primary_label": row.primary_label,
        "primary_link": row.primary_link,
        "secondary_label": row.secondary_label,
        "secondary_link": row.secondary_link,
        "show_quick_add": row.show_quick_add,
        "show_whatsapp": row.show_whatsapp,
        "image_caption": row.image_caption,
        "price_source": row.price_source,
        "live_price_paise": min_price,
        "in_stock_count": len(variants),
        "cta_set": row.cta_set,
        "starts_at": row.starts_at.isoformat() if row.starts_at else None,
        "ends_at": row.ends_at.isoformat() if row.ends_at else None,
        "sort_order": row.sort_order,
        "is_visible": row.is_visible,
        "status": row.status,
        "is_eligible_live": len(issues) == 0,
        "issues": issues,
        "deleted_at": row.deleted_at.isoformat() if row.deleted_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def _validate_slide_payload(db: Session, payload: HeroSlidePayload) -> None:
    if payload.status not in _VALID_STATUSES:
        raise HTTPException(status_code=422, detail="Invalid slide status.")
    if payload.price_source not in _VALID_PRICE_SOURCES:
        raise HTTPException(status_code=422, detail="Invalid price source.")
    if payload.cta_set not in _VALID_CTA_SETS:
        raise HTTPException(status_code=422, detail="Invalid button set.")
    if payload.primary_link and not _is_safe_link(payload.primary_link):
        raise HTTPException(
            status_code=422,
            detail="Primary link must be an internal path (starting with /) or an https URL.",
        )
    if payload.secondary_link and not _is_safe_link(payload.secondary_link):
        raise HTTPException(
            status_code=422,
            detail="Secondary link must be an internal path (starting with /) or an https URL.",
        )
    if payload.accent_word and payload.accent_word.strip():
        headline_text = (payload.headline or payload.title or "").strip()
        if not headline_text:
            raise HTTPException(
                status_code=422,
                detail="Enter a headline before setting an accent word.",
            )
        if not _accent_in_headline(payload.accent_word, headline_text):
            raise HTTPException(
                status_code=422,
                detail="Accent word must appear as a word inside the headline.",
            )
    start_utc = _as_utc(payload.starts_at)
    end_utc = _as_utc(payload.ends_at)
    if start_utc is not None and end_utc is not None and end_utc < start_utc:
        raise HTTPException(status_code=422, detail="End date must be after start date.")
    if payload.product_id is not None:
        exists = db.scalar(select(Product.id).where(Product.id == payload.product_id))
        if exists is None:
            raise HTTPException(status_code=422, detail="Selected product does not exist.")
    if payload.collection_id is not None:
        exists = db.scalar(select(Collection.id).where(Collection.id == payload.collection_id))
        if exists is None:
            raise HTTPException(status_code=422, detail="Selected collection does not exist.")
    if payload.media_asset_id is not None:
        exists = db.scalar(select(MediaAsset.id).where(MediaAsset.id == payload.media_asset_id))
        if exists is None:
            raise HTTPException(status_code=422, detail="Selected media asset does not exist.")


@admin_hero_slides_router.get("/settings")
def admin_get_hero_slider_settings(
    _user: User = Depends(require_permission("cms:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    return _load_slider_settings(db)


@admin_hero_slides_router.patch("/settings")
def admin_update_hero_slider_settings(
    payload: HeroSliderSettingsPayload,
    request: Request,
    user: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    before = _load_slider_settings(db)
    _upsert_setting(db, SETTING_ENABLED, "true" if payload.enabled else "false", user.id)
    _upsert_setting(
        db, SETTING_AUTO_ADVANCE, "true" if payload.auto_advance else "false", user.id
    )
    _upsert_setting(db, SETTING_INTERVAL_MS, str(payload.interval_ms), user.id)
    after = {
        "enabled": payload.enabled,
        "auto_advance": payload.auto_advance,
        "interval_ms": payload.interval_ms,
    }
    record_audit_log(
        db,
        action="hero_slider.settings.update",
        entity_type="site_setting",
        entity_id="hero_slider",
        actor=user,
        before=before,
        after=after,
        request=request,
    )
    db.commit()
    _bump_cache_version()
    return after


@admin_hero_slides_router.get("")
def admin_list_hero_slides(
    include_deleted: bool = Query(default=False),
    status_filter: str | None = Query(default=None, alias="status"),
    _user: User = Depends(require_permission("cms:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    stmt = select(HeroSlide)
    if not include_deleted:
        stmt = stmt.where(HeroSlide.deleted_at.is_(None))
    if status_filter and status_filter in _VALID_STATUSES:
        stmt = stmt.where(HeroSlide.status == status_filter)
    rows = list(db.scalars(stmt.order_by(HeroSlide.sort_order.asc(), HeroSlide.id.asc())))
    return {
        "settings": _load_slider_settings(db),
        "items": [_serialize_admin_slide(db, r) for r in rows],
    }


@admin_hero_slides_router.post("", status_code=status.HTTP_201_CREATED)
def admin_create_hero_slide(
    payload: HeroSlidePayload,
    request: Request,
    user: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    _validate_slide_payload(db, payload)
    row = HeroSlide(
        public_id=generate_ulid(),
        product_id=payload.product_id,
        collection_id=payload.collection_id,
        media_asset_id=payload.media_asset_id,
        title=_clean_opt(payload.title),
        short_line=_clean_opt(payload.short_line),
        occasion_label=_clean_opt(payload.occasion_label),
        eyebrow=_clean_opt(payload.eyebrow),
        headline=_clean_opt(payload.headline),
        accent_word=_clean_opt(payload.accent_word),
        description=_clean_opt(payload.description),
        primary_label=_clean_opt(payload.primary_label),
        primary_link=_clean_opt(payload.primary_link),
        secondary_label=_clean_opt(payload.secondary_label),
        secondary_link=_clean_opt(payload.secondary_link),
        show_quick_add=payload.show_quick_add,
        show_whatsapp=payload.show_whatsapp,
        image_caption=_clean_opt(payload.image_caption),
        price_source=payload.price_source,
        cta_set=payload.cta_set,
        starts_at=payload.starts_at,
        ends_at=payload.ends_at,
        sort_order=payload.sort_order,
        is_visible=payload.is_visible,
        status=payload.status,
    )
    db.add(row)
    db.flush()
    out = _serialize_admin_slide(db, row)
    record_audit_log(
        db,
        action="hero_slide.create",
        entity_type="hero_slide",
        entity_id=str(row.id),
        actor=user,
        before=None,
        after={
            "product_id": row.product_id,
            "headline": row.headline,
            "occasion_label": row.occasion_label,
            "status": row.status,
        },
        request=request,
    )
    db.commit()
    _bump_cache_version()
    return out


@admin_hero_slides_router.patch("/{slide_id}")
def admin_update_hero_slide(
    slide_id: int,
    payload: HeroSlidePayload,
    request: Request,
    user: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = db.scalar(select(HeroSlide).where(HeroSlide.id == slide_id))
    if row is None:
        raise HTTPException(status_code=404, detail="Hero slide not found.")
    _validate_slide_payload(db, payload)
    before = {
        "product_id": row.product_id,
        "headline": row.headline,
        "occasion_label": row.occasion_label,
        "is_visible": row.is_visible,
        "status": row.status,
        "sort_order": row.sort_order,
    }
    row.product_id = payload.product_id
    row.collection_id = payload.collection_id
    row.media_asset_id = payload.media_asset_id
    row.title = _clean_opt(payload.title)
    row.short_line = _clean_opt(payload.short_line)
    row.occasion_label = _clean_opt(payload.occasion_label)
    row.eyebrow = _clean_opt(payload.eyebrow)
    row.headline = _clean_opt(payload.headline)
    row.accent_word = _clean_opt(payload.accent_word)
    row.description = _clean_opt(payload.description)
    row.primary_label = _clean_opt(payload.primary_label)
    row.primary_link = _clean_opt(payload.primary_link)
    row.secondary_label = _clean_opt(payload.secondary_label)
    row.secondary_link = _clean_opt(payload.secondary_link)
    row.show_quick_add = payload.show_quick_add
    row.show_whatsapp = payload.show_whatsapp
    row.image_caption = _clean_opt(payload.image_caption)
    row.price_source = payload.price_source
    row.cta_set = payload.cta_set
    row.starts_at = payload.starts_at
    row.ends_at = payload.ends_at
    row.sort_order = payload.sort_order
    row.is_visible = payload.is_visible
    row.status = payload.status
    db.flush()
    out = _serialize_admin_slide(db, row)
    record_audit_log(
        db,
        action="hero_slide.update",
        entity_type="hero_slide",
        entity_id=str(row.id),
        actor=user,
        before=before,
        after={
            "product_id": row.product_id,
            "headline": row.headline,
            "occasion_label": row.occasion_label,
            "is_visible": row.is_visible,
            "status": row.status,
            "sort_order": row.sort_order,
        },
        request=request,
    )
    db.commit()
    _bump_cache_version()
    return out


@admin_hero_slides_router.post("/{slide_id}/duplicate", status_code=status.HTTP_201_CREATED)
def admin_duplicate_hero_slide(
    slide_id: int,
    request: Request,
    user: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    src = db.scalar(select(HeroSlide).where(HeroSlide.id == slide_id))
    if src is None:
        raise HTTPException(status_code=404, detail="Hero slide not found.")
    copy = HeroSlide(
        public_id=generate_ulid(),
        product_id=src.product_id,
        collection_id=src.collection_id,
        media_asset_id=src.media_asset_id,
        title=src.title,
        short_line=src.short_line,
        occasion_label=f"{src.occasion_label} (copy)"[:60] if src.occasion_label else None,
        eyebrow=src.eyebrow,
        headline=src.headline,
        accent_word=src.accent_word,
        description=src.description,
        primary_label=src.primary_label,
        primary_link=src.primary_link,
        secondary_label=src.secondary_label,
        secondary_link=src.secondary_link,
        show_quick_add=src.show_quick_add,
        show_whatsapp=src.show_whatsapp,
        image_caption=src.image_caption,
        price_source=src.price_source,
        cta_set=src.cta_set,
        starts_at=src.starts_at,
        ends_at=src.ends_at,
        sort_order=src.sort_order + 1,
        is_visible=False,
        status="draft",
    )
    db.add(copy)
    db.flush()
    out = _serialize_admin_slide(db, copy)
    record_audit_log(
        db,
        action="hero_slide.duplicate",
        entity_type="hero_slide",
        entity_id=str(copy.id),
        actor=user,
        before={"source_id": src.id},
        after={"new_id": copy.id, "status": copy.status},
        request=request,
    )
    db.commit()
    _bump_cache_version()
    return out


@admin_hero_slides_router.post("/reorder")
def admin_reorder_hero_slides(
    payload: HeroSlideReorderPayload,
    request: Request,
    user: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    rows = {r.id: r for r in db.scalars(select(HeroSlide).where(HeroSlide.id.in_(payload.ids)))}
    for idx, slide_id in enumerate(payload.ids):
        if slide_id in rows:
            rows[slide_id].sort_order = idx
    record_audit_log(
        db,
        action="hero_slide.reorder",
        entity_type="hero_slide",
        entity_id="batch",
        actor=user,
        before=None,
        after={"ids": payload.ids},
        request=request,
    )
    db.commit()
    _bump_cache_version()
    return {"ok": True, "order": payload.ids}


@admin_hero_slides_router.delete("/{slide_id}")
def admin_delete_hero_slide(
    slide_id: int,
    request: Request,
    user: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = db.scalar(select(HeroSlide).where(HeroSlide.id == slide_id))
    if row is None:
        raise HTTPException(status_code=404, detail="Hero slide not found.")
    row.deleted_at = datetime.now(UTC)
    row.is_visible = False
    record_audit_log(
        db,
        action="hero_slide.soft_delete",
        entity_type="hero_slide",
        entity_id=str(row.id),
        actor=user,
        before={"deleted_at": None},
        after={"deleted_at": row.deleted_at.isoformat()},
        request=request,
    )
    db.commit()
    _bump_cache_version()
    return {"ok": True, "id": row.id}


@admin_hero_slides_router.post("/{slide_id}/restore")
def admin_restore_hero_slide(
    slide_id: int,
    request: Request,
    user: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = db.scalar(select(HeroSlide).where(HeroSlide.id == slide_id))
    if row is None:
        raise HTTPException(status_code=404, detail="Hero slide not found.")
    row.deleted_at = None
    record_audit_log(
        db,
        action="hero_slide.restore",
        entity_type="hero_slide",
        entity_id=str(row.id),
        actor=user,
        before={"deleted_at": "set"},
        after={"deleted_at": None},
        request=request,
    )
    db.commit()
    _bump_cache_version()
    return _serialize_admin_slide(db, row)
