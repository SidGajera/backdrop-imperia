"""Extend hero_slides for Step 32 whole-hero slider v2 (PROMPT.md 1.28, 1.31)."""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013_hero_slides_v2"
down_revision: str | None = "0012_hero_slides"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("hero_slides", sa.Column("eyebrow", sa.String(length=120), nullable=True))
    op.add_column("hero_slides", sa.Column("headline", sa.String(length=140), nullable=True))
    op.add_column("hero_slides", sa.Column("accent_word", sa.String(length=60), nullable=True))
    op.add_column("hero_slides", sa.Column("description", sa.String(length=320), nullable=True))
    op.add_column("hero_slides", sa.Column("primary_label", sa.String(length=60), nullable=True))
    op.add_column("hero_slides", sa.Column("primary_link", sa.String(length=300), nullable=True))
    op.add_column("hero_slides", sa.Column("secondary_label", sa.String(length=60), nullable=True))
    op.add_column("hero_slides", sa.Column("secondary_link", sa.String(length=300), nullable=True))
    op.add_column(
        "hero_slides",
        sa.Column("show_quick_add", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column(
        "hero_slides",
        sa.Column("show_whatsapp", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column("hero_slides", sa.Column("image_caption", sa.String(length=160), nullable=True))

    # Backfill existing rows so nothing disappears
    op.execute(
        """
        UPDATE hero_slides
        SET headline = LEFT(COALESCE(headline, title), 140),
            description = LEFT(COALESCE(description, short_line), 320),
            image_caption = LEFT(COALESCE(image_caption, title), 160)
        WHERE title IS NOT NULL OR short_line IS NOT NULL
        """
    )


def downgrade() -> None:
    op.drop_column("hero_slides", "image_caption")
    op.drop_column("hero_slides", "show_whatsapp")
    op.drop_column("hero_slides", "show_quick_add")
    op.drop_column("hero_slides", "secondary_link")
    op.drop_column("hero_slides", "secondary_label")
    op.drop_column("hero_slides", "primary_link")
    op.drop_column("hero_slides", "primary_label")
    op.drop_column("hero_slides", "description")
    op.drop_column("hero_slides", "accent_word")
    op.drop_column("hero_slides", "headline")
    op.drop_column("hero_slides", "eyebrow")
