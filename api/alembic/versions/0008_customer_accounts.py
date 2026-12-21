"""Customer accounts: sessions, login codes, shortlists, back-in-stock, exports, security events.

Revision ID: 0008_customer_accounts
Revises: 0007_single_format_webp
Create Date: 2026-12-21
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision = "0008_customer_accounts"
down_revision = "0007_single_format_webp"
branch_labels = None
depends_on = None

PK = mysql.BIGINT(unsigned=True)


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
    # 1. Extend customers for email-first passwordless auth + DPDP consent tracking.
    op.execute("ALTER TABLE customers MODIFY COLUMN phone VARCHAR(24) NULL")
    if not _has_column("customers", "email_verified_at"):
        op.add_column("customers", sa.Column("email_verified_at", sa.DateTime(timezone=True)))
    if not _has_column("customers", "marketing_consent_at"):
        op.add_column("customers", sa.Column("marketing_consent_at", sa.DateTime(timezone=True)))
    if not _has_column("customers", "consent_version"):
        op.add_column("customers", sa.Column("consent_version", sa.String(32)))
    if not _has_column("customers", "failed_login_attempts"):
        op.add_column(
            "customers",
            sa.Column(
                "failed_login_attempts",
                sa.Integer(),
                nullable=False,
                server_default=sa.text("0"),
            ),
        )
    if not _has_column("customers", "locked_until"):
        op.add_column("customers", sa.Column("locked_until", sa.DateTime(timezone=True)))

    # 2. customer_sessions (separate from admin_sessions).
    if not _has_table("customer_sessions"):
        op.create_table(
            "customer_sessions",
            sa.Column("id", PK, primary_key=True, autoincrement=True),
            sa.Column("public_id", sa.CHAR(26), nullable=False),
            sa.Column(
                "customer_id",
                PK,
                sa.ForeignKey("customers.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("jti", sa.String(64), nullable=False),
            sa.Column("token_family_id", sa.String(64), nullable=False),
            sa.Column("ip_address", sa.String(64), nullable=True),
            sa.Column("user_agent", sa.String(255), nullable=True),
            sa.Column("device_label", sa.String(120), nullable=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("replaced_by_jti", sa.String(64), nullable=True),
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
            sa.UniqueConstraint("public_id", name="uq_customer_sessions_public_id"),
            sa.UniqueConstraint("jti", name="uq_customer_sessions_jti"),
            mysql_engine="InnoDB",
            mysql_charset="utf8mb4",
            mysql_collate="utf8mb4_0900_ai_ci",
        )
        op.create_index(
            "ix_customer_sessions_cust_revoked",
            "customer_sessions",
            ["customer_id", "revoked_at"],
        )
        op.create_index("ix_customer_sessions_family", "customer_sessions", ["token_family_id"])

    # 3. login_codes (hashed 6-digit OTP + magic link token).
    if not _has_table("login_codes"):
        op.create_table(
            "login_codes",
            sa.Column("id", PK, primary_key=True, autoincrement=True),
            sa.Column("email", sa.String(254), nullable=False),
            sa.Column("code_hash", sa.CHAR(64), nullable=False),
            sa.Column("magic_token_hash", sa.CHAR(64), nullable=False),
            sa.Column("attempts", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("ip_address", sa.String(64), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.UniqueConstraint("magic_token_hash", name="uq_login_codes_magic_hash"),
            mysql_engine="InnoDB",
            mysql_charset="utf8mb4",
            mysql_collate="utf8mb4_0900_ai_ci",
        )
        op.create_index("ix_login_codes_email_created", "login_codes", ["email", "created_at"])

    # 4. shortlists and shortlist_items.
    if not _has_table("shortlists"):
        op.create_table(
            "shortlists",
            sa.Column("id", PK, primary_key=True, autoincrement=True),
            sa.Column("public_id", sa.CHAR(26), nullable=False),
            sa.Column(
                "customer_id",
                PK,
                sa.ForeignKey("customers.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("name", sa.String(120), nullable=False, server_default="My Shortlist"),
            sa.Column("share_token", sa.String(64), nullable=True),
            sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("0")),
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
            sa.UniqueConstraint("public_id", name="uq_shortlists_public_id"),
            sa.UniqueConstraint("share_token", name="uq_shortlists_share_token"),
            mysql_engine="InnoDB",
            mysql_charset="utf8mb4",
            mysql_collate="utf8mb4_0900_ai_ci",
        )
        op.create_index("ix_shortlists_customer_id", "shortlists", ["customer_id"])

    if not _has_table("shortlist_items"):
        op.create_table(
            "shortlist_items",
            sa.Column("id", PK, primary_key=True, autoincrement=True),
            sa.Column(
                "shortlist_id",
                PK,
                sa.ForeignKey("shortlists.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "product_id",
                PK,
                sa.ForeignKey("products.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "variant_id",
                PK,
                sa.ForeignKey("product_variants.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.UniqueConstraint("shortlist_id", "product_id", name="uq_shortlist_product"),
            mysql_engine="InnoDB",
            mysql_charset="utf8mb4",
            mysql_collate="utf8mb4_0900_ai_ci",
        )

    # 5. back_in_stock_requests.
    if not _has_table("back_in_stock_requests"):
        op.create_table(
            "back_in_stock_requests",
            sa.Column("id", PK, primary_key=True, autoincrement=True),
            sa.Column("public_id", sa.CHAR(26), nullable=False),
            sa.Column(
                "customer_id",
                PK,
                sa.ForeignKey("customers.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("email", sa.String(254), nullable=False),
            sa.Column(
                "product_id",
                PK,
                sa.ForeignKey("products.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "variant_id",
                PK,
                sa.ForeignKey("product_variants.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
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
            sa.UniqueConstraint("public_id", name="uq_back_in_stock_public_id"),
            mysql_engine="InnoDB",
            mysql_charset="utf8mb4",
            mysql_collate="utf8mb4_0900_ai_ci",
        )
        op.create_index(
            "ix_bis_customer_status", "back_in_stock_requests", ["customer_id", "status"]
        )
        op.create_index("ix_bis_product_status", "back_in_stock_requests", ["product_id", "status"])

    # 6. data_export_requests.
    if not _has_table("data_export_requests"):
        op.create_table(
            "data_export_requests",
            sa.Column("id", PK, primary_key=True, autoincrement=True),
            sa.Column("public_id", sa.CHAR(26), nullable=False),
            sa.Column(
                "customer_id",
                PK,
                sa.ForeignKey("customers.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("status", sa.String(32), nullable=False, server_default="ready"),
            sa.Column("payload_json", sa.JSON(), nullable=True),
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
            sa.UniqueConstraint("public_id", name="uq_data_export_public_id"),
            mysql_engine="InnoDB",
            mysql_charset="utf8mb4",
            mysql_collate="utf8mb4_0900_ai_ci",
        )
        op.create_index(
            "ix_data_export_customer_created",
            "data_export_requests",
            ["customer_id", "created_at"],
        )

    # 7. customer_security_events (separate from admin audit_log).
    if not _has_table("customer_security_events"):
        op.create_table(
            "customer_security_events",
            sa.Column("id", PK, primary_key=True, autoincrement=True),
            sa.Column(
                "customer_id",
                PK,
                sa.ForeignKey("customers.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("event_type", sa.String(64), nullable=False),
            sa.Column("ip_address", sa.String(64), nullable=True),
            sa.Column("user_agent", sa.String(255), nullable=True),
            sa.Column("detail_json", sa.JSON(), nullable=True),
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
        op.create_index(
            "ix_cust_sec_events_cust_created",
            "customer_security_events",
            ["customer_id", "created_at"],
        )
        op.create_index("ix_cust_sec_events_type", "customer_security_events", ["event_type"])


def downgrade() -> None:
    for tbl in (
        "customer_security_events",
        "data_export_requests",
        "back_in_stock_requests",
        "shortlist_items",
        "shortlists",
        "login_codes",
        "customer_sessions",
    ):
        if _has_table(tbl):
            op.drop_table(tbl)

    for col in (
        "locked_until",
        "failed_login_attempts",
        "consent_version",
        "marketing_consent_at",
        "email_verified_at",
    ):
        if _has_column("customers", col):
            op.drop_column("customers", col)
    op.execute("UPDATE customers SET phone = '' WHERE phone IS NULL")
    op.execute("ALTER TABLE customers MODIFY COLUMN phone VARCHAR(24) NOT NULL")
