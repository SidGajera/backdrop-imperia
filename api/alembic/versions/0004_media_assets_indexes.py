"""Make media_assets.storage_key unique and add ix_media_assets_kind index.

Revision ID: 0004_media_assets_indexes
Revises: 0003_stored_files_and_key_rules
Create Date: 2026-12-20 17:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004_media_assets_indexes"
down_revision: str | None = "0003_stored_files_and_key_rules"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_index("ix_media_assets_storage_key", table_name="media_assets")
    op.create_index("ix_media_assets_storage_key", "media_assets", ["storage_key"], unique=True)
    op.create_index("ix_media_assets_kind", "media_assets", ["kind"])


def downgrade() -> None:
    op.drop_index("ix_media_assets_kind", table_name="media_assets")
    op.drop_index("ix_media_assets_storage_key", table_name="media_assets")
    op.create_index("ix_media_assets_storage_key", "media_assets", ["storage_key"], unique=False)
