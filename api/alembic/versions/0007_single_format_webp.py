"""Single-format WebP fields, quality/SSIM columns, and og/feed preview kinds.

Revision ID: 0007_single_format_webp
Revises: 0006_readable_media_perf
Create Date: 2026-12-20
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0007_single_format_webp"
down_revision = "0006_readable_media_perf"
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


def upgrade() -> None:
    # 1. media_assets: single main/thumb WebP keys + quality/SSIM gate telemetry.
    if not _has_column("media_assets", "main_storage_key"):
        op.execute(
            "ALTER TABLE media_assets "
            "ADD COLUMN main_storage_key VARCHAR(255) "
            "CHARACTER SET ascii COLLATE ascii_bin NULL"
        )
    if not _has_column("media_assets", "thumb_storage_key"):
        op.execute(
            "ALTER TABLE media_assets "
            "ADD COLUMN thumb_storage_key VARCHAR(255) "
            "CHARACTER SET ascii COLLATE ascii_bin NULL"
        )
    if not _has_column("media_assets", "webp_quality"):
        op.add_column("media_assets", sa.Column("webp_quality", sa.Integer(), nullable=True))
    if not _has_column("media_assets", "ssim_score"):
        op.add_column("media_assets", sa.Column("ssim_score", sa.Float(), nullable=True))
    if not _has_column("media_assets", "quality_flagged"):
        op.add_column(
            "media_assets",
            sa.Column("quality_flagged", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        )
    if not _has_index("media_assets", "ix_media_assets_main_storage_key"):
        op.create_index(
            "ix_media_assets_main_storage_key",
            "media_assets",
            ["main_storage_key"],
            unique=False,
        )
    if not _has_index("media_assets", "ix_media_assets_thumb_storage_key"):
        op.create_index(
            "ix_media_assets_thumb_storage_key",
            "media_assets",
            ["thumb_storage_key"],
            unique=False,
        )

    # 2. stored_files: quality/SSIM metadata + og_preview/feed_preview kinds.
    op.execute(
        "ALTER TABLE stored_files MODIFY COLUMN kind ENUM("
        "'original','image_variant','blur','video','video_poster','invoice_pdf',"
        "'og_preview','feed_preview'"
        ") NOT NULL"
    )
    if not _has_column("stored_files", "quality"):
        op.add_column("stored_files", sa.Column("quality", sa.Integer(), nullable=True))
    if not _has_column("stored_files", "ssim_score"):
        op.add_column("stored_files", sa.Column("ssim_score", sa.Float(), nullable=True))

    # 3. media_variants: allow main, thumb, og, feed variants and jpg format for previews.
    op.execute(
        "ALTER TABLE media_variants MODIFY COLUMN variant ENUM("
        "'320w','640w','960w','1280w','1920w','main','thumb','og','feed','poster','mp4'"
        ") NOT NULL"
    )
    op.execute(
        "ALTER TABLE media_variants MODIFY COLUMN format ENUM('avif','webp','jpg','mp4') NOT NULL"
    )


def downgrade() -> None:
    # Delete new enum rows before narrowing enums so downgrade stays clean.
    op.execute(
        "DELETE FROM media_variants WHERE variant IN ('main','thumb','og','feed') OR format = 'jpg'"
    )
    op.execute("ALTER TABLE media_variants MODIFY COLUMN format ENUM('avif','webp','mp4') NOT NULL")
    op.execute(
        "ALTER TABLE media_variants MODIFY COLUMN variant ENUM("
        "'320w','640w','960w','1280w','1920w','poster','mp4'"
        ") NOT NULL"
    )

    if _has_column("stored_files", "ssim_score"):
        op.drop_column("stored_files", "ssim_score")
    if _has_column("stored_files", "quality"):
        op.drop_column("stored_files", "quality")
    op.execute(
        "UPDATE stored_files SET kind = 'image_variant' WHERE kind IN ('og_preview','feed_preview')"
    )
    op.execute(
        "ALTER TABLE stored_files MODIFY COLUMN kind ENUM("
        "'original','image_variant','blur','video','video_poster','invoice_pdf'"
        ") NOT NULL"
    )

    if _has_index("media_assets", "ix_media_assets_thumb_storage_key"):
        op.drop_index("ix_media_assets_thumb_storage_key", table_name="media_assets")
    if _has_index("media_assets", "ix_media_assets_main_storage_key"):
        op.drop_index("ix_media_assets_main_storage_key", table_name="media_assets")
    if _has_column("media_assets", "quality_flagged"):
        op.drop_column("media_assets", "quality_flagged")
    if _has_column("media_assets", "ssim_score"):
        op.drop_column("media_assets", "ssim_score")
    if _has_column("media_assets", "webp_quality"):
        op.drop_column("media_assets", "webp_quality")
    if _has_column("media_assets", "thumb_storage_key"):
        op.drop_column("media_assets", "thumb_storage_key")
    if _has_column("media_assets", "main_storage_key"):
        op.drop_column("media_assets", "main_storage_key")
