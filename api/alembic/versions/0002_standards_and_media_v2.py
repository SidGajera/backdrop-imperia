"""Part B & C standards: ULID public_ids, media_variants, product_media, lookups, telemetry.

Revision ID: 0002_standards_and_media_v2
Revises: 0001_initial_schema
Create Date: 2026-12-20 15:40:00.000000
"""

import hashlib
import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op
from app.core.ulid import generate_ulid
from sqlalchemy.dialects.mysql import BIGINT as MySQLBigInt

revision: str = "0002_standards_and_media_v2"
down_revision: str | None = "0001_initial_schema"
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


def _is_mysql() -> bool:
    return op.get_bind().dialect.name == "mysql"


def _slugify(raw: str) -> str:
    out = "".join(ch.lower() if ch.isalnum() else "-" for ch in raw.strip())
    while "--" in out:
        out = out.replace("--", "-")
    return out.strip("-")[:64] or "general"


def _upgrade_mysql_unsigned_and_collation(conn: sa.Connection) -> None:
    """Convert existing tables to utf8mb4_0900_ai_ci and BIGINT UNSIGNED PK/FKs."""
    existing_tables = [
        "users",
        "collections",
        "products",
        "product_variants",
        "product_collections",
        "media_assets",
        "customers",
        "addresses",
        "carts",
        "cart_items",
        "coupons",
        "orders",
        "order_items",
        "payments",
        "reviews",
        "studio_set_enquiries",
        "custom_enquiries",
        "contact_messages",
        "redirects",
        "audit_log",
    ]
    fk_rows = conn.execute(
        sa.text(
            """
            SELECT kcu.TABLE_NAME, kcu.CONSTRAINT_NAME, kcu.COLUMN_NAME,
                   kcu.REFERENCED_TABLE_NAME, kcu.REFERENCED_COLUMN_NAME,
                   rc.DELETE_RULE
            FROM information_schema.KEY_COLUMN_USAGE kcu
            JOIN information_schema.REFERENTIAL_CONSTRAINTS rc
              ON rc.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
             AND rc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
             AND rc.TABLE_NAME = kcu.TABLE_NAME
            WHERE kcu.TABLE_SCHEMA = DATABASE()
              AND kcu.REFERENCED_TABLE_NAME IS NOT NULL
            ORDER BY kcu.TABLE_NAME, kcu.CONSTRAINT_NAME
            """
        )
    ).fetchall()

    conn.execute(sa.text("SET FOREIGN_KEY_CHECKS = 0"))
    try:
        # Drop existing FKs so MySQL 8.4/26.10 allows changing PK/FK signedness (ERROR 3780).
        for tbl, cname, *_ in fk_rows:
            conn.execute(sa.text(f"ALTER TABLE `{tbl}` DROP FOREIGN KEY `{cname}`"))

        for tbl in existing_tables:
            conn.execute(
                sa.text(
                    f"ALTER TABLE `{tbl}` CONVERT TO CHARACTER SET utf8mb4 "
                    "COLLATE utf8mb4_0900_ai_ci"
                )
            )
        # Convert auto-increment primary keys and FK columns to BIGINT UNSIGNED
        unsigned_pk_tables = [t for t in existing_tables if t != "product_collections"]
        for tbl in unsigned_pk_tables:
            conn.execute(
                sa.text(f"ALTER TABLE `{tbl}` MODIFY `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT")
            )
        fk_mods = [
            ("product_variants", "product_id", "NOT NULL"),
            ("product_collections", "product_id", "NOT NULL"),
            ("product_collections", "collection_id", "NOT NULL"),
            ("media_assets", "product_id", "NULL"),
            ("addresses", "customer_id", "NOT NULL"),
            ("carts", "customer_id", "NULL"),
            ("cart_items", "cart_id", "NOT NULL"),
            ("cart_items", "product_id", "NOT NULL"),
            ("cart_items", "variant_id", "NOT NULL"),
            ("orders", "customer_id", "NULL"),
            ("orders", "coupon_id", "NULL"),
            ("order_items", "order_id", "NOT NULL"),
            ("order_items", "product_id", "NULL"),
            ("order_items", "variant_id", "NULL"),
            ("payments", "order_id", "NOT NULL"),
            ("reviews", "product_id", "NOT NULL"),
            ("reviews", "customer_id", "NOT NULL"),
            ("reviews", "order_id", "NOT NULL"),
            ("audit_log", "actor_user_id", "NULL"),
        ]
        for tbl, col, nullability in fk_mods:
            conn.execute(
                sa.text(f"ALTER TABLE `{tbl}` MODIFY `{col}` BIGINT UNSIGNED {nullability}")
            )

        # Recreate all dropped foreign keys with their original ON DELETE rules.
        for tbl, cname, col, ref_tbl, ref_col, delete_rule in fk_rows:
            rule = delete_rule if delete_rule in {"CASCADE", "SET NULL", "RESTRICT"} else "RESTRICT"
            conn.execute(
                sa.text(
                    f"ALTER TABLE `{tbl}` ADD CONSTRAINT `{cname}` "
                    f"FOREIGN KEY (`{col}`) REFERENCES `{ref_tbl}` (`{ref_col}`) "
                    f"ON DELETE {rule}"
                )
            )
    finally:
        conn.execute(sa.text("SET FOREIGN_KEY_CHECKS = 1"))


def _add_public_id_and_backfill(conn: sa.Connection, table_name: str) -> None:
    op.add_column(table_name, sa.Column("public_id", sa.CHAR(26), nullable=True))
    if context.is_offline_mode():
        return
    rows = conn.execute(
        sa.text(f"SELECT id FROM `{table_name}` WHERE public_id IS NULL")
    ).fetchall()
    for (row_id,) in rows:
        conn.execute(
            sa.text(f"UPDATE `{table_name}` SET public_id = :pid WHERE id = :id"),
            {"pid": generate_ulid(), "id": row_id},
        )
    if _is_mysql():
        conn.execute(sa.text(f"ALTER TABLE `{table_name}` MODIFY `public_id` CHAR(26) NOT NULL"))
    op.create_index(f"uq_{table_name}_public_id", table_name, ["public_id"], unique=True)


def upgrade() -> None:
    conn = op.get_bind()
    is_mysql = _is_mysql()

    if is_mysql and not context.is_offline_mode():
        _upgrade_mysql_unsigned_and_collation(conn)

    # 1. Lookup tables + join tables (replacing free-text occasion/style over time)
    op.create_table(
        "occasions",
        sa.Column("id", PK_TYPE, primary_key=True, autoincrement=True),
        sa.Column("slug", sa.String(64), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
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
    op.create_index("ix_occasions_slug", "occasions", ["slug"], unique=True)

    op.create_table(
        "styles",
        sa.Column("id", PK_TYPE, primary_key=True, autoincrement=True),
        sa.Column("slug", sa.String(64), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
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
    op.create_index("ix_styles_slug", "styles", ["slug"], unique=True)

    op.create_table(
        "product_occasions",
        sa.Column(
            "product_id",
            PK_TYPE,
            sa.ForeignKey("products.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "occasion_id",
            PK_TYPE,
            sa.ForeignKey("occasions.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        **MYSQL_ARGS,
    )
    op.create_index("ix_product_occasions_occasion_id", "product_occasions", ["occasion_id"])

    op.create_table(
        "product_styles",
        sa.Column(
            "product_id",
            PK_TYPE,
            sa.ForeignKey("products.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "style_id",
            PK_TYPE,
            sa.ForeignKey("styles.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        **MYSQL_ARGS,
    )
    op.create_index("ix_product_styles_style_id", "product_styles", ["style_id"])

    # 2. New media_variants & product_media tables
    op.create_table(
        "media_variants",
        sa.Column("id", PK_TYPE, primary_key=True, autoincrement=True),
        sa.Column(
            "asset_id",
            PK_TYPE,
            sa.ForeignKey("media_assets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "variant",
            sa.Enum(
                "320w", "640w", "960w", "1280w", "1920w", "poster", "mp4",
                name="media_variant_name",
            ),
            nullable=False,
        ),
        sa.Column(
            "format",
            sa.Enum("avif", "webp", "mp4", name="media_format"),
            nullable=False,
        ),
        sa.Column("storage_key", sa.String(512), nullable=False),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("bytes", PK_TYPE, nullable=True),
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
        sa.UniqueConstraint("asset_id", "variant", "format", name="uq_media_variant_asset_var_fmt"),
        **MYSQL_ARGS,
    )
    op.create_index("ix_media_variants_asset_id", "media_variants", ["asset_id"])

    op.create_table(
        "product_media",
        sa.Column(
            "product_id",
            PK_TYPE,
            sa.ForeignKey("products.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "asset_id",
            PK_TYPE,
            sa.ForeignKey("media_assets.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.false()),
        **MYSQL_ARGS,
    )
    op.create_index("ix_product_media_product_sort", "product_media", ["product_id", "sort_order"])
    op.create_index("ix_product_media_asset_id", "product_media", ["asset_id"])

    # 3. High-volume append-only telemetry tables
    op.create_table(
        "analytics_events",
        sa.Column("id", PK_TYPE, primary_key=True, autoincrement=True),
        sa.Column("event_id", sa.String(64), nullable=False),
        sa.Column("event_name", sa.String(64), nullable=False),
        sa.Column("source_url", sa.String(512), nullable=True),
        sa.Column("consent_granted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("ga4_status", sa.String(32), nullable=True),
        sa.Column("meta_capi_status", sa.String(32), nullable=True),
        sa.Column("payload_json", sa.JSON(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        **MYSQL_ARGS,
    )
    op.create_index("ix_analytics_events_created_at", "analytics_events", ["created_at"])
    op.create_index(
        "ix_analytics_events_name_created", "analytics_events", ["event_name", "created_at"]
    )
    op.create_index("ix_analytics_events_event_id", "analytics_events", ["event_id"])

    op.create_table(
        "notifications",
        sa.Column("id", PK_TYPE, primary_key=True, autoincrement=True),
        sa.Column("channel", sa.String(32), nullable=False),
        sa.Column("recipient", sa.String(254), nullable=False),
        sa.Column("template_name", sa.String(80), nullable=False),
        sa.Column("entity_type", sa.String(64), nullable=True),
        sa.Column("entity_id", sa.String(64), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        **MYSQL_ARGS,
    )
    op.create_index("ix_notifications_created_at", "notifications", ["created_at"])
    op.create_index("ix_notifications_channel_status", "notifications", ["channel", "status"])

    # 4. Add public_id (ULID) + soft delete deleted_at columns
    for tbl in ("collections", "products", "media_assets", "orders", "customers", "users"):
        _add_public_id_and_backfill(conn, tbl)
    for tbl in ("collections", "products", "media_assets", "orders", "customers"):
        op.add_column(tbl, sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))

    # 5. Denormalized counters on products
    op.add_column(
        "products", sa.Column("review_count", sa.Integer(), nullable=False, server_default="0")
    )
    op.add_column(
        "products",
        sa.Column("rating_average", sa.Numeric(3, 2), nullable=False, server_default="0.00"),
    )
    op.add_column(
        "products", sa.Column("order_count", sa.Integer(), nullable=False, server_default="0")
    )

    # 6. Media v2 columns on media_assets
    op.add_column("media_assets", sa.Column("storage_key", sa.String(512), nullable=True))
    op.add_column(
        "media_assets",
        sa.Column(
            "kind",
            sa.Enum("image", "video", name="media_kind"),
            nullable=False,
            server_default="image",
        ),
    )
    op.add_column("media_assets", sa.Column("mime", sa.String(64), nullable=True))
    op.add_column("media_assets", sa.Column("bytes", PK_TYPE, nullable=True))
    op.add_column("media_assets", sa.Column("checksum_sha256", sa.CHAR(64), nullable=True))
    op.add_column("media_assets", sa.Column("blur_hash", sa.Text(), nullable=True))
    op.create_index("ix_media_assets_storage_key", "media_assets", ["storage_key"])
    op.create_index(
        "ix_media_assets_checksum_sha256", "media_assets", ["checksum_sha256"], unique=True
    )

    # 7. Data migration: backfill media_assets, media_variants, product_media
    if context.is_offline_mode():
        media_rows = []
    else:
        media_rows = conn.execute(
            sa.text(
                "SELECT id, object_key, asset_type, mime_type, blur_data_url, variants_json, "
                "product_id, sort_order FROM media_assets"
            )
        ).fetchall()
    seen_primary: set[int] = set()
    for (
        m_id,
        obj_key,
        asset_type,
        mime_type,
        blur_data_url,
        variants_json,
        product_id,
        sort_order,
    ) in media_rows:
        clean_key = (obj_key or "").lstrip("/")
        rel_key = clean_key[len("media/") :] if clean_key.startswith("media/") else clean_key
        checksum = hashlib.sha256(f"legacy:{m_id}:{rel_key}".encode()).hexdigest()
        kind = "video" if (asset_type or "").lower() == "video" else "image"
        conn.execute(
            sa.text(
                "UPDATE media_assets SET storage_key = :sk, kind = :kind, mime = :mime, "
                "blur_hash = :bh, checksum_sha256 = :cs WHERE id = :id"
            ),
            {
                "sk": rel_key,
                "kind": kind,
                "mime": mime_type,
                "bh": blur_data_url,
                "cs": checksum,
                "id": m_id,
            },
        )
        # Backfill product_media join table
        if product_id is not None:
            is_primary = product_id not in seen_primary
            seen_primary.add(product_id)
            exists = conn.execute(
                sa.text(
                    "SELECT 1 FROM product_media WHERE product_id = :pid AND asset_id = :aid"
                ),
                {"pid": product_id, "aid": m_id},
            ).fetchone()
            if not exists:
                conn.execute(
                    sa.text(
                        "INSERT INTO product_media (product_id, asset_id, sort_order, is_primary) "
                        "VALUES (:pid, :aid, :so, :prim)"
                    ),
                    {
                        "pid": product_id,
                        "aid": m_id,
                        "so": int(sort_order or 0),
                        "prim": is_primary,
                    },
                )
        # Backfill media_variants child rows from variants_json
        if variants_json:
            parsed = (
                json.loads(variants_json) if isinstance(variants_json, str) else variants_json
            )
            if isinstance(parsed, dict):
                for width_str, entry in parsed.items():
                    if not isinstance(entry, dict):
                        continue
                    var_name = f"{width_str}w"
                    if var_name not in {"320w", "640w", "960w", "1280w", "1920w"}:
                        continue
                    w_val = entry.get("width")
                    h_val = entry.get("height")
                    for fmt in ("webp", "avif"):
                        fmt_obj = entry.get(fmt)
                        if not isinstance(fmt_obj, dict) or not fmt_obj.get("key"):
                            continue
                        vk = str(fmt_obj["key"]).lstrip("/")
                        if vk.startswith("media/"):
                            vk = vk[len("media/") :]
                        exists_v = conn.execute(
                            sa.text(
                                "SELECT 1 FROM media_variants "
                                "WHERE asset_id = :aid AND variant = :var AND format = :fmt"
                            ),
                            {"aid": m_id, "var": var_name, "fmt": fmt},
                        ).fetchone()
                        if not exists_v:
                            conn.execute(
                                sa.text(
                                    "INSERT INTO media_variants "
                                    "(asset_id, variant, format, storage_key, "
                                    "width, height, bytes) "
                                    "VALUES (:aid, :var, :fmt, :sk, :w, :h, :b)"
                                ),
                                {
                                    "aid": m_id,
                                    "var": var_name,
                                    "fmt": fmt,
                                    "sk": vk,
                                    "w": w_val,
                                    "h": h_val,
                                    "b": fmt_obj.get("bytes"),
                                },
                            )

    # 8. Data migration: backfill occasions, styles, product_occasions, product_styles
    prod_rows = (
        []
        if context.is_offline_mode()
        else conn.execute(sa.text("SELECT id, occasion, style FROM products")).fetchall()
    )
    occasion_ids: dict[str, int] = {}
    style_ids: dict[str, int] = {}
    for pid, occ, sty in prod_rows:
        if occ and str(occ).strip():
            occ_name = str(occ).strip()
            occ_slug = _slugify(occ_name)
            if occ_slug not in occasion_ids:
                existing_o = conn.execute(
                    sa.text("SELECT id FROM occasions WHERE slug = :s"), {"s": occ_slug}
                ).fetchone()
                if existing_o:
                    occasion_ids[occ_slug] = int(existing_o[0])
                else:
                    conn.execute(
                        sa.text(
                            "INSERT INTO occasions (slug, name, sort_order) VALUES (:s, :n, :so)"
                        ),
                        {"s": occ_slug, "n": occ_name, "so": len(occasion_ids) + 1},
                    )
                    occasion_ids[occ_slug] = int(
                        conn.execute(
                            sa.text("SELECT id FROM occasions WHERE slug = :s"), {"s": occ_slug}
                        ).scalar_one()
                    )
            conn.execute(
                sa.text(
                    "INSERT INTO product_occasions (product_id, occasion_id) "
                    "VALUES (:pid, :oid)"
                ),
                {"pid": pid, "oid": occasion_ids[occ_slug]},
            )
        if sty and str(sty).strip():
            sty_name = str(sty).strip()
            sty_slug = _slugify(sty_name)
            if sty_slug not in style_ids:
                existing_s = conn.execute(
                    sa.text("SELECT id FROM styles WHERE slug = :s"), {"s": sty_slug}
                ).fetchone()
                if existing_s:
                    style_ids[sty_slug] = int(existing_s[0])
                else:
                    conn.execute(
                        sa.text(
                            "INSERT INTO styles (slug, name, sort_order) VALUES (:s, :n, :so)"
                        ),
                        {"s": sty_slug, "n": sty_name, "so": len(style_ids) + 1},
                    )
                    style_ids[sty_slug] = int(
                        conn.execute(
                            sa.text("SELECT id FROM styles WHERE slug = :s"), {"s": sty_slug}
                        ).scalar_one()
                    )
            conn.execute(
                sa.text(
                    "INSERT INTO product_styles (product_id, style_id) VALUES (:pid, :sid)"
                ),
                {"pid": pid, "sid": style_ids[sty_slug]},
            )

    # 9. Composite indexes matching real query patterns
    op.create_index(
        "ix_products_status_featured_created",
        "products",
        ["status", "is_featured", "created_at"],
    )
    op.create_index(
        "ix_product_variants_product_size",
        "product_variants",
        ["product_id", "size_label"],
    )
    op.create_index(
        "ix_product_collections_collection_id",
        "product_collections",
        ["collection_id"],
    )
    op.create_index(
        "ix_orders_customer_created",
        "orders",
        ["customer_id", "created_at"],
    )
    op.create_index(
        "ix_orders_status_created",
        "orders",
        ["status", "created_at"],
    )

    # 10. Tighten status columns to ENUM on MySQL
    if is_mysql:
        conn.execute(
            sa.text(
                "ALTER TABLE `collections` MODIFY `status` "
                "ENUM('draft','published','archived') NOT NULL DEFAULT 'draft'"
            )
        )
        conn.execute(
            sa.text(
                "ALTER TABLE `products` MODIFY `status` "
                "ENUM('draft','published','archived') NOT NULL DEFAULT 'draft'"
            )
        )
        conn.execute(
            sa.text(
                "ALTER TABLE `product_variants` MODIFY `status` "
                "ENUM('active','inactive') NOT NULL DEFAULT 'active'"
            )
        )
        conn.execute(
            sa.text(
                "ALTER TABLE `media_assets` MODIFY `status` "
                "ENUM('pending','processing','ready','failed') NOT NULL DEFAULT 'pending'"
            )
        )


def downgrade() -> None:
    if _is_mysql():
        conn = op.get_bind()
        for tbl, default in (
            ("collections", "draft"),
            ("products", "draft"),
            ("product_variants", "active"),
            ("media_assets", "pending"),
        ):
            conn.execute(
                sa.text(
                    f"ALTER TABLE `{tbl}` MODIFY `status` VARCHAR(32) NOT NULL DEFAULT '{default}'"
                )
            )

    op.drop_index("ix_orders_status_created", table_name="orders")
    op.drop_index("ix_orders_customer_created", table_name="orders")
    op.drop_index("ix_product_collections_collection_id", table_name="product_collections")
    op.drop_index("ix_product_variants_product_size", table_name="product_variants")
    op.drop_index("ix_products_status_featured_created", table_name="products")

    op.drop_index("ix_media_assets_checksum_sha256", table_name="media_assets")
    op.drop_index("ix_media_assets_storage_key", table_name="media_assets")
    for col in ("blur_hash", "checksum_sha256", "bytes", "mime", "kind", "storage_key"):
        op.drop_column("media_assets", col)

    for col in ("order_count", "rating_average", "review_count"):
        op.drop_column("products", col)

    for tbl in ("collections", "products", "media_assets", "orders", "customers"):
        op.drop_column(tbl, "deleted_at")

    for tbl in ("collections", "products", "media_assets", "orders", "customers", "users"):
        op.drop_index(f"uq_{tbl}_public_id", table_name=tbl)
        op.drop_column(tbl, "public_id")

    op.drop_table("notifications")
    op.drop_table("analytics_events")
    op.drop_table("product_media")
    op.drop_table("media_variants")
    op.drop_table("product_styles")
    op.drop_table("product_occasions")
    op.drop_table("styles")
    op.drop_table("occasions")
