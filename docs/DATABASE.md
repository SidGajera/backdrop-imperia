# Database Architecture & Standards (MySQL 8.4+)

Backdrop Imperia runs on native **MySQL 8.4+ (InnoDB)** with **`utf8mb4_0900_ai_ci`** collation and all timestamps stored in **UTC**.

## 1. Core Standards
- **Primary keys:** `BIGINT UNSIGNED AUTO_INCREMENT` internally; never expose auto-increment IDs in public URLs or API contracts.
- **Public identifiers:** `public_id` (`CHAR(26)` ULID, unique index) on `products`, `collections`, `media_assets`, `orders`, `customers`, and `users`.
- **Soft deletes:** `deleted_at` (nullable UTC timestamp) on `products`, `collections`, `media_assets`, `orders`, and `customers`.
- **Money:** integer **paise** only (`INT`, e.g., Rs. 1,299 = `129900`). Never `FLOAT` or `DOUBLE`.
- **Statuses:** compact MySQL `ENUM` types (for example `draft`/`published`/`archived`, `active`/`inactive`, `pending`/`processing`/`ready`/`failed`), never unconstrained free text.
- **Lookups:** normalized `occasions` and `styles` lookup tables linked via `product_occasions` and `product_styles` join tables with indexed foreign keys.
- **Media separation & performance (`0006_readable_media_perf`, `PROMPT.md` 1.21):** **zero** full URLs stored in MySQL. `stored_files.storage_key`, `media_assets.storage_key`, `media_variants.storage_key`, and `media_key_aliases.{old_key,new_key}` use **`VARCHAR(255) CHARACTER SET ascii COLLATE ascii_bin`** for compact, fast exact lookups. `products.primary_media_id` (`FK -> media_assets.id`, indexed) lets listing pages fetch card images without joining `product_media`; `products.media_folder_date` and `products.media_folder_name` lock each product's readable folder. Redundant indexes (`ix_media_variants_asset_id`, `ix_products_status`) were removed. Old hash-sharded paths are kept in `media_key_aliases` for HTTP 301 redirects.
- **Pagination:** keyset pagination (`WHERE id < last_id ORDER BY id DESC LIMIT n`) for admin orders and audit logs; offset pagination capped at `page <= 100` for storefront shop browsing.
- **Denormalized counters:** `products.review_count`, `products.rating_average`, and `products.order_count` updated by `python -m app.tasks.refresh_counters`.
- **Connection pooling:** SQLAlchemy pool defaults (`DB_POOL_SIZE=10`, `DB_MAX_OVERFLOW=20`, `DB_POOL_TIMEOUT=30`, `DB_POOL_RECYCLE=1800`, `pool_pre_ping=True`).
- **Full-text search:** `FULLTEXT` index on `products(name, short_description, description)` verified on real MySQL.
- **Database standards hardening (`0010_db_standards_hardening`):**
  - Session timezone locked to **`+00:00` (UTC)** via SQLAlchemy `@event.listens_for(eng, "connect")` in `api/app/core/database.py` (host OS runs IST `+05:30`).
  - All **45/45** tables unified on **`utf8mb4_0900_ai_ci`** (converted `alembic_version` from `utf8mb4_unicode_ci`). The 7 `storage_key`/`old_key`/`new_key` columns intentionally keep `ascii_bin` per `PROMPT.md` 1.21.
  - `media_assets.checksum_sha256` converted to a **non-unique** index so repeat uploads can reuse existing files without `IntegrityError`.
  - Added `collections.primary_media_id` (`FK -> media_assets.id ON DELETE SET NULL`).
  - Added ORM models `NewsletterSubscriber` and append-only `NewsletterConsentLog` (SHA-256 HMAC IP hash, no raw IP), plus unsubscribe token/status.
  - Enforced MySQL **CHECK constraints**: `ck_products_price_nonneg`, `ck_variants_price_stock_nonneg`, `ck_orders_amounts_nonneg_and_total` (`total_paise = subtotal_paise - discount_paise + shipping_paise` for India GST-inclusive math), `ck_order_items_qty_price_valid`, `ck_payments_amount_nonneg`.
  - Added `orders.legal_retention` and `orders.anonymized_at`; account deletion anonymizes linked orders while preserving GST accounting records (`docs/DATA_RETENTION.md`, `api/scripts/purge_retention.py`).

## 2. Entity Relationship Diagram

```mermaid
erDiagram
    COLLECTIONS ||--o{ PRODUCT_COLLECTIONS : contains
    PRODUCTS ||--o{ PRODUCT_COLLECTIONS : belongs_to
    PRODUCTS ||--o{ PRODUCT_VARIANTS : has
    PRODUCTS ||--o{ PRODUCT_OCCASIONS : tagged
    OCCASIONS ||--o{ PRODUCT_OCCASIONS : tags
    PRODUCTS ||--o{ PRODUCT_STYLES : styled
    STYLES ||--o{ PRODUCT_STYLES : styles
    PRODUCTS ||--o{ PRODUCT_MEDIA : displays
    MEDIA_ASSETS ||--o{ PRODUCT_MEDIA : linked
    MEDIA_ASSETS ||--o{ MEDIA_VARIANTS : generates
    CUSTOMERS ||--o{ ADDRESSES : saves
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_ITEMS : contains
    ORDERS ||--o{ PAYMENTS : paid_by
    ORDERS ||--o{ REVIEWS : verifies
    PRODUCTS ||--o{ REVIEWS : receives
    USERS ||--o{ AUDIT_LOG : records
```

## 3. High-Volume Append-Only Tables & Partitioning Plan
Tables `audit_log`, `analytics_events`, and `notifications` are append-only and indexed on `created_at`:
- **Retention job:** run daily via cron:
  ```bash
  api/.venv/bin/python -m app.tasks.retention
  ```
  Defaults: `RETENTION_DAYS_AUDIT_LOG=365`, `RETENTION_DAYS_ANALYTICS_EVENTS=90`, `RETENTION_DAYS_NOTIFICATIONS=180`.
- **Monthly partitioning plan:** once row volume exceeds ~5M rows per table, include `created_at` in the primary key (`PRIMARY KEY (id, created_at)`) and apply `PARTITION BY RANGE (TO_DAYS(created_at))` with monthly partitions (`p202612`, `p202701`, ...) so retention becomes an instant `ALTER TABLE ... DROP PARTITION`.

## 4. Slow Query Log (Staging)
Include [my-staging.cnf](file:///c:/Users/Apple/Downloads/backdrop-imperia/infra/mysql/my-staging.cnf) in `/etc/mysql/mysql.conf.d/99-backdrop-staging.cnf`:
- `slow_query_log = 1`
- `long_query_time = 0.2` (200 ms threshold)
- `log_queries_not_using_indexes = 1`

## 5. Backups, Restore & Read Replica Path
- **Daily encrypted backup:** [backup.sh](file:///c:/Users/Apple/Downloads/backdrop-imperia/infra/mysql/backup.sh) dumps via `mysqldump --single-transaction`, compresses with `gzip -9`, encrypts with AES-256 (`gpg --symmetric`), and keeps 30 days.
- **Restore:** [restore.sh](file:///c:/Users/Apple/Downloads/backdrop-imperia/infra/mysql/restore.sh) decrypts, decompresses, and imports cleanly. Test restores monthly into a separate database.
- **Adding a read replica later:**
  1. Enable GTID replication on primary (`gtid_mode=ON`, `enforce_gtid_consistency=ON`, `log_bin=ON`).
  2. Restore a snapshot from `backup.sh` onto the replica server and start `CHANGE REPLICATION SOURCE TO ... SOURCE_AUTO_POSITION=1`.
  3. Add `DATABASE_READ_URL` to `api/app/core/config.py` and route read-only catalog queries (`GET /products`, `GET /collections`, XML feeds) to a dedicated SQLAlchemy read engine while keeping checkout, cart, orders, and admin writes on the primary engine.

## 6. EXPLAIN Performance Gate
Run the 50,000-product / 500,000-media-row / 500,000-order benchmark:
```bash
api/.venv/bin/python scripts/explain_queries.py
```
Fails if any of the 18 critical queries (including `primary_media_id` list lookup, full gallery lookup, and `ascii_bin` `storage_key` lookup) performs a full table scan (`type = ALL`) or takes more than 50 ms.
