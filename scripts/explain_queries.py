#!/usr/bin/env python3
"""Seed 50,000 products and 500,000 orders into a temporary MySQL database and EXPLAIN 15 queries.

Uses a separate database (`backdrop_bench` by default) so live dev data is never modified.
Fails (exit 1) if any query performs a full table scan (`type == 'ALL'`) on large tables
or executes slower than 50 ms.

Usage:
    api/.venv/bin/python scripts/explain_queries.py
    api/.venv/bin/python scripts/explain_queries.py --products 50000 --orders 500000
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path
from urllib.parse import quote_plus

from sqlalchemy import create_engine, text

REPO_ROOT = Path(__file__).resolve().parent.parent
API_DIR = REPO_ROOT / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))


def load_env_map() -> dict[str, str]:
    env_map: dict[str, str] = {}
    env_path = REPO_ROOT / ".env"
    if env_path.is_file():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env_map[k.strip()] = v.strip()
    return env_map


def build_root_url(env_map: dict[str, str], db_name: str | None = None) -> str:
    host = os.getenv("MYSQL_HOST", env_map.get("MYSQL_HOST", "localhost"))
    port = os.getenv("MYSQL_PORT", env_map.get("MYSQL_PORT", "3306"))
    pw = quote_plus(os.getenv("MYSQL_ROOT_PASSWORD", env_map.get("MYSQL_ROOT_PASSWORD", "")))
    user = os.getenv("MYSQL_ADMIN_USER", "root")
    suffix = f"/{db_name}" if db_name else ""
    return f"mysql+pymysql://{user}:{pw}@{host}:{port}{suffix}?charset=utf8mb4"


def create_bench_schema(conn) -> None:  # type: ignore[no-untyped-def]
    ddl = [
        """
        CREATE TABLE collections (
            id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
            public_id CHAR(26) NOT NULL,
            slug VARCHAR(180) NOT NULL,
            status ENUM('draft','published','archived') NOT NULL DEFAULT 'published',
            UNIQUE KEY uq_col_slug (slug),
            UNIQUE KEY uq_col_pid (public_id)
        ) ENGINE=InnoDB COLLATE=utf8mb4_0900_ai_ci
        """,
        """
        CREATE TABLE products (
            id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
            public_id CHAR(26) NOT NULL,
            slug VARCHAR(180) NOT NULL,
            name VARCHAR(200) NOT NULL,
            short_description VARCHAR(500) NOT NULL,
            description TEXT,
            starting_price_paise INT NOT NULL,
            is_featured TINYINT(1) NOT NULL DEFAULT 0,
            primary_media_id BIGINT UNSIGNED NULL,
            status ENUM('draft','published','archived') NOT NULL DEFAULT 'published',
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uq_prod_slug (slug),
            UNIQUE KEY uq_prod_pid (public_id),
            KEY ix_prod_status_feat_created (status, is_featured, created_at),
            KEY ix_prod_price (starting_price_paise),
            KEY ix_prod_primary_media_id (primary_media_id),
            FULLTEXT KEY ix_prod_ft (name, short_description, description)
        ) ENGINE=InnoDB COLLATE=utf8mb4_0900_ai_ci
        """,
        """
        CREATE TABLE product_collections (
            product_id BIGINT UNSIGNED NOT NULL,
            collection_id BIGINT UNSIGNED NOT NULL,
            PRIMARY KEY (product_id, collection_id),
            KEY ix_pc_col_prod (collection_id, product_id)
        ) ENGINE=InnoDB COLLATE=utf8mb4_0900_ai_ci
        """,
        """
        CREATE TABLE product_variants (
            id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
            product_id BIGINT UNSIGNED NOT NULL,
            sku VARCHAR(64) NOT NULL,
            size_label VARCHAR(40) NOT NULL,
            price_paise INT NOT NULL,
            UNIQUE KEY uq_pv_sku (sku),
            KEY ix_pv_prod_size (product_id, size_label)
        ) ENGINE=InnoDB COLLATE=utf8mb4_0900_ai_ci
        """,
        """
        CREATE TABLE media_assets (
            id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
            public_id CHAR(26) NOT NULL,
            storage_key VARCHAR(255) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
            checksum_sha256 CHAR(64) NOT NULL,
            UNIQUE KEY uq_ma_pid (public_id),
            UNIQUE KEY uq_ma_storage_key (storage_key),
            UNIQUE KEY uq_ma_cs (checksum_sha256)
        ) ENGINE=InnoDB COLLATE=utf8mb4_0900_ai_ci
        """,
        """
        CREATE TABLE media_variants (
            id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
            asset_id BIGINT UNSIGNED NOT NULL,
            variant ENUM('320w','640w','960w','1280w','1920w','poster','mp4') NOT NULL,
            format ENUM('avif','webp','mp4') NOT NULL,
            storage_key VARCHAR(255) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
            UNIQUE KEY uq_mv_asset_var_fmt (asset_id, variant, format),
            UNIQUE KEY uq_mv_storage_key (storage_key)
        ) ENGINE=InnoDB COLLATE=utf8mb4_0900_ai_ci
        """,
        """
        CREATE TABLE product_media (
            product_id BIGINT UNSIGNED NOT NULL,
            asset_id BIGINT UNSIGNED NOT NULL,
            sort_order INT NOT NULL DEFAULT 0,
            is_primary TINYINT(1) NOT NULL DEFAULT 0,
            PRIMARY KEY (product_id, asset_id),
            KEY ix_pm_prod_sort (product_id, sort_order)
        ) ENGINE=InnoDB COLLATE=utf8mb4_0900_ai_ci
        """,
        """
        CREATE TABLE orders (
            id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
            public_id CHAR(26) NOT NULL,
            order_number VARCHAR(40) NOT NULL,
            customer_id BIGINT UNSIGNED NOT NULL,
            status ENUM('pending','paid','printing','shipped','delivered','cancelled') NOT NULL,
            total_paise INT NOT NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uq_ord_num (order_number),
            UNIQUE KEY uq_ord_pid (public_id),
            KEY ix_ord_cust_created (customer_id, created_at),
            KEY ix_ord_status_created (status, created_at)
        ) ENGINE=InnoDB COLLATE=utf8mb4_0900_ai_ci
        """,
        """
        CREATE TABLE order_items (
            id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
            order_id BIGINT UNSIGNED NOT NULL,
            product_id BIGINT UNSIGNED NOT NULL,
            sku_snapshot VARCHAR(64) NOT NULL,
            qty INT NOT NULL,
            KEY ix_oi_order_id (order_id)
        ) ENGINE=InnoDB COLLATE=utf8mb4_0900_ai_ci
        """,
        """
        CREATE TABLE audit_log (
            id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
            action VARCHAR(64) NOT NULL,
            entity_type VARCHAR(64) NOT NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            KEY ix_al_created (created_at)
        ) ENGINE=InnoDB COLLATE=utf8mb4_0900_ai_ci
        """,
    ]
    for stmt in ddl:
        conn.execute(text(stmt))


def seed_bench_data(conn, n_products: int, n_orders: int) -> None:  # type: ignore[no-untyped-def]
    t0 = time.perf_counter()
    # Seed 5 collections
    conn.execute(
        text(
            "INSERT INTO collections (public_id, slug, status) VALUES "
            "('01BENCHCOL0000000000000001','newborn','published'),"
            "('01BENCHCOL0000000000000002','birthday','published'),"
            "('01BENCHCOL0000000000000003','maternity','published'),"
            "('01BENCHCOL0000000000000004','festival','published'),"
            "('01BENCHCOL0000000000000005','studio','published')"
        )
    )

    # Fast bulk insert using recursive CTE sequence helper table
    conn.execute(text("SET SESSION cte_max_recursion_depth = 600000"))
    conn.execute(
        text(
            f"""
            INSERT INTO products
                (public_id, slug, name, short_description, description,
                 starting_price_paise, is_featured, status, created_at)
            WITH RECURSIVE seq(n) AS (
                SELECT 1 UNION ALL SELECT n + 1 FROM seq WHERE n < {n_products}
            )
            SELECT
                CONCAT('01PROD', LPAD(n, 20, '0')),
                CONCAT('backdrop-', n),
                CONCAT(ELT((n % 5) + 1, 'Jungle', 'Boho', 'Maternity', 'Christmas', 'Castle'), ' Backdrop ', n),
                CONCAT('Washable matte fabric photography backdrop ', n),
                CONCAT('Printed to order in Surat on glare-free washable fabric design ', n),
                129900 + ((n % 5) * 10000),
                IF(n % 250 = 0, 1, 0),
                'published',
                DATE_SUB(UTC_TIMESTAMP(), INTERVAL (n % 365) DAY)
            FROM seq
            """
        )
    )
    conn.execute(
        text(
            """
            INSERT INTO product_collections (product_id, collection_id)
            SELECT id, (id % 5) + 1 FROM products
            """
        )
    )
    conn.execute(
        text(
            """
            INSERT INTO product_variants (product_id, sku, size_label, price_paise)
            SELECT id, CONCAT('SKU-', id, '-5X7'), '5 x 7 ft', starting_price_paise FROM products
            UNION ALL
            SELECT id, CONCAT('SKU-', id, '-8X8'), '8 x 8 ft', starting_price_paise + 50000 FROM products
            """
        )
    )
    conn.execute(
        text(
            """
            INSERT INTO media_assets (public_id, storage_key, checksum_sha256)
            SELECT CONCAT('01MED', LPAD(id, 21, '0')),
                   CONCAT('products/2026-12/bd-', id, '--backdrop-', id, '--2026-12-20/derived/backdrop-', id, '-01-1280w.webp'),
                   SHA2(CONCAT('asset-', id), 256)
            FROM products
            """
        )
    )
    conn.execute(
        text(
            "UPDATE products SET primary_media_id = id"
        )
    )
    # Seed 500,000 media variant rows (10 variants x 50,000 assets: 5 widths x 2 formats).
    for width in ("320w", "640w", "960w", "1280w", "1920w"):
        for fmt in ("avif", "webp"):
            conn.execute(
                text(
                    f"""
                    INSERT INTO media_variants (asset_id, variant, format, storage_key)
                    SELECT id, '{width}', '{fmt}',
                           CONCAT('products/2026-12/bd-', id, '--backdrop-', id, '--2026-12-20/derived/backdrop-', id, '-01-{width}.{fmt}')
                    FROM media_assets
                    """
                )
            )
    conn.execute(
        text(
            """
            INSERT INTO product_media (product_id, asset_id, sort_order, is_primary)
            SELECT id, id, 0, 1 FROM products
            """
        )
    )
    conn.execute(
        text(
            f"""
            INSERT INTO orders
                (public_id, order_number, customer_id, status, total_paise, created_at)
            WITH RECURSIVE seq(n) AS (
                SELECT 1 UNION ALL SELECT n + 1 FROM seq WHERE n < {n_orders}
            )
            SELECT
                CONCAT('01ORD', LPAD(n, 21, '0')),
                CONCAT('BI', LPAD(n, 10, '0')),
                (n % 50000) + 1,
                ELT((n % 6) + 1, 'pending','paid','printing','shipped','delivered','cancelled'),
                149900 + ((n % 4) * 20000),
                DATE_SUB(UTC_TIMESTAMP(), INTERVAL (n % 730) DAY)
            FROM seq
            """
        )
    )
    conn.execute(
        text(
            """
            INSERT INTO order_items (order_id, product_id, sku_snapshot, qty)
            SELECT id, ((id % 50000) + 1), CONCAT('SKU-', ((id % 50000) + 1), '-5X7'), 1
            FROM orders
            LIMIT 500000
            """
        )
    )
    conn.execute(
        text(
            """
            INSERT INTO audit_log (action, entity_type, created_at)
            SELECT 'update', 'order', created_at FROM orders LIMIT 50000
            """
        )
    )
    # Refresh optimizer stats
    for tbl in (
        "products",
        "product_collections",
        "product_variants",
        "media_assets",
        "media_variants",
        "product_media",
        "orders",
        "order_items",
        "audit_log",
    ):
        conn.execute(text(f"ANALYZE TABLE `{tbl}`"))
    print(f"Seeded {n_products:,} products and {n_orders:,} orders in {time.perf_counter()-t0:.1f}s.")


def main() -> int:
    parser = argparse.ArgumentParser(description="EXPLAIN benchmark on 50k products + 500k orders.")
    parser.add_argument("--db", default="backdrop_bench")
    parser.add_argument("--products", type=int, default=50_000)
    parser.add_argument("--orders", type=int, default=500_000)
    parser.add_argument("--keep", action="store_true", help="Keep benchmark DB after run.")
    args = parser.parse_args()

    env_map = load_env_map()
    admin_engine = create_engine(build_root_url(env_map), future=True, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        conn.execute(text(f"DROP DATABASE IF EXISTS `{args.db}`"))
        conn.execute(
            text(
                f"CREATE DATABASE `{args.db}` CHARACTER SET utf8mb4 "
                "COLLATE utf8mb4_0900_ai_ci"
            )
        )

    bench_engine = create_engine(build_root_url(env_map, args.db), future=True)
    failures: list[str] = []
    try:
        with bench_engine.begin() as conn:
            create_bench_schema(conn)
            seed_bench_data(conn, args.products, args.orders)

        queries: list[tuple[str, str, bool]] = [
            (
                "01 Product by slug",
                "SELECT id, public_id, slug, name, starting_price_paise FROM products WHERE slug = 'backdrop-25000'",
                False,
            ),
            (
                "02 Product by public_id",
                "SELECT id, slug, name FROM products WHERE public_id = '01PROD00000000000000025000'",
                False,
            ),
            (
                "03 Featured products listing",
                "SELECT id, slug, name FROM products WHERE status = 'published' AND is_featured = 1 ORDER BY created_at DESC LIMIT 8",
                False,
            ),
            (
                "04 Products in collection",
                "SELECT p.id, p.slug FROM product_collections pc JOIN products p ON p.id = pc.product_id WHERE pc.collection_id = 2 ORDER BY pc.product_id DESC LIMIT 24",
                False,
            ),
            (
                "05 Product variants by product+size",
                "SELECT sku, price_paise FROM product_variants WHERE product_id = 25000 AND size_label = '8 x 8 ft'",
                False,
            ),
            (
                "06 Variant lookup by SKU",
                "SELECT product_id, price_paise FROM product_variants WHERE sku = 'SKU-25000-5X7'",
                False,
            ),
            (
                "07 Product media gallery",
                "SELECT asset_id, sort_order FROM product_media WHERE product_id = 25000 ORDER BY sort_order ASC",
                False,
            ),
            (
                "08 Media variants by asset_id",
                "SELECT variant, format, storage_key FROM media_variants WHERE asset_id = 25000",
                False,
            ),
            (
                "09 FULLTEXT product search",
                "SELECT id, slug, name FROM products WHERE MATCH(name, short_description, description) AGAINST('+Jungle +25000' IN BOOLEAN MODE) LIMIT 20",
                False,
            ),
            (
                "10 Order by order_number",
                "SELECT id, public_id, status, total_paise FROM orders WHERE order_number = 'BI0000250000'",
                False,
            ),
            (
                "11 Orders for customer",
                "SELECT id, order_number, status, created_at FROM orders WHERE customer_id = 12345 ORDER BY created_at DESC LIMIT 20",
                False,
            ),
            (
                "12 Admin orders by status+date",
                "SELECT id, order_number, total_paise, created_at FROM orders WHERE status = 'paid' ORDER BY created_at DESC LIMIT 50",
                False,
            ),
            (
                "13 Admin orders keyset page",
                "SELECT id, order_number, status, total_paise FROM orders WHERE id < 499000 ORDER BY id DESC LIMIT 50",
                False,
            ),
            (
                "14 Order items for order",
                "SELECT product_id, sku_snapshot, qty FROM order_items WHERE order_id = 250000",
                False,
            ),
            (
                "15 Audit log keyset recent",
                "SELECT id, action, entity_type, created_at FROM audit_log WHERE created_at >= DATE_SUB(UTC_TIMESTAMP(), INTERVAL 7 DAY) ORDER BY created_at DESC LIMIT 50",
                False,
            ),
            (
                "16 Primary media via primary_media_id",
                "SELECT p.id, p.slug, ma.storage_key FROM products p JOIN media_assets ma ON ma.id = p.primary_media_id WHERE p.status = 'published' AND p.is_featured = 1 ORDER BY p.created_at DESC LIMIT 24",
                False,
            ),
            (
                "17 Full gallery by product",
                "SELECT pm.sort_order, ma.id, ma.storage_key FROM product_media pm JOIN media_assets ma ON ma.id = pm.asset_id WHERE pm.product_id = 25000 ORDER BY pm.sort_order ASC",
                False,
            ),
            (
                "18 Exact asset lookup by ascii_bin key",
                "SELECT id, storage_key FROM media_variants WHERE storage_key = 'products/2026-12/bd-25000--backdrop-25000--2026-12-20/derived/backdrop-25000-01-640w.avif'",
                False,
            ),
        ]

        print("\n=== EXPLAIN & LATENCY RESULTS (max 50.0 ms, no full table scan) ===")
        with bench_engine.connect() as conn:
            for label, sql, _ in queries:
                plan_rows = conn.execute(text(f"EXPLAIN FORMAT=TRADITIONAL {sql}")).mappings().all()
                access_types = [
                    str({k.lower(): v for k, v in r.items()}.get("type", "unknown"))
                    for r in plan_rows
                ]
                key_used = [
                    str({k.lower(): v for k, v in r.items()}.get("key", None))
                    for r in plan_rows
                ]
                # Warmup query once to fill InnoDB buffer pool, then measure median of 3 runs
                conn.execute(text(sql)).fetchall()
                timings: list[float] = []
                for _ in range(3):
                    t0 = time.perf_counter()
                    conn.execute(text(sql)).fetchall()
                    timings.append((time.perf_counter() - t0) * 1000.0)
                timings.sort()
                elapsed_ms = timings[1]
                has_full_scan = any(t == "ALL" for t in access_types)
                status = "PASS"
                if has_full_scan or elapsed_ms > 50.0:
                    status = "FAIL"
                    failures.append(f"{label}: type={access_types} key={key_used} time={elapsed_ms:.2f}ms")
                print(
                    f"[{status}] {label:<36} | type={','.join(access_types):<12} "
                    f"| key={','.join(key_used):<32} | {elapsed_ms:6.2f} ms"
                )
    finally:
        bench_engine.dispose()
        if not args.keep:
            with admin_engine.connect() as conn:
                conn.execute(text(f"DROP DATABASE IF EXISTS `{args.db}`"))
        admin_engine.dispose()

    if failures:
        print(f"\nFAIL: {len(failures)} query check(s) failed:")
        for f in failures:
            print(" ", f)
        return 1
    print("\nOK: All 18 EXPLAIN queries passed (0 full table scans, all <= 50 ms).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
