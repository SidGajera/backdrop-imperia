"""Admin v2: sessions, recovery codes, site_settings, order_notes, order_refunds, audit before/after.

Revision ID: 0005_admin_v2
Revises: 0004_media_assets_indexes
Create Date: 2026-12-20 17:15:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op
from sqlalchemy.dialects.mysql import BIGINT as MySQLBigInt

revision: str = "0005_admin_v2"
down_revision: str | None = "0004_media_assets_indexes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MYSQL_ARGS = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_0900_ai_ci",
}

PK_TYPE = (
    sa.BigInteger()
    .with_variant(MySQLBigInt(unsigned=True), "mysql")
    .with_variant(sa.Integer(), "sqlite")
)


def upgrade() -> None:
    # 1. admin_sessions
    op.create_table(
        "admin_sessions",
        sa.Column("id", PK_TYPE, primary_key=True, autoincrement=True),
        sa.Column("public_id", sa.CHAR(26), nullable=False),
        sa.Column("user_id", PK_TYPE, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("jti", sa.String(64), nullable=False),
        sa.Column("token_family_id", sa.String(64), nullable=False),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("user_agent", sa.String(255), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replaced_by_jti", sa.String(64), nullable=True),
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
    op.create_index("uq_admin_sessions_public_id", "admin_sessions", ["public_id"], unique=True)
    op.create_index("ix_admin_sessions_jti", "admin_sessions", ["jti"], unique=True)
    op.create_index("ix_admin_sessions_user_revoked", "admin_sessions", ["user_id", "revoked_at"])
    op.create_index("ix_admin_sessions_family", "admin_sessions", ["token_family_id"])

    # 2. admin_recovery_codes
    op.create_table(
        "admin_recovery_codes",
        sa.Column("id", PK_TYPE, primary_key=True, autoincrement=True),
        sa.Column("user_id", PK_TYPE, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code_hash", sa.String(255), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        **MYSQL_ARGS,
    )
    op.create_index("ix_admin_recovery_codes_user", "admin_recovery_codes", ["user_id"])

    # 3. site_settings
    op.create_table(
        "site_settings",
        sa.Column("id", PK_TYPE, primary_key=True, autoincrement=True),
        sa.Column("setting_key", sa.String(80), nullable=False),
        sa.Column("value_text", sa.Text(), nullable=False),
        sa.Column(
            "updated_by_user_id",
            PK_TYPE,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        **MYSQL_ARGS,
    )
    op.create_index("ix_site_settings_key", "site_settings", ["setting_key"], unique=True)

    # 4. order_notes
    op.create_table(
        "order_notes",
        sa.Column("id", PK_TYPE, primary_key=True, autoincrement=True),
        sa.Column(
            "order_id",
            PK_TYPE,
            sa.ForeignKey("orders.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "author_user_id",
            PK_TYPE,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("is_internal", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        **MYSQL_ARGS,
    )
    op.create_index("ix_order_notes_order_id", "order_notes", ["order_id"])

    # 5. order_refunds
    op.create_table(
        "order_refunds",
        sa.Column("id", PK_TYPE, primary_key=True, autoincrement=True),
        sa.Column(
            "order_id",
            PK_TYPE,
            sa.ForeignKey("orders.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("amount_paise", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("reference", sa.String(120), nullable=True),
        sa.Column(
            "recorded_by_user_id",
            PK_TYPE,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        **MYSQL_ARGS,
    )
    op.create_index("ix_order_refunds_order_id", "order_refunds", ["order_id"])

    # 6. Extra columns on existing tables
    op.create_index("ix_users_role", "users", ["role"])
    op.add_column("product_variants", sa.Column("stock_qty", sa.Integer(), nullable=True))
    op.add_column(
        "studio_set_enquiries",
        sa.Column(
            "assigned_to_user_id",
            PK_TYPE,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column("custom_enquiries", sa.Column("admin_notes", sa.Text(), nullable=True))
    op.add_column(
        "custom_enquiries",
        sa.Column(
            "assigned_to_user_id",
            PK_TYPE,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column("contact_messages", sa.Column("admin_notes", sa.Text(), nullable=True))
    op.add_column(
        "contact_messages",
        sa.Column(
            "assigned_to_user_id",
            PK_TYPE,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column("audit_log", sa.Column("before_json", sa.JSON(), nullable=True))
    op.add_column("audit_log", sa.Column("after_json", sa.JSON(), nullable=True))
    op.create_index("ix_audit_log_actor", "audit_log", ["actor_user_id", "created_at"])

    # Map any legacy role names ("admin" -> "manager", "staff" -> "support")
    if not context.is_offline_mode():
        conn = op.get_bind()
        conn.execute(sa.text("UPDATE users SET role = 'manager' WHERE role = 'admin'"))
        conn.execute(sa.text("UPDATE users SET role = 'support' WHERE role = 'staff'"))


def downgrade() -> None:
    op.drop_index("ix_audit_log_actor", table_name="audit_log")
    op.drop_column("audit_log", "after_json")
    op.drop_column("audit_log", "before_json")
    op.drop_column("contact_messages", "assigned_to_user_id")
    op.drop_column("contact_messages", "admin_notes")
    op.drop_column("custom_enquiries", "assigned_to_user_id")
    op.drop_column("custom_enquiries", "admin_notes")
    op.drop_column("studio_set_enquiries", "assigned_to_user_id")
    op.drop_column("product_variants", "stock_qty")
    op.drop_index("ix_users_role", table_name="users")
    op.drop_table("order_refunds")
    op.drop_table("order_notes")
    op.drop_table("site_settings")
    op.drop_table("admin_recovery_codes")
    op.drop_table("admin_sessions")
