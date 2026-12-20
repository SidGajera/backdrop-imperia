"""Create stored_files table (one row per physical file) and normalize media keys.

Revision ID: 0003_stored_files_and_key_rules
Revises: 0002_standards_and_media_v2
Create Date: 2026-12-20 16:05:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op
from sqlalchemy.dialects.mysql import BIGINT as MySQLBigInt

revision: str = "0003_stored_files_and_key_rules"
down_revision: str | None = "0002_standards_and_media_v2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MYSQL_ARGS = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_0900_ai_ci",
}

PK_TYPE = sa.BigInteger().with_variant(MySQLBigInt(unsigned=True), "mysql").with_variant(
    sa.Integer(), "sqlite"
)


def upgrade() -> None:
    op.create_table(
        "stored_files",
        sa.Column("id", PK_TYPE, primary_key=True, autoincrement=True),
        sa.Column("public_id", sa.CHAR(26), nullable=False),
        sa.Column("storage_key", sa.String(255), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "original",
                "image_variant",
                "blur",
                "video",
                "video_poster",
                "invoice_pdf",
                name="stored_file_kind",
            ),
            nullable=False,
        ),
        sa.Column("mime", sa.String(64), nullable=False),
        sa.Column("bytes", PK_TYPE, nullable=False, server_default="0"),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("checksum_sha256", sa.CHAR(64), nullable=False),
        sa.Column(
            "status",
            sa.Enum("pending", "ready", "missing", "failed", name="stored_file_status"),
            nullable=False,
            server_default="ready",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        **MYSQL_ARGS,
    )
    op.create_index("uq_stored_files_public_id", "stored_files", ["public_id"], unique=True)
    op.create_index("ix_stored_files_storage_key", "stored_files", ["storage_key"], unique=True)
    op.create_index("ix_stored_files_checksum_sha256", "stored_files", ["checksum_sha256"])
    op.create_index("ix_stored_files_kind_status", "stored_files", ["kind", "status"])

    # Normalize any legacy full URLs or uppercase keys in media_assets / media_variants
    if not context.is_offline_mode():
        conn = op.get_bind()
        for tbl in ("media_assets", "media_variants"):
            rows = conn.execute(
                sa.text(f"SELECT id, storage_key FROM `{tbl}` WHERE storage_key IS NOT NULL")
            ).fetchall()
            for row_id, raw_key in rows:
                cleaned = str(raw_key).strip().lower()
                if "://" in cleaned:
                    # Strip protocol + host down to relative path only.
                    cleaned = cleaned.split("://", 1)[1].split("/", 1)[-1]
                cleaned = cleaned.lstrip("/")
                if cleaned.startswith("media/"):
                    cleaned = cleaned[len("media/") :]
                if cleaned != raw_key:
                    conn.execute(
                        sa.text(f"UPDATE `{tbl}` SET storage_key = :sk WHERE id = :id"),
                        {"sk": cleaned[:255], "id": row_id},
                    )


def downgrade() -> None:
    op.drop_index("ix_stored_files_kind_status", table_name="stored_files")
    op.drop_index("ix_stored_files_checksum_sha256", table_name="stored_files")
    op.drop_index("ix_stored_files_storage_key", table_name="stored_files")
    op.drop_index("uq_stored_files_public_id", table_name="stored_files")
    op.drop_table("stored_files")
