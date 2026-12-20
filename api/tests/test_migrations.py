from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect
from sqlalchemy.engine import Engine

EXPECTED_TABLES = {
    "users",
    "products",
    "product_variants",
    "collections",
    "product_collections",
    "media_assets",
    "customers",
    "addresses",
    "carts",
    "cart_items",
    "orders",
    "order_items",
    "payments",
    "coupons",
    "reviews",
    "studio_set_enquiries",
    "custom_enquiries",
    "contact_messages",
    "redirects",
    "audit_log",
}

EXPECTED_INDEXES = {
    "products": {"ix_products_slug", "ix_products_status", "ix_products_created_at"},
    "product_variants": {
        "ix_product_variants_sku",
        "ix_product_variants_status",
        "ix_product_variants_created_at",
    },
    "collections": {
        "ix_collections_slug",
        "ix_collections_status",
        "ix_collections_created_at",
    },
    "orders": {"ix_orders_status", "ix_orders_created_at"},
    "payments": {"ix_payments_status", "ix_payments_created_at", "ix_payments_idempotency_key"},
    "reviews": {"ix_reviews_status", "ix_reviews_created_at"},
    "audit_log": {"ix_audit_log_created_at"},
    "redirects": {"ix_redirects_from_path", "ix_redirects_status", "ix_redirects_created_at"},
}


def test_alembic_upgrade_and_downgrade(alembic_config: Config, sqlite_engine: Engine) -> None:
    command.upgrade(alembic_config, "head")

    inspector = inspect(sqlite_engine)
    tables = set(inspector.get_table_names())
    assert EXPECTED_TABLES.issubset(tables)

    for table_name, required_idx in EXPECTED_INDEXES.items():
        actual_idx = {
            idx["name"] for idx in inspector.get_indexes(table_name) if idx["name"] is not None
        }
        missing = required_idx - actual_idx
        assert not missing, f"Table {table_name} missing indexes: {missing}"

    command.downgrade(alembic_config, "base")
    inspector_after = inspect(sqlite_engine)
    remaining = set(inspector_after.get_table_names()) - {"alembic_version"}
    assert remaining == set()


def test_mysql_offline_sql_generation(capsys: pytest.CaptureFixture[str]) -> None:
    api_dir = Path(__file__).resolve().parent.parent
    cfg = Config(str(api_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(api_dir / "alembic"))
    cfg.set_main_option("sqlalchemy.url", "mysql+pymysql://u:p@localhost:3306/backdrop")

    command.upgrade(cfg, "head", sql=True)
    sql_output = capsys.readouterr().out

    for table in EXPECTED_TABLES:
        assert f"CREATE TABLE {table} (" in sql_output
    assert "utf8mb4_unicode_ci" in sql_output
    assert "CURRENT_TIMESTAMP" in sql_output
    assert "(CURRENT_TIMESTAMP)" not in sql_output
    assert "CREATE FULLTEXT INDEX ix_products_fulltext" in sql_output
