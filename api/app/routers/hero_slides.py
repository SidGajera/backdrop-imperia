"""Step 31 Hero Slider API (PROMPT.md 1.28, 1.30).

Public endpoint returns only valid, published, in-stock slides with primary photos
and live pricing/variants. Falls back to featured in-stock products with photos
when the hero_slides table is empty or has no valid entries.
Admin endpoints follow 1.28: RBAC (cms:read / cms:write), validation, soft delete
with restore, drag-and-drop reorder, audit log, and cache version bump.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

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
    # stock_qty is None means made-to-order (always in stock); otherwise must be > 0.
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
) -> dict[str, Any]:
    settings = get_settings()
    title = (title_override or "").strip() or product.name
    short_line = (short_line_override or "").strip() or product.short_description
    occasion_label = (occasion_override or "").strip() or product.name
    min_price = min(v.price_paise for v in variants) if variants else product.starting_price_paise
    canonical_product_url = site_url(f"/product/{product.slug}", settings)
    wa_msg = (
        f"Hello Backdrop Imperia, I would like to ask about {product.name}.\n"
        f"{canonical_product_url}"
    )
    wa_url = build_owner_whatsapp_link(settings, wa_msg, db=db)

    main_key = media.main_storage_key or media.storage_key or media.object_key
    thumb_key = media.thumb_storage_key or main_key

    return {
        "id": slide_id,
        "product_id": product.id,
        "product_slug": product.slug,
        "product_name": product.name,
        "title": title,
        "short_line": short_line,
        "occasion_label": occasion_label,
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


def _short_chip_label(product: Product) -> str:
    label = product.name.split(" Backdrop")[0].split(" for ")[0].strip()
    if len(label) > 28:
        label = label[:27].rstrip() + "..."
    return label or product.occasion.title()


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
        # Avoid duplicate visual artwork in the default featured set
        if media.blur_data_url and media.blur_data_url in seen_blurs:
            continue
        if media.blur_data_url:
            seen_blurs.add(media.blur_data_url)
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
            )
        )
        if len(valid_slides) >= MAX_PUBLIC_SLIDES:
            break

    if configured and valid_slides:
        source = "admin"
        slides = valid_slides
    elif configured and not valid_slides:
        source = "featured_fallback"
        slides = _fetch_featured_fallback(db, limit=4)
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
    min_price = min(v.price_paise for v in variants) if variants else (
        product.starting_price_paise if product is not None else None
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
        title=payload.title.strip() if payload.title else None,
        short_line=payload.short_line.strip() if payload.short_line else None,
        occasion_label=payload.occasion_label.strip() if payload.occasion_label else None,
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
        "occasion_label": row.occasion_label,
        "is_visible": row.is_visible,
        "status": row.status,
        "sort_order": row.sort_order,
    }
    row.product_id = payload.product_id
    row.collection_id = payload.collection_id
    row.media_asset_id = payload.media_asset_id
    row.title = payload.title.strip() if payload.title else None
    row.short_line = payload.short_line.strip() if payload.short_line else None
    row.occasion_label = payload.occasion_label.strip() if payload.occasion_label else None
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
