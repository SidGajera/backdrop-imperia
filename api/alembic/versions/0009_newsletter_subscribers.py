"""Add newsletter_subscribers table for double opt-in newsletter signups.

Revision ID: 0009_newsletter_subscribers
Revises: 0008_customer_accounts
Create Date: 2026-12-21
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision = "0009_newsletter_subscribers"
down_revision = "0008_customer_accounts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    exists = conn.execute(
        sa.text(
            "SELECT 1 FROM information_schema.TABLES "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'newsletter_subscribers' LIMIT 1"
        )
    ).scalar()
    if exists:
        return
    op.create_table(
        "newsletter_subscribers",
        sa.Column("id", mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("confirm_token_hash", sa.CHAR(64), nullable=False),
        sa.Column("consent_version", sa.String(32), nullable=False, server_default="2026-12-v1"),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("email", name="uq_newsletter_email"),
        sa.UniqueConstraint("confirm_token_hash", name="uq_newsletter_token_hash"),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_0900_ai_ci",
    )


def downgrade() -> None:
    op.drop_table("newsletter_subscribers")
