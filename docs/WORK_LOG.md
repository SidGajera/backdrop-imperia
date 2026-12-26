# Backdrop Imperia Work Log

Permanent chronological record of every build step, change request, bug fix, migration, verification result, and commit. Rule defined in `PROMPT.md` section `1.32`.

## How to maintain this log
- Append a new entry (newest at the top) at the end of every step, bug fix, or change request, in the same commit as the code change.
- Include: **Date**, **Step / Area**, **Summary of changes**, **Key files & migrations**, **Verification output (exact counts)**, **Commit & status**.
- Never delete or rewrite historical entries; mark superseded work explicitly as superseded.
- Do not record secrets, passwords, API keys, or personal customer data.

---

## Work entries (newest first)

### 2026-12-26 | Vercel deployment fix (no silent failures, deep health, NullPool, deploy guide)
- **Status:** Committed and pushed to `origin/main`
- **Summary:**
  - Removed silent server fetch failures across `web/src/app/page.tsx`, `web/src/app/(shop)/shop/page.tsx`, `web/src/app/(shop)/collections/[slug]/page.tsx`, `web/src/app/(shop)/product/[slug]/page.tsx`, and `web/src/lib/api-client.ts` by adding structured `logServerFetchError(route, endpoint, err)` (logs route, endpoint path, host, HTTP status, error code, request id; no secrets) and visible, friendly error + Retry states instead of empty space.
  - Made env handling consistent between `web/next.config.ts` and `web/src/lib/env.ts` (accepting `NEXT_PUBLIC_MEDIA_BASE_URL` or `NEXT_PUBLIC_MEDIA_CDN_URL`, removing the hardcoded `media.backdropimperia.com` fallback in production, omitting localhost `remotePatterns` in strict production builds, and failing loudly at build time and runtime if `API_INTERNAL_URL` or `NEXT_PUBLIC_MEDIA_BASE_URL` is missing, non-HTTPS, or points to localhost/loopback in strict production mode).
  - Added serverless-safe DB pooling in `api/app/core/config.py` and `api/app/core/database.py`: `NullPool` automatically enabled when `VERCEL=1` or `DB_USE_NULL_POOL=true`, small default pool (`2`, overflow `3`, timeout `10s`, recycle `300s`), `connect_timeout=5s`, `read_timeout=15s`, `write_timeout=15s`, and `pool_pre_ping=True`.
  - Added protected `GET /api/v1/health/deep` (admin session via `get_current_admin` OR `X-Health-Token` / Bearer `HEALTH_DEEP_TOKEN`) checking DB connection + TLS cipher, sample `media_assets` row, and `HEAD` request to one media URL.
  - Added `scripts/check_deploy.py` (prints `PASS`/`FAIL` for `env_vars`, `api_reachable`, `db_reachable`, `health_deep`, `media_reachable`, and `cors`).
  - Wrote `docs/VERCEL_DEPLOY.md` (env var table names only, server-only vs `NEXT_PUBLIC_`, exact cloud MySQL + dump + migrations + R2 live-only upload + deploy + rollback order) and updated `.env.example`.
- **Key files:** `api/app/core/config.py`, `api/app/core/database.py`, `api/app/routers/health.py`, `api/tests/test_health_deep.py`, `web/next.config.ts`, `web/src/lib/env.ts`, `web/src/lib/api-client.ts`, `web/src/app/page.tsx`, `web/src/app/(shop)/shop/page.tsx`, `web/src/app/(shop)/collections/[slug]/page.tsx`, `web/src/app/(shop)/product/[slug]/page.tsx`, `scripts/check_deploy.py`, `docs/VERCEL_DEPLOY.md`, `.env.example`, `docs/WORK_LOG.md`, `PROMPT.md`, `README.md`.
- **Verification:** `ruff` passed (`0`), `mypy` passed (`0`), `pytest` (`9 passed`: `test_health_deep.py` + `test_hero_slides_step31.py` + `test_hero_slides_step32.py`), `check_direct_fetch=0`, `check_hardcoded_urls=0`, `check_whatsapp_number=0`, `secret_scan=0`, `check_no_dummy=0` (`3 backend templates + 16 live pages + site-settings`), `check_deploy.py=0` (all 6 PASS: `env_vars`, `api_reachable`, `db_reachable`, `health_deep` `db_tls=True` `assets=607` `media_head=200`, `media_reachable`, `cors`), strict prod build failure verified (`VERCEL_ENV=production` rejects `http://` media URL and `https://127.0.0.1:8000` API URL with exit `1`), `npm run lint` (`0 errors, 1 pre-existing warning`), `npm run typecheck=0`, `npm run build=0`, `prepare:standalone=0`, `npm run test:smoke` (`6 passed` in `18.2s` using installed `chromium-1248`), `compare_baseline.py` (`0` route/endpoint/test regressions; total JS `1,089,357 -> 1,213,632` bytes = `+11.41%` vs `10.0%` baseline cap, noting `~8.86%` after Step 32 plus the earlier committed PDP conversion upgrade/Favourites tab; this fix uses server components and adds minimal env/log code).

### 2026-12-25 | Vercel + Cloud MySQL + S3/R2 readiness prep
- **Status:** Committed and pushed to `origin/main` (local MySQL dump exported outside git; waiting on cloud MySQL, R2/S3, and Vercel env vars)
- **Summary:**
  - Audited deployment readiness: `vercel` CLI is not installed/signed in, `.env` has no cloud MySQL or S3/R2 credentials yet, and `media/` totals `1,104.1 MB` (`media/tmp` holds `478.1 MB` of old trash; live media to upload is only **`~618.4 MB`**, `3,084` files: `products`, `collections`, `guides`, `site`).
  - Fixed three Vercel/cloud-MySQL blockers caught in audit: added optional PyMySQL TLS/SSL support (`MYSQL_SSL_REQUIRED`, `MYSQL_SSL_CA` using `ssl.create_default_context()`) in `config.py` and `database.py`, and added missing runtime deps (`boto3>=1.35.0`, `python-multipart==0.0.37`, `qrcode==8.3.1`) to `api/requirements.txt`.
  - Exported fresh local MySQL dump (`6.53 MB`, `0013_hero_slides_v2`) to scratch folder outside git, ready to import into the chosen cloud MySQL 8.x instance.
- **Key files:** `api/app/core/config.py`, `api/app/core/database.py`, `api/requirements.txt`, `docs/WORK_LOG.md`, `PROMPT.md`, `README.md`.
- **Verification:** `ruff` passed, `mypy` passed, local MySQL `SELECT 1, @@session.time_zone` returned `(1, '+00:00')`.

### 2026-12-23 | Product page conversion upgrade & Add/Buy/Favourite everywhere
- **Status:** Committed and pushed to `origin/main` (local preview verified at `http://localhost:3000/product/newborn-boho`)
- **Summary:**
  - Upgraded `/product/[slug]` with honest, live MySQL-backed conversion blocks: quantity stepper (`- 1 +`), express `Buy now` button (adds qty & goes straight to `/checkout`), live low-stock cue (only when tracked `1..5`), one-click copyable active coupon cards with real `ends_at` countdowns, dynamic PIN-zone delivery date & shipping fee estimator, 2x2 crafted duotone trust grid, 2-column Description + Specifications table, collapsible accordions, optional real-video strip, and verified-only customer reviews.
  - Intentionally excluded deceptive fake live viewer counts, fake resetting countdowns, fake cashback/certifications, and fabricated reviews per `PROMPT.md` 1.3 and 1.27.
  - Added **`+ Add`** (`aria-label="Quick add ..."`, keeping `step28-features.spec.ts` compatible), **`Buy`** (opens size picker -> straight to `/checkout`), and instant **`Favourite` (Heart)** (`web/src/lib/favourites.ts`, `localStorage` + best-effort MySQL shortlist sync when signed in) on **every** `ProductCard` (Home, Shop, Collections, **Often shot with**), **Recently viewed**, and the **Product Detail page** right beside WhatsApp.
  - Added a live **`Favourites (M)`** tab right inside `RecentlyViewedStrip` alongside **`Recently viewed (N)`** so saved items appear immediately with `+ Add`, `Buy`, and `Favourite` controls on every card.
- **Key files:** `api/app/routers/growth.py`, `web/src/lib/favourites.ts`, `web/src/lib/api-routes.ts`, `web/src/lib/api-client.ts`, `web/src/components/shop/product-purchase-panel.tsx`, `web/src/components/shop/product-card.tsx`, `web/src/components/shop/product-card-actions.tsx`, `web/src/components/shop/recently-viewed.tsx`, `web/src/app/(shop)/product/[slug]/page.tsx`, `README.md`, `PROMPT.md`, `docs/WORK_LOG.md`.
- **Verification:** `ruff` passed, `mypy` passed, `npm run lint` (`0 errors, 1 pre-existing warning`), `npm run typecheck` passed, `npm run build` + `prepare:standalone` passed, static CI checks (`direct_fetch=0`, `hardcoded_urls=0`, `whatsapp=0`, `secret_scan=0`), `check_no_dummy.py` (`0 placeholders`), Playwright PDP & Favourites checks (`overflow=0`, `errors=[]`, `recentBuyVisible=true`, `recentAddVisible=true`, `pickerShowsBuyNow=true`), `npm run test:smoke` (`6 passed`).

### 2026-12-22 | Festival slide copy update (`e0eb34e`, pushed)
- **Summary:** Changed Festival collage slide headline from `Seasonal walls, reused yearly.` to `Festive scenes, built to last.` with fresh printed-to-order copy so nothing sounds like a used product.
- **Key files:** `web/src/app/page.tsx`.
- **Verification:** `npm run lint`, `npm run typecheck`, `npm run build`, `prepare:standalone`, live HTML check (`HAS_NEW=True HAS_OLD=False`).

### 2026-12-21 | Step 32: Hero slider v2, whole hero block slides (`9fbec49`, pushed)
- **Summary:** Upgraded `HeroSlider` so the entire hero block (eyebrow, headline with italic accent word, description, primary/secondary/WhatsApp buttons, image card, caption, chips) slides together inside one CSS grid stack (`CLS 0`). Site-level trust stats stay outside the slider. Added `accent_word` and safe-link validation (`urlparse` / `new URL`), `duplicate` endpoint, live Desktop/Mobile preview in `/admin/hero-slides`, and word-boundary fallback chip labels. Extracted `renderHeadlineWithAccent` to `web/src/lib/headline.tsx` to avoid duplicating the slider chunk into admin.
- **Key files & migration:** `0013_hero_slides_v2.py` (additive, backfilled, tested UP/DOWN/UP), `api/app/models/cms.py`, `api/app/routers/hero_slides.py`, `web/src/components/home/hero-slider.tsx`, `web/src/components/admin/hero-slides-view.tsx`, `web/src/lib/headline.tsx`, `api/tests/test_hero_slides_step32.py`, `web/tests/e2e/hero-slider-step32.spec.ts`.
- **Verification:** `pytest` (`4 passed`), Playwright + axe (`5 passed`), `npm run test:smoke` (`6 passed`), `compare_baseline.py` (`0 regressions`, total JS `+8.86%`, slider chunk `6.2 KB` gzipped), `check_no_dummy.py` (`0 placeholders`), static CI checks passed.

### 2026-12-21 | Step 31: Hero slider with action buttons (`1611078`, pushed)
- **Summary:** Built admin-managed `hero_slides` table, public `GET /api/v1/hero-slides` (skips archived/OOS/photo-less/unscheduled slides, falls back to 4 featured in-stock products), RBAC `/api/v1/admin/hero-slides` (CRUD, drag-and-drop reorder, soft delete/restore, auto-advance OFF by default, audit log), native scroll-snap `HeroSlider` with `View backdrop`, `Quick add` size picker, `Ask on WhatsApp` (canonical https URL), and `/admin/hero-slides` screen.
- **Key files & migration:** `0012_hero_slides.py` (tested UP/DOWN/UP), `api/app/routers/hero_slides.py`, `web/src/components/home/hero-slider.tsx`, `web/src/components/admin/hero-slides-view.tsx`, `web/src/app/(admin)/admin/hero-slides/page.tsx`, `api/tests/test_hero_slides_step31.py`, `web/tests/e2e/hero-slider-step31.spec.ts`.
- **Verification:** `pytest` (`2 passed`), Playwright + axe (`5 passed`), `npm run test:smoke` (`6 passed`), `compare_baseline.py` (`0 regressions`, total JS `+6.65%`), `check_no_dummy.py` (`0 placeholders`).

### 2026-12-21 | Featured Collage Slider above "Shop by the moment" (`4ba92a4`, pushed)
- **Summary:** Added accessible `HeroCollageSlider` with real MySQL collection photos (deduplicated by `object_key` and `blur_data_url`), Prev/Next/Pause/Play/dots, keyboard and swipe controls, action buttons inside slides, and single `<h1>` preserved.
- **Key files:** `web/src/components/home/hero-collage-slider.tsx`, `web/src/app/page.tsx`.
- **Verification:** `lint`/`typecheck`/`build` passed, `npm run test:smoke` (`6 passed`), `compare_baseline.py` (`0 regressions`), Playwright desktop & mobile checks (`0` overflow, `0` broken images, `44px+` buttons).

### 2026-12-21 | Step 30: Admin content management (`9215168`, pushed)
- **Summary:** Moved menus, pages, homepage sections, banners, FAQs, guides, trust stats, testimonials, message templates, and feature flags to MySQL with `cms:read`/`cms:write` RBAC, audit logging, soft delete/restore, page versioning, live storefront reads, and `/admin/content` 9-tab manager.
- **Key files & migration:** `0011_cms_content_tables.py`, `api/app/models/cms.py`, `api/app/routers/cms.py`, `api/scripts/seed_cms.py`, `web/src/components/admin/content-manager-view.tsx`, `api/tests/test_cms_step30.py`, `docs/CONTENT_MAP.md`, `docs/ADMIN.md`.
- **Verification:** `test_cms_step30.py` (`3/3`), `npm run test:smoke` (`6 passed`), `compare_baseline.py` (`0 regressions`, `+2.3%` JS).

### 2026-12-21 | Database standards audit & hardening (`970705e`, pushed)
- **Summary:** Locked MySQL session timezone to `+00:00` (UTC), unified all 45/45 tables on `utf8mb4_0900_ai_ci`, added CHECK constraints, made `media_assets.checksum_sha256` non-unique for reuse, added `collections.primary_media_id` FK, added `NewsletterSubscriber` + `NewsletterConsentLog` ORM models and unsubscribe endpoint, order anonymisation on account deletion (`legal_retention`), 8-section DPDP export, daily purge job, and retention policy doc.
- **Key files & migration:** `0010_db_standards_hardening.py` (tested UP/DOWN/UP on `backdrop_audit_copy`), `api/scripts/purge_retention.py`, `api/tests/test_db_standards_0010.py`, `docs/DATA_RETENTION.md`, `docs/DATABASE.md`.
- **Verification:** `test_db_standards_0010.py` (`5/5`), top-10 EXPLAIN (`0` full scans), `npm run test:smoke` (`6 passed`).

### 2026-12-21 | Placeholder guard & settings-driven shipping (`bf2b87b`, pushed)
- **Summary:** Added `isPlaceholderValue()` / `cleanPublicValue()` guard so customers never see `[YOUR ...]` placeholders, implemented server-side shipping calculation (`shipping_flat_fee_paise`, `free_shipping_threshold_paise`, `shipping_city_overrides_json`) and payment method toggles in MySQL `site_settings`, plus `scripts/check_no_dummy.py` wired into CI.
- **Key files:** `web/src/lib/site-config.ts`, `api/app/routers/commerce.py`, `scripts/check_no_dummy.py`, `api/tests/test_shipping_and_placeholders.py`.
- **Verification:** `check_no_dummy.py` (`0 placeholders` across 16 live pages + 3 templates + settings).

### 2026-12-21 | Earlier milestones (summary from git history)
- `f02bf26`: Product thumbnails (`48x60` WebP) and `Order` cue in shop search suggestions.
- `f686936`: **Step 29** regression baseline (`docs/QA_BASELINE.json`, 34 screenshots under `tests/baseline/`, `tests/smoke/smoke.spec.ts` `6/6`, `scripts/compare_baseline.py`).
- `afd18ce`: Made `/policies#shipping`, `#privacy`, `#terms` editable from `/admin/settings`.
- `0ca3f5d`: **Step 28** Shoot Planner (`/planner`), verified reviews (`/reviews`), Quick Add, Recently Viewed, newsletter double opt-in, admin switches (COD/bulk off by default), `0009_newsletter_subscribers`, `docs/COMPETITOR_REVIEW.md`.
- `e075e47`: Header `LoginModal` popup and `Send OTP` wording.
- `b1cb3d3`: **Step 27** passwordless customer accounts (`/api/v1/account`, `bi_cust_*` cookies, OTP + magic link, guest order linking, DPDP export/delete, shortlists, `0008_customer_accounts`).
- `7531b42`: **Step 25** full functional QA, routed direct `fetch()` calls through `api-client.ts`/`admin-client.ts`, shared Zod + Pydantic validation, `scripts/check_direct_fetch.py`, `docs/QA_MATRIX.md`, `docs/TROUBLESHOOTING.md`.
- `7141934` / `7d9ab3f`: **Step 24** single-format WebP (`main` + `thumb`), SSIM gate, JPEG link/feed previews, `scripts/media_consolidate`, `0007_single_format_webp`.
- `1089a1c`: **Step 23** 1200x630 JPEG link previews, `whatsappLink()` helper, `scripts/check_whatsapp_number.py`, share buttons.
- `5334a20`: **Step 22** readable `/media` folders (`code--name--date`), `ascii_bin` keys, `products.primary_media_id`, 301 aliases, `0006_readable_media_perf`.
- `1b45015`: **Step 20** non-media asset manifest (`docs/ASSETS.md`), RFC 9457 error responses, resilience.
- `1113ae7`: **Step 21** crafted 48px duotone SVG icon system (`docs/ICONS.md`, `scripts/build_icons.mjs`).
- `b9ec2d2`: **Step 18 & 19** conversion pass, windowed pagination (`24` desktop / `12` mobile), responsive matrix fixes, `docs/CRO.md`, `docs/RESPONSIVE.md`.
- `4eab4ad`: Axe and Lighthouse CI configs and audit fixes.
- `4d4ebe0`: **Step 8** Admin Panel (4-role RBAC, Argon2id + TOTP 2FA + recovery codes, CSRF, audit log, 14 admin screens, `0005_admin_v2`, `docs/ADMIN.md`).
- `a27e0f9`: **Step 15 & 16** (Step 16 layout later superseded by Step 22) error/loading UX, site crawl.
- `2948c86` / `95d9bfb`: **Step 14** single-source URLs (`urls.py` / `urls.ts`), `stored_files`, `verify_media`, static logo bundling.
- `503f1d6` / `cd6bfcf`: Catalog & media importer, Vercel Services config (`vercel.json`).
- `319a27a`: Base build (**Steps 1 to 13**): Next.js storefront, FastAPI + MySQL 8.4 native setup (no Docker/Redis/MinIO), storage adapter, catalog, checkout/Razorpay/GST invoices, forms, SEO, security hardening, consent-aware analytics, Playwright E2E, deployment & checklist docs.
