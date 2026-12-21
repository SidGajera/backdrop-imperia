"""Create CMS content management tables (Step 30, PROMPT.md 1.28)."""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.mysql import BIGINT as MYSQL_BIGINT

revision: str = "0011_cms_content_tables"
down_revision: str | None = "0010_db_standards_hardening"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PKType = (
    sa.BigInteger()
    .with_variant(MYSQL_BIGINT(unsigned=True), "mysql")
    .with_variant(sa.Integer(), "sqlite")
)

MYSQL_OPTS = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_0900_ai_ci",
}


def _timestamps() -> list[sa.Column[object]]:
    return [
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    ]


def upgrade() -> None:
    op.create_table(
        "cms_menus",
        sa.Column("id", PKType, primary_key=True, autoincrement=True),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="published"),
        *_timestamps(),
        **MYSQL_OPTS,
    )
    op.create_index("uq_cms_menus_code", "cms_menus", ["code"], unique=True)

    op.create_table(
        "cms_menu_items",
        sa.Column("id", PKType, primary_key=True, autoincrement=True),
        sa.Column(
            "menu_id",
            PKType,
            sa.ForeignKey("cms_menus.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column("href", sa.String(length=300), nullable=False),
        sa.Column("open_new_tab", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_visible", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="published"),
        *_timestamps(),
        **MYSQL_OPTS,
    )
    op.create_index("ix_cms_menu_items_menu_sort", "cms_menu_items", ["menu_id", "sort_order"])

    op.create_table(
        "cms_pages",
        sa.Column("id", PKType, primary_key=True, autoincrement=True),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("eyebrow", sa.String(length=120), nullable=True),
        sa.Column("body_text", sa.Text(), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=True),
        sa.Column("seo_title", sa.String(length=200), nullable=True),
        sa.Column("seo_description", sa.String(length=320), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="published"),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "primary_media_id",
            PKType,
            sa.ForeignKey("media_assets.id", ondelete="SET NULL"),
            nullable=True,
        ),
        *_timestamps(),
        **MYSQL_OPTS,
    )
    op.create_index("uq_cms_pages_slug", "cms_pages", ["slug"], unique=True)
    op.create_index("ix_cms_pages_status", "cms_pages", ["status"])

    op.create_table(
        "cms_page_versions",
        sa.Column("id", PKType, primary_key=True, autoincrement=True),
        sa.Column(
            "page_id",
            PKType,
            sa.ForeignKey("cms_pages.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("eyebrow", sa.String(length=120), nullable=True),
        sa.Column("body_text", sa.Text(), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=True),
        sa.Column("seo_title", sa.String(length=200), nullable=True),
        sa.Column("seo_description", sa.String(length=320), nullable=True),
        sa.Column(
            "editor_user_id",
            PKType,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        **MYSQL_OPTS,
    )
    op.create_index(
        "ix_cms_page_versions_page_ver", "cms_page_versions", ["page_id", "version_number"]
    )

    op.create_table(
        "cms_homepage_sections",
        sa.Column("id", PKType, primary_key=True, autoincrement=True),
        sa.Column("section_key", sa.String(length=80), nullable=False),
        sa.Column("section_type", sa.String(length=48), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_visible", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="published"),
        sa.Column("payload_json", sa.JSON(), nullable=True),
        *_timestamps(),
        **MYSQL_OPTS,
    )
    op.create_index(
        "uq_cms_home_section_key", "cms_homepage_sections", ["section_key"], unique=True
    )
    op.create_index("ix_cms_home_sections_order", "cms_homepage_sections", ["sort_order"])

    op.create_table(
        "cms_banners",
        sa.Column("id", PKType, primary_key=True, autoincrement=True),
        sa.Column("placement", sa.String(length=32), nullable=False, server_default="promo_bar"),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("body_text", sa.Text(), nullable=False),
        sa.Column("link_url", sa.String(length=300), nullable=True),
        sa.Column(
            "media_asset_id",
            PKType,
            sa.ForeignKey("media_assets.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="published"),
        *_timestamps(),
        **MYSQL_OPTS,
    )
    op.create_index(
        "ix_cms_banners_placement_status", "cms_banners", ["placement", "status"]
    )

    op.create_table(
        "cms_faqs",
        sa.Column("id", PKType, primary_key=True, autoincrement=True),
        sa.Column("group_name", sa.String(length=80), nullable=False, server_default="General"),
        sa.Column("question", sa.String(length=300), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("show_on_home", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="published"),
        *_timestamps(),
        **MYSQL_OPTS,
    )
    op.create_index("ix_cms_faqs_group_sort", "cms_faqs", ["group_name", "sort_order"])
    op.create_index("ix_cms_faqs_status", "cms_faqs", ["status"])

    op.create_table(
        "cms_guides",
        sa.Column("id", PKType, primary_key=True, autoincrement=True),
        sa.Column("slug", sa.String(length=160), nullable=False),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("description", sa.String(length=400), nullable=False, server_default=""),
        sa.Column("reading_minutes", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("sections_json", sa.JSON(), nullable=False),
        sa.Column("seo_title", sa.String(length=200), nullable=True),
        sa.Column("seo_description", sa.String(length=320), nullable=True),
        sa.Column(
            "primary_media_id",
            PKType,
            sa.ForeignKey("media_assets.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="published"),
        *_timestamps(),
        **MYSQL_OPTS,
    )
    op.create_index("uq_cms_guides_slug", "cms_guides", ["slug"], unique=True)
    op.create_index("ix_cms_guides_status", "cms_guides", ["status"])

    op.create_table(
        "cms_trust_stats",
        sa.Column("id", PKType, primary_key=True, autoincrement=True),
        sa.Column("stat_key", sa.String(length=64), nullable=False),
        sa.Column("value_text", sa.String(length=40), nullable=False),
        sa.Column("label", sa.String(length=160), nullable=False),
        sa.Column(
            "icon_name", sa.String(length=64), nullable=False, server_default="fifteen-years"
        ),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_visible", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="published"),
        *_timestamps(),
        **MYSQL_OPTS,
    )
    op.create_index("uq_cms_trust_stats_key", "cms_trust_stats", ["stat_key"], unique=True)

    op.create_table(
        "cms_testimonials",
        sa.Column("id", PKType, primary_key=True, autoincrement=True),
        sa.Column("author_name", sa.String(length=120), nullable=False),
        sa.Column("role_or_city", sa.String(length=120), nullable=True),
        sa.Column("quote", sa.Text(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="draft"),
        *_timestamps(),
        **MYSQL_OPTS,
    )
    op.create_index("ix_cms_testimonials_status", "cms_testimonials", ["status"])

    op.create_table(
        "cms_message_templates",
        sa.Column("id", PKType, primary_key=True, autoincrement=True),
        sa.Column("template_key", sa.String(length=80), nullable=False),
        sa.Column("channel", sa.String(length=24), nullable=False, server_default="whatsapp"),
        sa.Column("subject", sa.String(length=200), nullable=True),
        sa.Column("body_template", sa.Text(), nullable=False),
        sa.Column("variables_help", sa.String(length=300), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="published"),
        *_timestamps(),
        **MYSQL_OPTS,
    )
    op.create_index(
        "uq_cms_msg_tpl_key", "cms_message_templates", ["template_key"], unique=True
    )

    op.create_table(
        "cms_feature_flags",
        sa.Column("id", PKType, primary_key=True, autoincrement=True),
        sa.Column("flag_key", sa.String(length=80), nullable=False),
        sa.Column("label", sa.String(length=160), nullable=False),
        sa.Column("description", sa.String(length=320), nullable=False, server_default=""),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("config_json", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="published"),
        *_timestamps(),
        **MYSQL_OPTS,
    )
    op.create_index("uq_cms_feature_flags_key", "cms_feature_flags", ["flag_key"], unique=True)


def downgrade() -> None:
    op.drop_table("cms_feature_flags")
    op.drop_table("cms_message_templates")
    op.drop_table("cms_testimonials")
    op.drop_table("cms_trust_stats")
    op.drop_table("cms_guides")
    op.drop_table("cms_faqs")
    op.drop_table("cms_banners")
    op.drop_table("cms_homepage_sections")
    op.drop_table("cms_page_versions")
    op.drop_table("cms_pages")
    op.drop_table("cms_menu_items")
    op.drop_table("cms_menus")
