# Vercel Deployment Guide (Backdrop Imperia)

This guide covers deploying the storefront (`web/`), FastAPI backend (`api/`), cloud MySQL 8.x database, and Cloudflare R2 / S3-compatible media storage with **zero hardcoded URLs**, **no secrets in `NEXT_PUBLIC_` variables**, and **serverless-safe MySQL pooling**.

> [!IMPORTANT]
> Vercel does not host MySQL natively. Run the database on a managed cloud MySQL 8.0/8.4 provider (for example Aiven, TiDB Cloud, PlanetScale, AWS RDS, or Railway MySQL) with TLS enabled, and host live media in Cloudflare R2 (or S3-compatible storage).

---

## 1. Environment Variables (Names Only)

Never commit real values to git. Set these separately in **Production** and **Preview** environments in Vercel (or your API host).

### A. Storefront (`web/` on Vercel)

| Variable Name | Scope | Required in Prod | Purpose |
| --- | --- | --- | --- |
| `NEXT_PUBLIC_SITE_URL` | Public (`NEXT_PUBLIC_`) | Yes (HTTPS, no localhost) | Canonical storefront origin |
| `NEXT_PUBLIC_MEDIA_BASE_URL` | Public (`NEXT_PUBLIC_`) | Yes (HTTPS, no localhost) | Public base URL for R2/CDN media (alias `NEXT_PUBLIC_MEDIA_CDN_URL` also accepted by `next.config.ts` and `env.ts`) |
| `NEXT_PUBLIC_API_URL` | Public (`NEXT_PUBLIC_`) | Recommended (or empty for same-origin proxy) | Public browser base URL for API requests |
| `NEXT_PUBLIC_WHATSAPP_BASE_URL` | Public (`NEXT_PUBLIC_`) | Optional (defaults to `wa.me`) | Base URL for WhatsApp links |
| `NEXT_PUBLIC_GA4_MEASUREMENT_ID` | Public (`NEXT_PUBLIC_`) | Optional | GA4 measurement ID (gated by consent banner) |
| `NEXT_PUBLIC_GOOGLE_ADS_ID` | Public (`NEXT_PUBLIC_`) | Optional | Google Ads tag ID (gated by consent banner) |
| `NEXT_PUBLIC_META_PIXEL_ID` | Public (`NEXT_PUBLIC_`) | Optional | Meta Pixel ID (gated by consent banner) |
| `NEXT_PUBLIC_CLARITY_ID` | Public (`NEXT_PUBLIC_`) | Optional | Microsoft Clarity ID (gated by consent banner) |
| `NEXT_PUBLIC_GTAG_SCRIPT_URL` | Public (`NEXT_PUBLIC_`) | Optional | Override URL for Google tag script |
| `NEXT_PUBLIC_META_SCRIPT_URL` | Public (`NEXT_PUBLIC_`) | Optional | Override URL for Meta Pixel script |
| `NEXT_PUBLIC_CLARITY_SCRIPT_URL` | Public (`NEXT_PUBLIC_`) | Optional | Override URL for Clarity script |
| `API_INTERNAL_URL` | **Server-only** | Yes (HTTPS, no localhost) | Internal/public API base URL used by Next.js server components |
| `VERCEL_ENV` | **System (Vercel)** | Automatic | Triggers strict prod URL validation when equal to `production` |
| `APP_ENV` | **Server-only** | Optional | Set `production` on non-Vercel hosts to enforce strict prod URL checks |
| `STRICT_PROD_ENV` | **Server-only** | Optional | Set `1` to force strict prod URL checks during CI builds |

### B. Backend API (`api/` on Vercel Python or dedicated host)

| Variable Name | Scope | Required in Prod | Purpose |
| --- | --- | --- | --- |
| `APP_ENV` | **Server-only** | Yes (`production`) | Enables strict HTTPS validation, Secure cookies, and production guards |
| `SITE_URL` | **Server-only** | Yes (HTTPS) | Public storefront origin (used for CORS and emails) |
| `ADMIN_URL` | **Server-only** | Yes (HTTPS) | Admin URL (used for CORS allowlist) |
| `API_PUBLIC_URL` | **Server-only** | Yes (HTTPS) | Public API origin |
| `API_INTERNAL_URL` | **Server-only** | Yes (HTTPS) | Server-to-server API origin |
| `MEDIA_BASE_URL` | **Server-only** | Yes (HTTPS) | Public base URL for media served from R2/CDN |
| `CORS_ORIGINS` | **Server-only** | Optional | Extra comma-separated exact origins (wildcard `*` forbidden) |
| `MYSQL_HOST` | **Server-only** | Yes | Cloud MySQL hostname |
| `MYSQL_PORT` | **Server-only** | Yes | Cloud MySQL port |
| `MYSQL_DATABASE` | **Server-only** | Yes | Database name |
| `MYSQL_USER` | **Server-only** | Yes | Least-privilege application user |
| `MYSQL_PASSWORD` | **Server-only** | Yes | Database password |
| `MYSQL_SSL_REQUIRED` | **Server-only** | Yes (`true`) | Enforces TLS for PyMySQL connections |
| `MYSQL_SSL_CA` | **Server-only** | Optional | Path to custom CA certificate bundle if provider requires one |
| `DB_USE_NULL_POOL` | **Server-only** | Recommended (`true` on serverless) | Uses SQLAlchemy `NullPool` (also auto-enabled when `VERCEL=1`) |
| `DB_POOL_SIZE` | **Server-only** | Optional (default `2`) | Small pool size for non-NullPool deployments |
| `DB_MAX_OVERFLOW` | **Server-only** | Optional (default `3`) | Max overflow connections |
| `DB_POOL_TIMEOUT` | **Server-only** | Optional (default `10`) | Pool wait timeout in seconds |
| `DB_POOL_RECYCLE` | **Server-only** | Optional (default `300`) | Connection recycle interval in seconds |
| `DB_CONNECT_TIMEOUT` | **Server-only** | Optional (default `5`) | TCP/TLS connect timeout in seconds |
| `HEALTH_DEEP_TOKEN` | **Server-only** | Yes (long random string) | Shared secret for `X-Health-Token` on `/api/v1/health/deep` |
| `JWT_SECRET` | **Server-only** | Yes | Signing secret for admin/customer access tokens |
| `JWT_REFRESH_SECRET` | **Server-only** | Yes | Signing secret for refresh tokens |
| `MEDIA_STORAGE_DRIVER` | **Server-only** | Yes (`s3`) | Uses S3/R2 driver instead of local disk |
| `MEDIA_SIGNING_SECRET` | **Server-only** | Yes | Secret for signed media upload endpoints |
| `MEDIA_MAX_UPLOAD_BYTES` | **Server-only** | Optional | Upload size ceiling |
| `S3_ENDPOINT` | **Server-only** | Yes | Cloudflare R2 / S3 endpoint URL |
| `S3_REGION` | **Server-only** | Yes (`auto` for R2) | Bucket region |
| `S3_BUCKET` | **Server-only** | Yes | Media bucket name |
| `S3_ACCESS_KEY` | **Server-only** | Yes | R2/S3 access key ID |
| `S3_SECRET_KEY` | **Server-only** | Yes | R2/S3 secret access key |
| `RAZORPAY_KEY_ID` | **Server-only** | Yes for live payments | Razorpay key ID |
| `RAZORPAY_KEY_SECRET` | **Server-only** | Yes for live payments | Razorpay key secret |
| `RAZORPAY_WEBHOOK_SECRET` | **Server-only** | Yes for live webhooks | Razorpay webhook HMAC secret |
| `TURNSTILE_SECRET_KEY` | **Server-only** | Optional | Cloudflare Turnstile server secret |
| `SMTP_HOST` | **Server-only** | Optional | Outbound mail server |
| `SMTP_USER` | **Server-only** | Optional | SMTP username |
| `SMTP_PASSWORD` | **Server-only** | Optional | SMTP password |
| `OWNER_EMAIL` | **Server-only** | Optional | Order/enquiry alert email |
| `OWNER_WHATSAPP_NUMBER` | **Server-only** | Optional | Owner WhatsApp digits |
| `GA4_MEASUREMENT_ID` | **Server-only** | Optional | GA4 Measurement Protocol ID |
| `GA4_API_SECRET` | **Server-only** | Optional | GA4 Measurement Protocol secret |
| `META_PIXEL_ID` | **Server-only** | Optional | Meta CAPI dataset/pixel ID |
| `META_CAPI_TOKEN` | **Server-only** | Optional | Meta Conversions API token |
| `SENTRY_DSN` | **Server-only** | Optional | Server error reporting DSN |

> [!WARNING]
> Never prefix any variable containing `SECRET`, `KEY`, `TOKEN`, or `PASSWORD` with `NEXT_PUBLIC_`. Both `web/src/lib/env.ts` and `scripts/check_hardcoded_urls.py` fail if this occurs.

---

## 2. Deployment Order

Follow this exact sequence so no deploy ever points at an empty database or missing media:

1. **Create cloud MySQL 8.0 / 8.4 database**
   - Enable TLS/SSL connections and copy the provider CA cert if required (`MYSQL_SSL_CA`).
   - Create a least-privilege application user for the API (`SELECT`, `INSERT`, `UPDATE`, `DELETE`), and keep an admin user separate for migrations.
   - Verify timezone is UTC (`+00:00`) and charset/collation is `utf8mb4` / `utf8mb4_0900_ai_ci`.

2. **Import the SQL dump**
   - Export latest local snapshot outside git (example path: `backdrop_export_YYYYMMDD.sql`).
   - Import into the cloud database over TLS:
     ```bash
     mysql --ssl-mode=REQUIRED -h "$MYSQL_HOST" -P "$MYSQL_PORT" -u "$MYSQL_ADMIN_USER" -p "$MYSQL_DATABASE" < backdrop_export_20261225.sql
     ```
   - Confirm table counts and row counts match local (including `media_assets`, `products`, `collections`, `hero_slides`).

3. **Run Alembic migrations**
   - Verify the database is at head (`0013_hero_slides_v2` or newer):
     ```bash
     cd api
     alembic upgrade head
     alembic current
     ```

4. **Create Cloudflare R2 bucket and upload ONLY live media**
   - Do **not** upload `media/tmp/` (old consolidation trash).
   - Upload only these 4 folders (~`618.4 MB`, `3,084` files):
     - `media/products/`
     - `media/collections/`
     - `media/guides/`
     - `media/site/`
   - Attach a custom domain (cookieless media subdomain) with immutable cache headers (`Cache-Control: public, max-age=31536000, immutable`), `X-Content-Type-Options: nosniff`, no directory listing, and GET/HEAD only.
   - Verify one uploaded object returns HTTP `200` over HTTPS with the expected `Content-Type`.

5. **Configure Vercel environment variables and deploy**
   - Add all variables from Section 1 for **Production** (and separate staging values for **Preview**).
   - Ensure `DB_USE_NULL_POOL=true` (and `VERCEL=1` is automatic on Vercel) so functions do not exhaust MySQL connection limits.
   - Trigger deployment (`vercel --prod` or push to `main` after configuring the Vercel project).
   - Production builds automatically fail loudly if `API_INTERNAL_URL` or `NEXT_PUBLIC_MEDIA_BASE_URL` is missing, non-HTTPS, or points to `localhost` / `127.0.0.1`.

6. **Redeploy after domain/CORS updates & verify live**
   - Run the deployment verification script against the live URLs:
     ```bash
     python scripts/check_deploy.py \
       --site-url "$SITE_URL" \
       --api-url "$API_PUBLIC_URL" \
       --media-base-url "$MEDIA_BASE_URL" \
       --health-token "$HEALTH_DEEP_TOKEN" \
       --strict-prod
     ```
   - Confirm all 5 checks print `[PASS]`:
     - `env_vars`
     - `api_reachable`
     - `db_reachable`
     - `health_deep` (`db_tls=True`, `assets > 0`, `media_head=200`)
     - `media_reachable`
     - `cors`
   - Open the storefront, shop, a collection page, and a product page to confirm images load and no console/server errors appear.

---

## 3. Serverless MySQL Pooling Notes

- `api/app/core/database.py` automatically selects SQLAlchemy `NullPool` whenever `VERCEL=1` or `DB_USE_NULL_POOL=true`. Each request opens and closes its connection cleanly instead of leaving idle pools open across ephemeral lambda instances.
- For long-lived container deployments (`DB_USE_NULL_POOL=false`), defaults are intentionally small: `DB_POOL_SIZE=2`, `DB_MAX_OVERFLOW=3`, `DB_POOL_TIMEOUT=10`, `DB_POOL_RECYCLE=300`, `DB_CONNECT_TIMEOUT=5`, plus `read_timeout=15`, `write_timeout=15`, and `pool_pre_ping=True`.

---

## 4. Rollback Plan

1. **Web / API code rollback (fastest, ~30 seconds):**
   - In the Vercel dashboard, open **Deployments**, select the previous known-good production deployment, and click **Instant Rollback** (or run `vercel rollback`).
2. **Database migration rollback:**
   - Only run when reverting a breaking schema migration, using the admin DB user (not the least-privilege app user):
     ```bash
     cd api
     alembic downgrade -1
     ```
3. **Database data restore:**
   - Take a snapshot before every migration. If data corruption occurs, restore the pre-deploy cloud MySQL backup into a fresh database/branch, verify row counts, then swap `MYSQL_HOST` / `MYSQL_DATABASE` and redeploy.
4. **Media rollback:**
   - Media storage keys are immutable and never overwritten in place. If a bad batch is uploaded, restore previous object keys via `media_key_aliases` or revert the affected database rows; existing cached objects keep serving cleanly.
5. **Post-rollback check:**
   - Re-run `python scripts/check_deploy.py ... --strict-prod` and confirm `api_reachable`, `db_reachable`, `health_deep`, `media_reachable`, and `cors` all pass.
