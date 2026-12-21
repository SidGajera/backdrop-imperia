"""Step 30 CMS API: public cached reads and RBAC-protected admin content management."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.models.cms import (
    CmsBanner,
    CmsFaq,
    CmsFeatureFlag,
    CmsGuide,
    CmsHomepageSection,
    CmsMenu,
    CmsMenuItem,
    CmsMessageTemplate,
    CmsPage,
    CmsPageVersion,
    CmsTestimonial,
    CmsTrustStat,
)
from app.models.user import User
from app.routers.admin import require_permission
from app.routers.admin_ops import _load_settings_dict
from app.services.audit import record_audit_log

public_cms_router = APIRouter(prefix="/content", tags=["cms-public"])
admin_cms_router = APIRouter(prefix="/admin/cms", tags=["cms-admin"])

_CMS_VERSION_COUNTER = 1


def _bump_cache_version() -> int:
    global _CMS_VERSION_COUNTER
    _CMS_VERSION_COUNTER += 1
    return _CMS_VERSION_COUNTER


# -------------------- Pydantic Schemas --------------------


class MenuItemPayload(BaseModel):
    menu_id: int | None = None
    label: str = Field(min_length=1, max_length=120)
    href: str = Field(min_length=1, max_length=300)
    open_new_tab: bool = False
    sort_order: int = 0
    is_visible: bool = True
    status: str = "published"


class PagePayload(BaseModel):
    slug: str | None = Field(default=None, max_length=120)
    title: str = Field(min_length=1, max_length=200)
    eyebrow: str | None = Field(default=None, max_length=120)
    body_text: str = ""
    payload_json: dict[str, Any] | None = None
    seo_title: str | None = Field(default=None, max_length=200)
    seo_description: str | None = Field(default=None, max_length=320)
    status: str = "published"


class HomepageSectionPayload(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    sort_order: int = 0
    is_visible: bool = True
    status: str = "published"
    payload_json: dict[str, Any] | None = None


class BannerPayload(BaseModel):
    placement: str = "promo_bar"
    title: str = Field(min_length=1, max_length=200)
    body_text: str = ""
    link_url: str | None = Field(default=None, max_length=300)
    media_asset_id: int | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    sort_order: int = 0
    status: str = "published"


class FaqPayload(BaseModel):
    group_name: str = Field(default="General", min_length=1, max_length=80)
    question: str = Field(min_length=3, max_length=300)
    answer: str = Field(min_length=2)
    show_on_home: bool = False
    sort_order: int = 0
    status: str = "published"


class GuidePayload(BaseModel):
    slug: str = Field(min_length=2, max_length=160)
    title: str = Field(min_length=2, max_length=240)
    description: str = Field(default="", max_length=400)
    reading_minutes: int = Field(default=3, ge=1, le=60)
    sections_json: list[dict[str, Any]] = Field(default_factory=list)
    seo_title: str | None = Field(default=None, max_length=200)
    seo_description: str | None = Field(default=None, max_length=320)
    status: str = "published"


class TrustStatPayload(BaseModel):
    stat_key: str | None = Field(default=None, max_length=64)
    value_text: str = Field(min_length=1, max_length=40)
    label: str = Field(min_length=1, max_length=160)
    icon_name: str = Field(default="fifteen-years", max_length=64)
    last_verified_at: datetime | None = None
    sort_order: int = 0
    is_visible: bool = True
    status: str = "published"


class TestimonialPayload(BaseModel):
    author_name: str = Field(min_length=1, max_length=120)
    role_or_city: str | None = Field(default=None, max_length=120)
    quote: str = Field(min_length=3)
    rating: int = Field(default=5, ge=1, le=5)
    is_verified: bool = False
    sort_order: int = 0
    status: str = "draft"


class MessageTemplatePayload(BaseModel):
    channel: str = "whatsapp"
    subject: str | None = Field(default=None, max_length=200)
    body_template: str = Field(min_length=1)
    variables_help: str | None = Field(default=None, max_length=300)
    status: str = "published"


class FeatureFlagPayload(BaseModel):
    label: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=320)
    is_enabled: bool = False
    config_json: dict[str, Any] | None = None
    status: str = "published"


class ReorderPayload(BaseModel):
    ordered_ids: list[int]


# -------------------- Serializers --------------------


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


def _ser_faq(r: CmsFaq) -> dict[str, Any]:
    return {
        "id": r.id,
        "group_name": r.group_name,
        "question": r.question,
        "answer": r.answer,
        "show_on_home": r.show_on_home,
        "sort_order": r.sort_order,
        "status": r.status,
        "deleted_at": _iso(r.deleted_at),
        "updated_at": _iso(r.updated_at),
    }


def _ser_guide(r: CmsGuide) -> dict[str, Any]:
    return {
        "id": r.id,
        "slug": r.slug,
        "title": r.title,
        "description": r.description,
        "reading_minutes": r.reading_minutes,
        "sections_json": r.sections_json,
        "seo_title": r.seo_title,
        "seo_description": r.seo_description,
        "published_at": _iso(r.published_at),
        "status": r.status,
        "deleted_at": _iso(r.deleted_at),
        "updated_at": _iso(r.updated_at),
    }


def _ser_page(r: CmsPage) -> dict[str, Any]:
    return {
        "id": r.id,
        "slug": r.slug,
        "title": r.title,
        "eyebrow": r.eyebrow,
        "body_text": r.body_text,
        "payload_json": r.payload_json,
        "seo_title": r.seo_title,
        "seo_description": r.seo_description,
        "status": r.status,
        "published_at": _iso(r.published_at),
        "deleted_at": _iso(r.deleted_at),
        "updated_at": _iso(r.updated_at),
    }


def _ser_trust(r: CmsTrustStat) -> dict[str, Any]:
    return {
        "id": r.id,
        "stat_key": r.stat_key,
        "value_text": r.value_text,
        "label": r.label,
        "icon_name": r.icon_name,
        "last_verified_at": _iso(r.last_verified_at),
        "sort_order": r.sort_order,
        "is_visible": r.is_visible,
        "status": r.status,
        "deleted_at": _iso(r.deleted_at),
    }


def _ser_banner(r: CmsBanner) -> dict[str, Any]:
    return {
        "id": r.id,
        "placement": r.placement,
        "title": r.title,
        "body_text": r.body_text,
        "link_url": r.link_url,
        "media_asset_id": r.media_asset_id,
        "starts_at": _iso(r.starts_at),
        "ends_at": _iso(r.ends_at),
        "sort_order": r.sort_order,
        "status": r.status,
        "deleted_at": _iso(r.deleted_at),
    }


def _ser_section(r: CmsHomepageSection) -> dict[str, Any]:
    return {
        "id": r.id,
        "section_key": r.section_key,
        "section_type": r.section_type,
        "title": r.title,
        "sort_order": r.sort_order,
        "is_visible": r.is_visible,
        "status": r.status,
        "payload_json": r.payload_json or {},
        "deleted_at": _iso(r.deleted_at),
    }


# -------------------- Public Endpoints --------------------


@public_cms_router.get("/bundle")
def public_content_bundle(db: Session = Depends(get_db)) -> dict[str, Any]:  # noqa: B008
    now = datetime.now(UTC)
    menus = db.scalars(
        select(CmsMenu)
        .options(selectinload(CmsMenu.items))
        .where(CmsMenu.deleted_at.is_(None), CmsMenu.status == "published")
    ).all()
    menu_map: dict[str, list[dict[str, Any]]] = {}
    for m in menus:
        menu_map[m.code] = [
            {
                "id": it.id,
                "label": it.label,
                "href": it.href,
                "open_new_tab": it.open_new_tab,
            }
            for it in m.items
            if it.deleted_at is None and it.is_visible and it.status == "published"
        ]

    trust_stats = [
        _ser_trust(r)
        for r in db.scalars(
            select(CmsTrustStat)
            .where(
                CmsTrustStat.deleted_at.is_(None),
                CmsTrustStat.is_visible.is_(True),
                CmsTrustStat.status == "published",
            )
            .order_by(CmsTrustStat.sort_order.asc(), CmsTrustStat.id.asc())
        ).all()
    ]

    banners = [
        _ser_banner(r)
        for r in db.scalars(
            select(CmsBanner)
            .where(CmsBanner.deleted_at.is_(None), CmsBanner.status == "published")
            .order_by(CmsBanner.sort_order.asc(), CmsBanner.id.asc())
        ).all()
        if (r.starts_at is None or r.starts_at.replace(tzinfo=UTC) <= now)
        and (r.ends_at is None or r.ends_at.replace(tzinfo=UTC) >= now)
    ]

    flags = {
        r.flag_key: r.is_enabled
        for r in db.scalars(
            select(CmsFeatureFlag).where(CmsFeatureFlag.deleted_at.is_(None))
        ).all()
    }

    home_faqs = [
        _ser_faq(r)
        for r in db.scalars(
            select(CmsFaq)
            .where(
                CmsFaq.deleted_at.is_(None),
                CmsFaq.status == "published",
                CmsFaq.show_on_home.is_(True),
            )
            .order_by(CmsFaq.sort_order.asc(), CmsFaq.id.asc())
        ).all()
    ]

    templates = {
        r.template_key: r.body_template
        for r in db.scalars(
            select(CmsMessageTemplate).where(
                CmsMessageTemplate.deleted_at.is_(None),
                CmsMessageTemplate.status == "published",
            )
        ).all()
    }

    return {
        "cache_version": _CMS_VERSION_COUNTER,
        "menus": menu_map,
        "trust_stats": trust_stats,
        "banners": banners,
        "feature_flags": flags,
        "home_faqs": home_faqs,
        "templates": templates,
        "settings": _load_settings_dict(db),
    }


@public_cms_router.get("/homepage")
def public_homepage_sections(db: Session = Depends(get_db)) -> list[dict[str, Any]]:  # noqa: B008
    rows = db.scalars(
        select(CmsHomepageSection)
        .where(
            CmsHomepageSection.deleted_at.is_(None),
            CmsHomepageSection.is_visible.is_(True),
            CmsHomepageSection.status == "published",
        )
        .order_by(CmsHomepageSection.sort_order.asc(), CmsHomepageSection.id.asc())
    ).all()
    return [_ser_section(r) for r in rows]


@public_cms_router.get("/faqs")
def public_faqs(db: Session = Depends(get_db)) -> list[dict[str, Any]]:  # noqa: B008
    rows = db.scalars(
        select(CmsFaq)
        .where(CmsFaq.deleted_at.is_(None), CmsFaq.status == "published")
        .order_by(CmsFaq.group_name.asc(), CmsFaq.sort_order.asc(), CmsFaq.id.asc())
    ).all()
    return [_ser_faq(r) for r in rows]


@public_cms_router.get("/guides")
def public_guides(db: Session = Depends(get_db)) -> list[dict[str, Any]]:  # noqa: B008
    rows = db.scalars(
        select(CmsGuide)
        .where(CmsGuide.deleted_at.is_(None), CmsGuide.status == "published")
        .order_by(CmsGuide.published_at.desc(), CmsGuide.id.asc())
    ).all()
    return [_ser_guide(r) for r in rows]


@public_cms_router.get("/guides/{slug}")
def public_guide_detail(
    slug: str,
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = db.scalar(
        select(CmsGuide).where(
            CmsGuide.slug == slug,
            CmsGuide.deleted_at.is_(None),
            CmsGuide.status == "published",
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Guide not found.")
    return _ser_guide(row)


@public_cms_router.get("/pages/{slug}")
def public_page_detail(
    slug: str,
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = db.scalar(
        select(CmsPage).where(
            CmsPage.slug == slug,
            CmsPage.deleted_at.is_(None),
            CmsPage.status == "published",
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page not found.")
    return _ser_page(row)


# -------------------- Admin Menus --------------------


@admin_cms_router.get("/menus")
def admin_list_menus(
    include_deleted: bool = Query(default=False),
    _: User = Depends(require_permission("cms:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    menus = db.scalars(select(CmsMenu).options(selectinload(CmsMenu.items))).all()
    out: list[dict[str, Any]] = []
    for m in menus:
        items = [
            {
                "id": it.id,
                "menu_id": it.menu_id,
                "label": it.label,
                "href": it.href,
                "open_new_tab": it.open_new_tab,
                "sort_order": it.sort_order,
                "is_visible": it.is_visible,
                "status": it.status,
                "deleted_at": _iso(it.deleted_at),
            }
            for it in m.items
            if include_deleted or it.deleted_at is None
        ]
        out.append({"id": m.id, "code": m.code, "title": m.title, "items": items})
    return out


@admin_cms_router.post("/menu-items", status_code=status.HTTP_201_CREATED)
def admin_create_menu_item(
    payload: MenuItemPayload,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    if not payload.menu_id:
        raise HTTPException(status_code=422, detail="menu_id is required.")
    it = CmsMenuItem(
        menu_id=payload.menu_id,
        label=payload.label.strip(),
        href=payload.href.strip(),
        open_new_tab=payload.open_new_tab,
        sort_order=payload.sort_order,
        is_visible=payload.is_visible,
        status=payload.status,
    )
    db.add(it)
    db.commit()
    db.refresh(it)
    _bump_cache_version()
    record_audit_log(
        db, actor, "create", "cms_menu_item", it.id, after={"label": it.label}, request=request
    )
    return {"id": it.id, "label": it.label, "href": it.href}


@admin_cms_router.patch("/menu-items/{item_id}")
def admin_update_menu_item(
    item_id: int,
    payload: MenuItemPayload,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    it = db.get(CmsMenuItem, item_id)
    if it is None:
        raise HTTPException(status_code=404, detail="Menu item not found.")
    before = {"label": it.label, "href": it.href, "sort_order": it.sort_order}
    it.label = payload.label.strip()
    it.href = payload.href.strip()
    it.open_new_tab = payload.open_new_tab
    it.sort_order = payload.sort_order
    it.is_visible = payload.is_visible
    it.status = payload.status
    db.commit()
    _bump_cache_version()
    record_audit_log(
        db,
        actor,
        "update",
        "cms_menu_item",
        it.id,
        before=before,
        after={"label": it.label, "href": it.href, "sort_order": it.sort_order},
        request=request,
    )
    return {"id": it.id, "label": it.label, "href": it.href}


@admin_cms_router.delete("/menu-items/{item_id}")
def admin_delete_menu_item(
    item_id: int,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    it = db.get(CmsMenuItem, item_id)
    if it is None:
        raise HTTPException(status_code=404, detail="Menu item not found.")
    it.deleted_at = datetime.now(UTC)
    db.commit()
    _bump_cache_version()
    record_audit_log(db, actor, "soft_delete", "cms_menu_item", it.id, request=request)
    return {"status": "deleted"}


@admin_cms_router.post("/menu-items/{item_id}/restore")
def admin_restore_menu_item(
    item_id: int,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    it = db.get(CmsMenuItem, item_id)
    if it is None:
        raise HTTPException(status_code=404, detail="Menu item not found.")
    it.deleted_at = None
    db.commit()
    _bump_cache_version()
    record_audit_log(db, actor, "restore", "cms_menu_item", it.id, request=request)
    return {"status": "restored"}


# -------------------- Admin Pages (+ Versioning & Restore) --------------------


@admin_cms_router.get("/pages")
def admin_list_pages(
    include_deleted: bool = Query(default=False),
    _: User = Depends(require_permission("cms:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    stmt = select(CmsPage).order_by(CmsPage.slug.asc())
    if not include_deleted:
        stmt = stmt.where(CmsPage.deleted_at.is_(None))
    return [_ser_page(r) for r in db.scalars(stmt).all()]


@admin_cms_router.patch("/pages/{page_id}")
def admin_update_page(
    page_id: int,
    payload: PagePayload,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    pg = db.get(CmsPage, page_id)
    if pg is None:
        raise HTTPException(status_code=404, detail="Page not found.")
    before = {"title": pg.title, "status": pg.status}
    pg.title = payload.title.strip()
    pg.eyebrow = payload.eyebrow
    pg.body_text = payload.body_text
    if payload.payload_json is not None:
        pg.payload_json = payload.payload_json
    pg.seo_title = payload.seo_title
    pg.seo_description = payload.seo_description
    pg.status = payload.status
    if payload.status == "published" and pg.published_at is None:
        pg.published_at = datetime.now(UTC)
    max_ver = int(
        db.scalar(
            select(func.max(CmsPageVersion.version_number)).where(
                CmsPageVersion.page_id == pg.id
            )
        )
        or 0
    )
    db.add(
        CmsPageVersion(
            page_id=pg.id,
            version_number=max_ver + 1,
            title=pg.title,
            eyebrow=pg.eyebrow,
            body_text=pg.body_text,
            payload_json=pg.payload_json,
            seo_title=pg.seo_title,
            seo_description=pg.seo_description,
            editor_user_id=actor.id,
        )
    )
    db.commit()
    db.refresh(pg)
    _bump_cache_version()
    record_audit_log(
        db,
        actor,
        "update",
        "cms_page",
        pg.id,
        before=before,
        after={"title": pg.title, "version": max_ver + 1},
        request=request,
    )
    return _ser_page(pg)


@admin_cms_router.get("/pages/{page_id}/versions")
def admin_list_page_versions(
    page_id: int,
    _: User = Depends(require_permission("cms:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(CmsPageVersion)
        .where(CmsPageVersion.page_id == page_id)
        .order_by(CmsPageVersion.version_number.desc())
    ).all()
    return [
        {
            "id": v.id,
            "version_number": v.version_number,
            "title": v.title,
            "eyebrow": v.eyebrow,
            "body_text": v.body_text,
            "seo_title": v.seo_title,
            "created_at": _iso(v.created_at),
        }
        for v in rows
    ]


@admin_cms_router.post("/pages/{page_id}/versions/{version_id}/restore")
def admin_restore_page_version(
    page_id: int,
    version_id: int,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    pg = db.get(CmsPage, page_id)
    ver = db.get(CmsPageVersion, version_id)
    if pg is None or ver is None or ver.page_id != page_id:
        raise HTTPException(status_code=404, detail="Page version not found.")
    pg.title = ver.title
    pg.eyebrow = ver.eyebrow
    pg.body_text = ver.body_text
    pg.payload_json = ver.payload_json
    pg.seo_title = ver.seo_title
    pg.seo_description = ver.seo_description
    db.commit()
    db.refresh(pg)
    _bump_cache_version()
    record_audit_log(
        db,
        actor,
        "restore_version",
        "cms_page",
        pg.id,
        after={"restored_version": ver.version_number},
        request=request,
    )
    return _ser_page(pg)


# -------------------- Admin Homepage Sections --------------------


@admin_cms_router.get("/homepage-sections")
def admin_list_homepage_sections(
    _: User = Depends(require_permission("cms:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(CmsHomepageSection)
        .where(CmsHomepageSection.deleted_at.is_(None))
        .order_by(CmsHomepageSection.sort_order.asc(), CmsHomepageSection.id.asc())
    ).all()
    return [_ser_section(r) for r in rows]


@admin_cms_router.patch("/homepage-sections/{section_id}")
def admin_update_homepage_section(
    section_id: int,
    payload: HomepageSectionPayload,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    sec = db.get(CmsHomepageSection, section_id)
    if sec is None:
        raise HTTPException(status_code=404, detail="Section not found.")
    sec.title = payload.title.strip()
    sec.sort_order = payload.sort_order
    sec.is_visible = payload.is_visible
    sec.status = payload.status
    if payload.payload_json is not None:
        sec.payload_json = payload.payload_json
    db.commit()
    db.refresh(sec)
    _bump_cache_version()
    record_audit_log(
        db,
        actor,
        "update",
        "cms_homepage_section",
        sec.id,
        after={"title": sec.title, "is_visible": sec.is_visible},
        request=request,
    )
    return _ser_section(sec)


@admin_cms_router.post("/homepage-sections/reorder")
def admin_reorder_homepage_sections(
    payload: ReorderPayload,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    for idx, sid in enumerate(payload.ordered_ids):
        sec = db.get(CmsHomepageSection, sid)
        if sec is not None:
            sec.sort_order = idx
    db.commit()
    _bump_cache_version()
    record_audit_log(
        db, actor, "reorder", "cms_homepage_section", "batch", request=request
    )
    return {"status": "reordered"}


# -------------------- Admin Banners --------------------


@admin_cms_router.get("/banners")
def admin_list_banners(
    include_deleted: bool = Query(default=False),
    _: User = Depends(require_permission("cms:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    stmt = select(CmsBanner).order_by(CmsBanner.sort_order.asc(), CmsBanner.id.asc())
    if not include_deleted:
        stmt = stmt.where(CmsBanner.deleted_at.is_(None))
    return [_ser_banner(r) for r in db.scalars(stmt).all()]


@admin_cms_router.post("/banners", status_code=status.HTTP_201_CREATED)
def admin_create_banner(
    payload: BannerPayload,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = CmsBanner(**payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    _bump_cache_version()
    record_audit_log(db, actor, "create", "cms_banner", row.id, request=request)
    return _ser_banner(row)


@admin_cms_router.patch("/banners/{banner_id}")
def admin_update_banner(
    banner_id: int,
    payload: BannerPayload,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = db.get(CmsBanner, banner_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Banner not found.")
    for k, v in payload.model_dump().items():
        setattr(row, k, v)
    db.commit()
    db.refresh(row)
    _bump_cache_version()
    record_audit_log(db, actor, "update", "cms_banner", row.id, request=request)
    return _ser_banner(row)


@admin_cms_router.delete("/banners/{banner_id}")
def admin_delete_banner(
    banner_id: int,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    row = db.get(CmsBanner, banner_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Banner not found.")
    row.deleted_at = datetime.now(UTC)
    db.commit()
    _bump_cache_version()
    record_audit_log(db, actor, "soft_delete", "cms_banner", row.id, request=request)
    return {"status": "deleted"}


# -------------------- Admin FAQs --------------------


@admin_cms_router.get("/faqs")
def admin_list_faqs(
    include_deleted: bool = Query(default=False),
    _: User = Depends(require_permission("cms:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    stmt = select(CmsFaq).order_by(CmsFaq.group_name.asc(), CmsFaq.sort_order.asc())
    if not include_deleted:
        stmt = stmt.where(CmsFaq.deleted_at.is_(None))
    return [_ser_faq(r) for r in db.scalars(stmt).all()]


@admin_cms_router.post("/faqs", status_code=status.HTTP_201_CREATED)
def admin_create_faq(
    payload: FaqPayload,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = CmsFaq(**payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    _bump_cache_version()
    record_audit_log(db, actor, "create", "cms_faq", row.id, request=request)
    return _ser_faq(row)


@admin_cms_router.patch("/faqs/{faq_id}")
def admin_update_faq(
    faq_id: int,
    payload: FaqPayload,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = db.get(CmsFaq, faq_id)
    if row is None:
        raise HTTPException(status_code=404, detail="FAQ not found.")
    for k, v in payload.model_dump().items():
        setattr(row, k, v)
    db.commit()
    db.refresh(row)
    _bump_cache_version()
    record_audit_log(db, actor, "update", "cms_faq", row.id, request=request)
    return _ser_faq(row)


@admin_cms_router.delete("/faqs/{faq_id}")
def admin_delete_faq(
    faq_id: int,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    row = db.get(CmsFaq, faq_id)
    if row is None:
        raise HTTPException(status_code=404, detail="FAQ not found.")
    row.deleted_at = datetime.now(UTC)
    db.commit()
    _bump_cache_version()
    record_audit_log(db, actor, "soft_delete", "cms_faq", row.id, request=request)
    return {"status": "deleted"}


@admin_cms_router.post("/faqs/{faq_id}/restore")
def admin_restore_faq(
    faq_id: int,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    row = db.get(CmsFaq, faq_id)
    if row is None:
        raise HTTPException(status_code=404, detail="FAQ not found.")
    row.deleted_at = None
    db.commit()
    _bump_cache_version()
    record_audit_log(db, actor, "restore", "cms_faq", row.id, request=request)
    return {"status": "restored"}


# -------------------- Admin Guides --------------------


@admin_cms_router.get("/guides")
def admin_list_guides(
    include_deleted: bool = Query(default=False),
    _: User = Depends(require_permission("cms:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    stmt = select(CmsGuide).order_by(CmsGuide.id.asc())
    if not include_deleted:
        stmt = stmt.where(CmsGuide.deleted_at.is_(None))
    return [_ser_guide(r) for r in db.scalars(stmt).all()]


@admin_cms_router.post("/guides", status_code=status.HTTP_201_CREATED)
def admin_create_guide(
    payload: GuidePayload,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = CmsGuide(**payload.model_dump(), published_at=datetime.now(UTC))
    db.add(row)
    db.commit()
    db.refresh(row)
    _bump_cache_version()
    record_audit_log(db, actor, "create", "cms_guide", row.id, request=request)
    return _ser_guide(row)


@admin_cms_router.patch("/guides/{guide_id}")
def admin_update_guide(
    guide_id: int,
    payload: GuidePayload,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = db.get(CmsGuide, guide_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Guide not found.")
    for k, v in payload.model_dump().items():
        setattr(row, k, v)
    db.commit()
    db.refresh(row)
    _bump_cache_version()
    record_audit_log(db, actor, "update", "cms_guide", row.id, request=request)
    return _ser_guide(row)


@admin_cms_router.delete("/guides/{guide_id}")
def admin_delete_guide(
    guide_id: int,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, str]:
    row = db.get(CmsGuide, guide_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Guide not found.")
    row.deleted_at = datetime.now(UTC)
    db.commit()
    _bump_cache_version()
    record_audit_log(db, actor, "soft_delete", "cms_guide", row.id, request=request)
    return {"status": "deleted"}


# -------------------- Admin Trust Stats --------------------


@admin_cms_router.get("/trust-stats")
def admin_list_trust_stats(
    _: User = Depends(require_permission("cms:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(CmsTrustStat)
        .where(CmsTrustStat.deleted_at.is_(None))
        .order_by(CmsTrustStat.sort_order.asc(), CmsTrustStat.id.asc())
    ).all()
    return [_ser_trust(r) for r in rows]


@admin_cms_router.patch("/trust-stats/{stat_id}")
def admin_update_trust_stat(
    stat_id: int,
    payload: TrustStatPayload,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = db.get(CmsTrustStat, stat_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Trust stat not found.")
    row.value_text = payload.value_text.strip()
    row.label = payload.label.strip()
    row.icon_name = payload.icon_name
    row.last_verified_at = payload.last_verified_at or datetime.now(UTC)
    row.sort_order = payload.sort_order
    row.is_visible = payload.is_visible
    row.status = payload.status
    db.commit()
    db.refresh(row)
    _bump_cache_version()
    record_audit_log(db, actor, "update", "cms_trust_stat", row.id, request=request)
    return _ser_trust(row)


# -------------------- Admin Testimonials --------------------


@admin_cms_router.get("/testimonials")
def admin_list_testimonials(
    _: User = Depends(require_permission("cms:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(CmsTestimonial)
        .where(CmsTestimonial.deleted_at.is_(None))
        .order_by(CmsTestimonial.sort_order.asc(), CmsTestimonial.id.asc())
    ).all()
    return [
        {
            "id": r.id,
            "author_name": r.author_name,
            "role_or_city": r.role_or_city,
            "quote": r.quote,
            "rating": r.rating,
            "is_verified": r.is_verified,
            "status": r.status,
        }
        for r in rows
    ]


@admin_cms_router.post("/testimonials", status_code=status.HTTP_201_CREATED)
def admin_create_testimonial(
    payload: TestimonialPayload,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = CmsTestimonial(**payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    _bump_cache_version()
    record_audit_log(db, actor, "create", "cms_testimonial", row.id, request=request)
    return {"id": row.id, "author_name": row.author_name, "status": row.status}


# -------------------- Admin Message Templates --------------------


@admin_cms_router.get("/message-templates")
def admin_list_templates(
    _: User = Depends(require_permission("cms:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(CmsMessageTemplate)
        .where(CmsMessageTemplate.deleted_at.is_(None))
        .order_by(CmsMessageTemplate.template_key.asc())
    ).all()
    return [
        {
            "id": r.id,
            "template_key": r.template_key,
            "channel": r.channel,
            "subject": r.subject,
            "body_template": r.body_template,
            "variables_help": r.variables_help,
            "status": r.status,
        }
        for r in rows
    ]


@admin_cms_router.patch("/message-templates/{tpl_id}")
def admin_update_template(
    tpl_id: int,
    payload: MessageTemplatePayload,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = db.get(CmsMessageTemplate, tpl_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Template not found.")
    row.channel = payload.channel
    row.subject = payload.subject
    row.body_template = payload.body_template
    row.variables_help = payload.variables_help
    row.status = payload.status
    db.commit()
    _bump_cache_version()
    record_audit_log(db, actor, "update", "cms_message_template", row.id, request=request)
    return {"id": row.id, "template_key": row.template_key}


# -------------------- Admin Feature Flags --------------------


@admin_cms_router.get("/feature-flags")
def admin_list_feature_flags(
    _: User = Depends(require_permission("cms:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(CmsFeatureFlag)
        .where(CmsFeatureFlag.deleted_at.is_(None))
        .order_by(CmsFeatureFlag.flag_key.asc())
    ).all()
    return [
        {
            "id": r.id,
            "flag_key": r.flag_key,
            "label": r.label,
            "description": r.description,
            "is_enabled": r.is_enabled,
            "config_json": r.config_json,
            "status": r.status,
        }
        for r in rows
    ]


@admin_cms_router.patch("/feature-flags/{flag_id}")
def admin_update_feature_flag(
    flag_id: int,
    payload: FeatureFlagPayload,
    request: Request,
    actor: User = Depends(require_permission("cms:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = db.get(CmsFeatureFlag, flag_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Feature flag not found.")
    row.label = payload.label.strip()
    row.description = payload.description
    row.is_enabled = payload.is_enabled
    if payload.config_json is not None:
        row.config_json = payload.config_json
    row.status = payload.status
    db.commit()
    _bump_cache_version()
    record_audit_log(
        db,
        actor,
        "update",
        "cms_feature_flag",
        row.id,
        after={"flag_key": row.flag_key, "is_enabled": row.is_enabled},
        request=request,
    )
    return {"id": row.id, "flag_key": row.flag_key, "is_enabled": row.is_enabled}
