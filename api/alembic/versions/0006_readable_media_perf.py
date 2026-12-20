"""Readable media folders, ascii_bin storage_key, primary_media_id, and key aliases.

Revision ID: 0006_readable_media_perf
Revises: 0005_admin_v2
Create Date: 2026-12-20
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision = "0006_readable_media_perf"
down_revision = "0005_admin_v2"
branch_labels = None
depends_on = None


def _has_column(table: str, column: str) -> bool:
    conn = op.get_bind()
    return bool(
        conn.execute(
            sa.text(
                "SELECT 1 FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :t AND COLUMN_NAME = :c LIMIT 1"
            ),
            {"t": table, "c": column},
        ).scalar()
    )


def _has_index(table: str, index_name: str) -> bool:
    conn = op.get_bind()
    return bool(
        conn.execute(
            sa.text(
                "SELECT 1 FROM information_schema.STATISTICS "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :t AND INDEX_NAME = :i LIMIT 1"
            ),
            {"t": table, "i": index_name},
        ).scalar()
    )


def _has_table(table: str) -> bool:
    conn = op.get_bind()
    return bool(
        conn.execute(
            sa.text(
                "SELECT 1 FROM information_schema.TABLES "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :t LIMIT 1"
            ),
            {"t": table},
        ).scalar()
    )


def upgrade() -> None:
    # 1. Add products.primary_media_id, media_folder_date, media_folder_name.
    if not _has_column("products", "primary_media_id"):
        op.add_column(
            "products",
            sa.Column("primary_media_id", mysql.BIGINT(unsigned=True), nullable=True),
        )
    if not _has_column("products", "media_folder_date"):
        op.add_column("products", sa.Column("media_folder_date", sa.Date(), nullable=True))
    if not _has_column("products", "media_folder_name"):
        op.add_column(
            "products",
            sa.Column("media_folder_name", sa.String(160), nullable=True),
        )

    if not _has_index("products", "ix_products_primary_media_id"):
        op.create_index("ix_products_primary_media_id", "products", ["primary_media_id"])

    # FK constraint for primary_media_id -> media_assets.id.
    conn = op.get_bind()
    has_fk = conn.execute(
        sa.text(
            "SELECT 1 FROM information_schema.TABLE_CONSTRAINTS "
            "WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = 'products' "
            "AND CONSTRAINT_NAME = 'fk_products_primary_media_id' LIMIT 1"
        )
    ).scalar()
    if not has_fk:
        op.create_foreign_key(
            "fk_products_primary_media_id",
            "products",
            "media_assets",
            ["primary_media_id"],
            ["id"],
            ondelete="SET NULL",
        )

    # Backfill primary_media_id from product_media (is_primary=1 first, else lowest sort_order).
    conn.execute(
        sa.text(
            """
            UPDATE products p
            SET p.primary_media_id = (
                SELECT pm.asset_id
                FROM product_media pm
                WHERE pm.product_id = p.id
                ORDER BY pm.is_primary DESC, pm.sort_order ASC, pm.asset_id ASC
                LIMIT 1
            )
            WHERE p.primary_media_id IS NULL
            """
        )
    )
    conn.execute(
        sa.text(
            "UPDATE products SET media_folder_date = DATE(created_at) "
            "WHERE media_folder_date IS NULL"
        )
    )

    # 2. Convert storage_key columns to VARCHAR(255) CHARACTER SET ascii COLLATE ascii_bin.
    op.execute(
        "ALTER TABLE media_assets "
        "MODIFY COLUMN storage_key VARCHAR(255) CHARACTER SET ascii COLLATE ascii_bin NULL"
    )
    op.execute(
        "ALTER TABLE media_variants "
        "MODIFY COLUMN storage_key VARCHAR(255) CHARACTER SET ascii COLLATE ascii_bin NOT NULL"
    )
    op.execute(
        "ALTER TABLE stored_files "
        "MODIFY COLUMN storage_key VARCHAR(255) CHARACTER SET ascii COLLATE ascii_bin NOT NULL"
    )

    # 3. Create media_key_aliases table for 301 redirects from old hash-shard URLs.
    if not _has_table("media_key_aliases"):
        op.execute(
            """
            CREATE TABLE media_key_aliases (
                id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
                old_key VARCHAR(255) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
                new_key VARCHAR(255) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uq_media_key_aliases_old_key (old_key)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            """
        )

    # 4. Drop redundant indexes whose leading columns are covered by composite/unique indexes.
    if _has_index("media_variants", "ix_media_variants_asset_id"):
        op.drop_index("ix_media_variants_asset_id", table_name="media_variants")
    if _has_index("products", "ix_products_status"):
        op.drop_index("ix_products_status", table_name="products")


def downgrade() -> None:
    if not _has_index("products", "ix_products_status"):
        op.create_index("ix_products_status", "products", ["status"])
    if not _has_index("media_variants", "ix_media_variants_asset_id"):
        op.create_index("ix_media_variants_asset_id", "media_variants", ["asset_id"])

    if _has_table("media_key_aliases"):
        op.drop_table("media_key_aliases")

    op.execute(
        "ALTER TABLE stored_files MODIFY COLUMN storage_key VARCHAR(255) "
        "CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL"
    )
    op.execute(
        "ALTER TABLE media_variants MODIFY COLUMN storage_key VARCHAR(512) "
        "CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL"
    )
    op.execute(
        "ALTER TABLE media_assets MODIFY COLUMN storage_key VARCHAR(512) "
        "CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL"
    )

    conn = op.get_bind()
    has_fk = conn.execute(
        sa.text(
            "SELECT 1 FROM information_schema.TABLE_CONSTRAINTS "
            "WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = 'products' "
            "AND CONSTRAINT_NAME = 'fk_products_primary_media_id' LIMIT 1"
        )
    ).scalar()
    if has_fk:
        op.drop_constraint("fk_products_primary_media_id", "products", type_="foreignkey")
    if _has_index("products", "ix_products_primary_media_id"):
        op.drop_index("ix_products_primary_media_id", table_name="products")
    if _has_column("products", "media_folder_name"):
        op.drop_column("products", "media_folder_name")
    if _has_column("products", "media_folder_date"):
        op.drop_column("products", "media_folder_date")
    if _has_column("products", "primary_media_id"):
        op.drop_column("products", "primary_media_id")
