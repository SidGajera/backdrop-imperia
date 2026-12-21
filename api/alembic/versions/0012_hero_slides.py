"""Create hero_slides table for Step 31 (PROMPT.md 1.28, 1.30)."""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.mysql import BIGINT as MYSQL_BIGINT

revision: str = "0012_hero_slides"
down_revision: str | None = "0011_cms_content_tables"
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


def upgrade() -> None:
    op.create_table(
        "hero_slides",
        sa.Column("id", PKType, primary_key=True, autoincrement=True),
        sa.Column("public_id", sa.String(length=26), nullable=False),
        sa.Column(
            "product_id",
            PKType,
            sa.ForeignKey("products.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "collection_id",
            PKType,
            sa.ForeignKey("collections.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "media_asset_id",
            PKType,
            sa.ForeignKey("media_assets.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("title", sa.String(length=160), nullable=True),
        sa.Column("short_line", sa.String(length=280), nullable=True),
        sa.Column("occasion_label", sa.String(length=60), nullable=True),
        sa.Column(
            "price_source",
            sa.String(length=24),
            nullable=False,
            server_default="product",
        ),
        sa.Column(
            "cta_set",
            sa.String(length=32),
            nullable=False,
            server_default="full",
        ),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_visible", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "status",
            sa.String(length=24),
            nullable=False,
            server_default="published",
        ),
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
        sa.CheckConstraint(
            "price_source IN ('product', 'starting_price')",
            name="ck_hero_slides_price_source",
        ),
        sa.CheckConstraint(
            "cta_set IN ('full', 'view_whatsapp', 'view_only')",
            name="ck_hero_slides_cta_set",
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'published', 'archived')",
            name="ck_hero_slides_status",
        ),
        **MYSQL_OPTS,
    )
    op.create_index("uq_hero_slides_public_id", "hero_slides", ["public_id"], unique=True)
    op.create_index(
        "ix_hero_slides_status_visible_sort",
        "hero_slides",
        ["status", "is_visible", "sort_order"],
    )
    op.create_index("ix_hero_slides_product_id", "hero_slides", ["product_id"])
    op.create_index("ix_hero_slides_collection_id", "hero_slides", ["collection_id"])
    op.create_index("ix_hero_slides_media_asset_id", "hero_slides", ["media_asset_id"])


def downgrade() -> None:
    op.drop_table("hero_slides")
