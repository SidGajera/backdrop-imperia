"""CMS content management ORM models (Step 30, PROMPT.md 1.28)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.mysql import BIGINT as MYSQL_BIGINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import MYSQL_TABLE_ARGS, Base

PKType = (
    BigInteger()
    .with_variant(MYSQL_BIGINT(unsigned=True), "mysql")
    .with_variant(Integer(), "sqlite")
)


class _CmsBaseMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CmsMenu(_CmsBaseMixin, Base):
    __tablename__ = "cms_menus"
    __table_args__ = (
        Index("uq_cms_menus_code", "code", unique=True),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="published")

    items: Mapped[list[CmsMenuItem]] = relationship(
        back_populates="menu",
        cascade="all, delete-orphan",
        order_by="CmsMenuItem.sort_order",
    )


class CmsMenuItem(_CmsBaseMixin, Base):
    __tablename__ = "cms_menu_items"
    __table_args__ = (
        Index("ix_cms_menu_items_menu_sort", "menu_id", "sort_order"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    menu_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("cms_menus.id", ondelete="CASCADE"), nullable=False
    )
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    href: Mapped[str] = mapped_column(String(300), nullable=False)
    open_new_tab: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_visible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="published")

    menu: Mapped[CmsMenu] = relationship(back_populates="items")


class CmsPage(_CmsBaseMixin, Base):
    __tablename__ = "cms_pages"
    __table_args__ = (
        Index("uq_cms_pages_slug", "slug", unique=True),
        Index("ix_cms_pages_status", "status"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    eyebrow: Mapped[str | None] = mapped_column(String(120), nullable=True)
    body_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    payload_json: Mapped[dict[str, object] | None] = mapped_column(JSON, nullable=True)
    seo_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    seo_description: Mapped[str | None] = mapped_column(String(320), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="published")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    primary_media_id: Mapped[int | None] = mapped_column(
        PKType, ForeignKey("media_assets.id", ondelete="SET NULL"), nullable=True
    )

    versions: Mapped[list[CmsPageVersion]] = relationship(
        back_populates="page",
        cascade="all, delete-orphan",
        order_by="CmsPageVersion.version_number.desc()",
    )


class CmsPageVersion(Base):
    __tablename__ = "cms_page_versions"
    __table_args__ = (
        Index("ix_cms_page_versions_page_ver", "page_id", "version_number"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    page_id: Mapped[int] = mapped_column(
        PKType, ForeignKey("cms_pages.id", ondelete="CASCADE"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    eyebrow: Mapped[str | None] = mapped_column(String(120), nullable=True)
    body_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    payload_json: Mapped[dict[str, object] | None] = mapped_column(JSON, nullable=True)
    seo_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    seo_description: Mapped[str | None] = mapped_column(String(320), nullable=True)
    editor_user_id: Mapped[int | None] = mapped_column(
        PKType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    page: Mapped[CmsPage] = relationship(back_populates="versions")


class CmsHomepageSection(_CmsBaseMixin, Base):
    __tablename__ = "cms_homepage_sections"
    __table_args__ = (
        Index("uq_cms_home_section_key", "section_key", unique=True),
        Index("ix_cms_home_sections_order", "sort_order"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    section_key: Mapped[str] = mapped_column(String(80), nullable=False)
    section_type: Mapped[str] = mapped_column(String(48), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_visible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="published")
    payload_json: Mapped[dict[str, object] | None] = mapped_column(JSON, nullable=True)


class CmsBanner(_CmsBaseMixin, Base):
    __tablename__ = "cms_banners"
    __table_args__ = (
        Index("ix_cms_banners_placement_status", "placement", "status"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    placement: Mapped[str] = mapped_column(String(32), nullable=False, default="promo_bar")
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    link_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    media_asset_id: Mapped[int | None] = mapped_column(
        PKType, ForeignKey("media_assets.id", ondelete="SET NULL"), nullable=True
    )
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="published")


class CmsFaq(_CmsBaseMixin, Base):
    __tablename__ = "cms_faqs"
    __table_args__ = (
        Index("ix_cms_faqs_group_sort", "group_name", "sort_order"),
        Index("ix_cms_faqs_status", "status"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    group_name: Mapped[str] = mapped_column(String(80), nullable=False, default="General")
    question: Mapped[str] = mapped_column(String(300), nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    show_on_home: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="published")


class CmsGuide(_CmsBaseMixin, Base):
    __tablename__ = "cms_guides"
    __table_args__ = (
        Index("uq_cms_guides_slug", "slug", unique=True),
        Index("ix_cms_guides_status", "status"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(160), nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str] = mapped_column(String(400), nullable=False, default="")
    reading_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    sections_json: Mapped[list[dict[str, object]]] = mapped_column(JSON, nullable=False)
    seo_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    seo_description: Mapped[str | None] = mapped_column(String(320), nullable=True)
    primary_media_id: Mapped[int | None] = mapped_column(
        PKType, ForeignKey("media_assets.id", ondelete="SET NULL"), nullable=True
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="published")


class CmsTrustStat(_CmsBaseMixin, Base):
    __tablename__ = "cms_trust_stats"
    __table_args__ = (
        Index("uq_cms_trust_stats_key", "stat_key", unique=True),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    stat_key: Mapped[str] = mapped_column(String(64), nullable=False)
    value_text: Mapped[str] = mapped_column(String(40), nullable=False)
    label: Mapped[str] = mapped_column(String(160), nullable=False)
    icon_name: Mapped[str] = mapped_column(String(64), nullable=False, default="fifteen-years")
    last_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_visible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="published")


class CmsTestimonial(_CmsBaseMixin, Base):
    __tablename__ = "cms_testimonials"
    __table_args__ = (
        Index("ix_cms_testimonials_status", "status"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    author_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role_or_city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    quote: Mapped[str] = mapped_column(Text, nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")


class CmsMessageTemplate(_CmsBaseMixin, Base):
    __tablename__ = "cms_message_templates"
    __table_args__ = (
        Index("uq_cms_msg_tpl_key", "template_key", unique=True),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    template_key: Mapped[str] = mapped_column(String(80), nullable=False)
    channel: Mapped[str] = mapped_column(String(24), nullable=False, default="whatsapp")
    subject: Mapped[str | None] = mapped_column(String(200), nullable=True)
    body_template: Mapped[str] = mapped_column(Text, nullable=False)
    variables_help: Mapped[str | None] = mapped_column(String(300), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="published")


class CmsFeatureFlag(_CmsBaseMixin, Base):
    __tablename__ = "cms_feature_flags"
    __table_args__ = (
        Index("uq_cms_feature_flags_key", "flag_key", unique=True),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    flag_key: Mapped[str] = mapped_column(String(80), nullable=False)
    label: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(String(320), nullable=False, default="")
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    config_json: Mapped[dict[str, object] | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="published")


class HeroSlide(_CmsBaseMixin, Base):
    __tablename__ = "hero_slides"
    __table_args__ = (
        Index("uq_hero_slides_public_id", "public_id", unique=True),
        Index("ix_hero_slides_status_visible_sort", "status", "is_visible", "sort_order"),
        Index("ix_hero_slides_product_id", "product_id"),
        Index("ix_hero_slides_collection_id", "collection_id"),
        Index("ix_hero_slides_media_asset_id", "media_asset_id"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(String(26), nullable=False)
    product_id: Mapped[int | None] = mapped_column(
        PKType, ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    collection_id: Mapped[int | None] = mapped_column(
        PKType, ForeignKey("collections.id", ondelete="SET NULL"), nullable=True
    )
    media_asset_id: Mapped[int | None] = mapped_column(
        PKType, ForeignKey("media_assets.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str | None] = mapped_column(String(160), nullable=True)
    short_line: Mapped[str | None] = mapped_column(String(280), nullable=True)
    occasion_label: Mapped[str | None] = mapped_column(String(60), nullable=True)
    eyebrow: Mapped[str | None] = mapped_column(String(120), nullable=True)
    headline: Mapped[str | None] = mapped_column(String(140), nullable=True)
    accent_word: Mapped[str | None] = mapped_column(String(60), nullable=True)
    description: Mapped[str | None] = mapped_column(String(320), nullable=True)
    primary_label: Mapped[str | None] = mapped_column(String(60), nullable=True)
    primary_link: Mapped[str | None] = mapped_column(String(300), nullable=True)
    secondary_label: Mapped[str | None] = mapped_column(String(60), nullable=True)
    secondary_link: Mapped[str | None] = mapped_column(String(300), nullable=True)
    show_quick_add: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    show_whatsapp: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    image_caption: Mapped[str | None] = mapped_column(String(160), nullable=True)
    price_source: Mapped[str] = mapped_column(String(24), nullable=False, default="product")
    cta_set: Mapped[str] = mapped_column(String(32), nullable=False, default="full")
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_visible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="published")
