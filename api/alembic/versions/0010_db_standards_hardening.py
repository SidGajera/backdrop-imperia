"""Database standards hardening (Part B audit fixes): collation, checksum reuse,
owner media link, newsletter consent log, CHECK constraints, and legal retention.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.mysql import BIGINT as MYSQL_BIGINT

revision: str = "0010_db_standards_hardening"
down_revision: str | None = "0009_newsletter_subscribers"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PKType = sa.BigInteger().with_variant(MYSQL_BIGINT(unsigned=True), "mysql").with_variant(
    sa.Integer(), "sqlite"
)


def _is_mysql() -> bool:
    return op.get_bind().dialect.name == "mysql"


def upgrade() -> None:
    # 1. Align alembic_version table collation to utf8mb4_0900_ai_ci
    if _is_mysql():
        op.execute(
            "ALTER TABLE alembic_version "
            "CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"
        )

    # 2. Make media_assets.checksum_sha256 a non-unique index (reuse existing files on re-upload)
    if _is_mysql():
        op.drop_index("ix_media_assets_checksum_sha256", table_name="media_assets")
        op.create_index(
            "ix_media_assets_checksum_sha256",
            "media_assets",
            ["checksum_sha256"],
            unique=False,
        )

    # 3. Add owner media link on collections
    op.add_column(
        "collections",
        sa.Column("primary_media_id", PKType, nullable=True),
    )
    if _is_mysql():
        op.create_foreign_key(
            "fk_collections_primary_media_id",
            "collections",
            "media_assets",
            ["primary_media_id"],
            ["id"],
            ondelete="SET NULL",
        )
    op.create_index(
        "ix_collections_primary_media_id",
        "collections",
        ["primary_media_id"],
    )

    # 4. Legal retention & anonymisation markers on orders
    op.add_column(
        "orders",
        sa.Column(
            "legal_retention",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "orders",
        sa.Column("anonymized_at", sa.DateTime(timezone=True), nullable=True),
    )

    # 5. Additive newsletter fields for unsubscribe & source tracking
    op.add_column(
        "newsletter_subscribers",
        sa.Column("unsubscribe_token_hash", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "newsletter_subscribers",
        sa.Column("unsubscribed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "newsletter_subscribers",
        sa.Column("source", sa.String(length=64), nullable=True, server_default="footer"),
    )

    # 6. Append-only newsletter consent log (DPDP proof of consent)
    op.create_table(
        "newsletter_consent_log",
        sa.Column("id", PKType, primary_key=True, autoincrement=True),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("action", sa.String(length=24), nullable=False),
        sa.Column(
            "consent_version",
            sa.String(length=32),
            nullable=False,
            server_default="2026-12-v1",
        ),
        sa.Column("consent_text_snapshot", sa.Text(), nullable=False),
        sa.Column("source", sa.String(length=64), nullable=False, server_default="footer"),
        sa.Column("ip_hash", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_0900_ai_ci",
    )
    op.create_index("ix_newsletter_consent_email", "newsletter_consent_log", ["email"])
    op.create_index(
        "ix_newsletter_consent_created_at", "newsletter_consent_log", ["created_at"]
    )

    # 7. Data integrity CHECK constraints (MySQL 8.0.16+ / 8.4 / 26.x enforces them)
    if _is_mysql():
        op.execute(
            "ALTER TABLE products ADD CONSTRAINT ck_products_price_nonneg "
            "CHECK (starting_price_paise >= 0)"
        )
        op.execute(
            "ALTER TABLE product_variants ADD CONSTRAINT ck_variants_price_stock_nonneg "
            "CHECK (price_paise >= 0 AND (stock_qty IS NULL OR stock_qty >= 0))"
        )
        op.execute(
            "ALTER TABLE orders ADD CONSTRAINT ck_orders_amounts_nonneg_and_total "
            "CHECK (subtotal_paise >= 0 AND discount_paise >= 0 AND shipping_paise >= 0 "
            "AND cgst_paise >= 0 AND sgst_paise >= 0 AND igst_paise >= 0 AND total_paise >= 0 "
            "AND total_paise = (subtotal_paise - discount_paise + shipping_paise) "
            "AND (cgst_paise + sgst_paise + igst_paise) <= total_paise)"
        )
        op.execute(
            "ALTER TABLE order_items ADD CONSTRAINT ck_order_items_qty_price_valid "
            "CHECK (quantity > 0 AND unit_price_paise >= 0 AND line_total_paise >= 0)"
        )
        op.execute(
            "ALTER TABLE payments ADD CONSTRAINT ck_payments_amount_nonneg "
            "CHECK (amount_paise >= 0)"
        )


def downgrade() -> None:
    if _is_mysql():
        op.execute("ALTER TABLE payments DROP CHECK ck_payments_amount_nonneg")
        op.execute("ALTER TABLE order_items DROP CHECK ck_order_items_qty_price_valid")
        op.execute("ALTER TABLE orders DROP CHECK ck_orders_amounts_nonneg_and_total")
        op.execute("ALTER TABLE product_variants DROP CHECK ck_variants_price_stock_nonneg")
        op.execute("ALTER TABLE products DROP CHECK ck_products_price_nonneg")

    op.drop_index("ix_newsletter_consent_created_at", table_name="newsletter_consent_log")
    op.drop_index("ix_newsletter_consent_email", table_name="newsletter_consent_log")
    op.drop_table("newsletter_consent_log")

    op.drop_column("newsletter_subscribers", "source")
    op.drop_column("newsletter_subscribers", "unsubscribed_at")
    op.drop_column("newsletter_subscribers", "unsubscribe_token_hash")

    op.drop_column("orders", "anonymized_at")
    op.drop_column("orders", "legal_retention")

    if _is_mysql():
        op.drop_constraint(
            "fk_collections_primary_media_id", "collections", type_="foreignkey"
        )
    op.drop_index("ix_collections_primary_media_id", table_name="collections")
    op.drop_column("collections", "primary_media_id")

    if _is_mysql():
        op.drop_index("ix_media_assets_checksum_sha256", table_name="media_assets")
        op.create_index(
            "ix_media_assets_checksum_sha256",
            "media_assets",
            ["checksum_sha256"],
            unique=True,
        )
        op.execute(
            "ALTER TABLE alembic_version "
            "CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
