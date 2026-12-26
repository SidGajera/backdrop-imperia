# Backdrop Imperia

Custom e-commerce platform for photography backdrops. Built without Shopify, WordPress or Docker. Code and media are separate on purpose.

Live store today: backdropimperia.com (Shopify). This repository is the replacement.

## Stack
- Frontend: Next.js (latest stable, App Router, TypeScript), Tailwind CSS
- Backend: Python, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2
- Database: MySQL 8.4 (InnoDB, utf8mb4)
- Media: files on the server (or S3 compatible storage later), outside the code tree. MySQL stores only relative paths.
- Hosting target: one Linux VPS (Nginx, systemd, native MySQL), media served from its own URL

## Folder structure
```
backdrop-imperia/
  PROMPT.md        permanent rules plus every build step prompt
  README.md        this file
  design/          screens (PNG), tokens.md, brand/ logo files: the visual source of truth
  docs/            architecture, SEO, security, marketing, media, database, deployment, checklist
  web/             Next.js frontend
  api/             FastAPI backend
  media/           media pipeline and Shopify import script. Files are not committed
  infra/           nginx, mysql, systemd, CI, deploy scripts
  scripts/         setup, dev, secret scan, hardcoded URL check
  .env.example     every variable documented
```

## How URLs work (one source of truth)
- API reads URLs only in `api/app/core/config.py`.
- Web reads URLs only in `web/src/lib/env.ts`. Routes are in `routes.ts` and `api-routes.ts`.
- Per environment files: `.env.development`, `.env.staging`, `.env.production`.
- To move from local to live, or to change your domain, change env values only. Nothing else.
- CI fails if a hardcoded URL appears in source.

## Dedicated URL files
- `api/app/core/urls.py` and `web/src/lib/urls.ts` are the only places that build URLs (media, site, API, admin). Everything else calls them.

## How media works
- Files are stored inside the project in the separate top-level `media/` folder (`MEDIA_ROOT=./media`, sibling of `web/` and `api/`), gitignored, and served at `MEDIA_BASE_URL` (Nginx `/media/` in prod, API route in dev).
- Every file (original, main image, thumb image, preview JPEG, video, poster, PDF) has its own database row. MySQL stores a relative `storage_key` only, for example `products/2026-12/bn-7c--cute-teddy-kids-boho-backdrop--2026-12-20/derived/cute-teddy-kids-boho-backdrop-01-main.webp`.
- Folders are named `<code>--<name>--<date>` and grouped by month, with at most 1,000 entries per folder (overflow goes to `-02`, `-03`), so folders stay quick to open. See Media folder layout below.
- Each photo has exactly three files: the untouched original (never served), one main WebP (native width, up to 2560 px) and one thumb WebP (480 px). No AVIF or extra copies. JPEG exists only as small link preview and feed images for primary photos, so WhatsApp, Facebook and Google show previews correctly.
- Full URL = `MEDIA_BASE_URL` + `/` + `storage_key`, built only in `api/app/core/urls.py` and `web/src/lib/urls.ts`. Changing `MEDIA_BASE_URL` updates every image with no database change.
- Never store Shopify image URLs. Import downloads the files to your own storage.
- Keep a second backup copy of the originals (never deleted by `scripts/media_reorganize`).
- Media scripts (MySQL-indexed, no disk scans for search/move):
  - `python scripts/media_find.py --slug <slug>` (also `--sku`, `--kind`, `--fragment`, `--status`, `--files`)
  - `python scripts/media_move.py <old_key> <new_key>` (safe move + DB transaction + 301 redirect alias)
  - `python scripts/media_reorganize.py --dry-run` / `--apply` / `--rollback <journal.json>`
  - `python scripts/verify_media.py` (integrity + folder health: max 1,000 entries, depth <= 4, no orphans/missing/mismatches)

## Local setup (native, no Docker)
1. Install Node LTS, latest stable Python and MySQL 8.4.
2. Copy `.env.example` to `.env.development` and fill values.
3. Run `scripts/setup.sh` (Windows: `scripts/setup.ps1`).
4. Run `scripts/dev.sh` (Windows: `scripts/dev.ps1`) to start the API and web together.
5. Details and troubleshooting: `docs/LOCAL_SETUP.md`.

## Import your existing Shopify products and photos
1. Make sure MySQL is running and migrations are applied.
2. Run `python media/processing/import_shopify.py`. It is resumable and safe to rerun.
3. Originals go to `MEDIA_ROOT`, the main and thumb WebP are generated, products are created.
4. Back up the originals to a second location.

## Build order
Follow `PROMPT.md` Part 2: steps 1 to 14 first, then the recommended run order at the top of Part 2 (Step 16 is superseded by Step 22), one step at a time. After each step: tests pass, compare to the design PNG, commit.

## Before launch checklist (short)
- Real photos and real product data loaded through admin
- No `[YOUR ...]` placeholders (build fails if any remain)
- Policy pages reviewed by a lawyer
- Razorpay live keys (KYC approved) and a real small test payment on staging
- Tests on real MySQL pass, Lighthouse 90 or higher, security scan clean
- Backups running and a restore tested
- Repository is private
- Full list: `docs/CHECKLIST.md`

## User friendly and standards (summary)
- Guest checkout by default, UPI first, no visible captchas, clear errors next to fields, mobile first filters and sticky buy buttons.
- Semantic accessible HTML (WCAG 2.2 AA), fast pages (mobile LCP under 2.5 s), server rendered content, custom 404 and 500 pages.
- India compliance: seller and GSTIN details, grievance officer, clear returns, GST invoice, no dark patterns, DPDP aware consent.
- Full rules: `PROMPT.md` sections 1.7 to 1.13. After all steps, run the Final review prompt at the end of `PROMPT.md`.

## Keeping docs current
Every change updates README.md, the Change log at the bottom of PROMPT.md, the matching file in docs/, and .env.example when variables change, in the same commit.

## Media folder layout
```
media/
  products/2026-12/bn-7c--cute-teddy-kids-boho-backdrop--2026-12-20/
      original/
      derived/
  collections/<slug>--<date>/   guides/<slug>--<date>/
  site/2026-12/   videos/2026-12/<code>--<slug>--<date>/
  documents/2026-12/<name>--<id>--<date>.pdf
  import/   tmp/
```
One media folder only, inside the project. Folder names are code, name and date. Max 1,000 entries per folder (overflow goes to -02, -03). Find files with `scripts/media_find` (MySQL), check health with `scripts/verify_media`.

## Troubleshooting
- Product page shows "This page couldn't load": the API, MySQL or media server is not running, or API_INTERNAL_URL is wrong. Check `curl <API_PUBLIC_URL>/api/v1/health` first. See `docs/TROUBLESHOOTING.md`.
- Images or logo missing: check the media server is running and `MEDIA_BASE_URL` serves a real file. Run `scripts/verify_media`.
- Nothing is "done" until the site crawl test passes (`web/tests/e2e/site-crawl.spec.ts`).

## Rules that never change
No fake urgency or reviews. Real photos only. SVG for icons only. No secrets in git. No hardcoded URLs. No em dashes in website copy.

## Admin panel
- Lives at `/admin` (isolated Next.js route group & layout, `noindex`, disallowed in `robots.txt`, never in `sitemap.xml`).
- Create the first owner with Argon2id password, TOTP 2FA, and 10 recovery codes:
  `api/.venv/bin/python scripts/create_owner.py --email owner@example.com --name "Store Owner"`
- Full permission matrix, screens, and recovery guide: `docs/ADMIN.md`.

## Change log
- Full chronological work record: [docs/WORK_LOG.md](docs/WORK_LOG.md) (maintained per `PROMPT.md` section `1.32`).
- 2026-12-26: Vercel deployment fix: eliminated silent server fetch failures with structured logging and visible Retry states, aligned `next.config.ts` and `env.ts` media host handling with strict prod localhost rejection, enabled serverless-safe MySQL pooling (`NullPool` when `VERCEL=1` or `DB_USE_NULL_POOL=true`), added protected `/api/v1/health/deep` and `scripts/check_deploy.py`, and wrote [docs/VERCEL_DEPLOY.md](docs/VERCEL_DEPLOY.md).
- 2026-12-25: Prepared Vercel + cloud MySQL + S3/R2 deployment (`MYSQL_SSL_REQUIRED`/`MYSQL_SSL_CA` TLS support in `config.py`/`database.py`, added `boto3`, `python-multipart`, and `qrcode` to `api/requirements.txt`, and exported fresh `6.53 MB` local MySQL dump outside git).
- 2026-12-23: Added section `1.32` in `PROMPT.md`, created `docs/WORK_LOG.md` with full project work history, and added `+ Add` (`aria-label="Quick add ..."`), `Buy`, and `Favourite` (Heart) actions across all cards, **Often shot with**, **Recently viewed** (now with a live **Favourites** tab), and the product detail page.
- 2026-12-23: Upgraded the product detail page (`web/src/components/shop/product-purchase-panel.tsx`, `web/src/app/(shop)/product/[slug]/page.tsx`) with honest, dynamic, conversion-focused blocks fed by real MySQL data: quantity stepper + `Buy now` checkout button, live active copyable coupon cards with real `ends_at` countdowns (`GET /api/v1/coupons/active`), dynamic PIN-zone arrival date and shipping fee estimator (`GET /api/v1/shipping/estimate`), 2x2 crafted duotone trust grid, 2-column Description + Specifications table, collapsible accordions, optional real-video strip, and verified-only product reviews (`GET /api/v1/reviews?product_slug=...`). No fake urgency, fake viewers, fake timers, or fake reviews.
- 2026-12-21: Completed Step 32 Hero Slider v2 (PROMPT.md 1.28, 1.29, 1.30, 1.31): additive reversible `0013_hero_slides_v2` migration (backfilled existing rows), `HeroSlide` v2 fields, strict accent-word & safe-link validation, duplicate endpoint, fallback Slide 1 preserving original hero copy, whole-block CSS grid-stack `HeroSlider` (single `<h1>` on Slide 1, trust stats outside slider, mobile image-first stacking, short fade+rise transition respecting `prefers-reduced-motion`, zero CLS), `/admin/hero-slides` live Desktop/Mobile preview + Duplicate + character counters, `api/tests/test_hero_slides_step32.py` (`2/2`), and `web/tests/e2e/hero-slider-step32.spec.ts` (`5/5` incl. axe).
- 2026-12-21: Hero slider v2 (1.31, Step 32): whole hero block slides, copy and buttons managed in admin.
- 2026-12-21: Hero slider with action buttons (1.30, Step 31).
- 2026-12-21: Admin content management (1.28, Step 30) and regression protection (1.29, Step 29).
- 2026-12-21: Share and content integrity (1.25, Step 26), customer accounts (1.26, Step 27), competitor gap review (Step 28).
- 2026-12-21: Sharing standard (1.25, Step 26): https canonical links, WhatsApp share without the store number, preview card, copy fallback, no dummy content checks.
- 2026-12-21: Sharing standards (1.25, Step 26): WhatsApp share without the store number, clickable https URL on its own line, canonical https only, preview image check, copy fallback.
- 2026-12-21: Implemented Step 25 Full Functional QA & Bug Fix (routed all 14 direct `fetch()` calls and raw `.text()` reads through `api-client.ts` and `admin-client.ts`, added shared Zod + Pydantic Indian phone/field validation in `validation.ts` and `validation.py`, added `FormErrorSummary` and `scripts/check_direct_fetch.py` CI gate, fixed API enquiry/order `whatsapp_url` to read seeded MySQL `site_settings`, added `docs/QA_MATRIX.md`, `docs/TROUBLESHOOTING.md`, `test_validation_step25.py`, and `qa-forms-and-flows.spec.ts`).
- 2026-12-21: Forms and API standard (1.24) and Step 25: full functional QA matrix. Fixes raw error JSON shown in forms.
- 2026-12-20: Prompt consolidated, conflicts removed. Media rules now have single owners (folders 1.15 and Step 22, formats 1.23 and Step 24, previews 1.22 and Step 23). Run order added to PROMPT.md.
- 2026-12-20: Single image format policy (1.23, Step 24): WebP main and thumb only, JPEG previews for primary photos, no duplicate copies.
- 2026-12-20: Link previews for every URL (1.22, Step 23) and the store WhatsApp number in site-config only.
- 2026-12-20: Media folders now use readable names (code--name--date) grouped by month, one /media folder only, media query performance rules (Step 22).
- 2026-12-20: Crafted icon system (1.20, Step 21): duotone SVG icons, license record, sprite build.
- 2026-12-20: Image quality rules (1.19) and Step 20: originals untouched, SSIM quality gate, AVIF then WebP then JPEG, JPEG for link previews and feeds, error standards. (Superseded: formats are now WebP only, see 1.23 and Step 24.)
- 2026-12-20: Responsive standards (1.18) and Step 19: device matrix, automatic layout checks, visual regression.
- 2026-12-20: Conversion standards (1.17) and Step 18: windowed pagination, 24 per page, funnel analytics, no hardcoded badges.
- 2026-12-20: Added no blank space rules (1.16) and Step 17: products without photos are hidden, free stock only for site areas with license records.
- 2026-12-20: Implemented Step 8 Admin Panel (4-role RBAC, Argon2id + mandatory TOTP 2FA + 10 recovery codes, session reuse detection, CSRF double-submit token, sanitized before/after audit log, 14 admin screens, multipart sharded media uploader, real MySQL & Playwright tests, `docs/ADMIN.md`).
- 2026-12-20: Media folder rules (sharded layout, media_find, media_move, folder health checks). (Superseded: folders are now readable code--name--date, see 1.15 and Step 22.)
- 2026-12-20: Added runtime verification rule and Step 15 (diagnose and fix whole site, site crawl test, loaders, error pages).
- 2026-12-20: Every file stored as a relative path row, dedicated URL files, verify_media check.
- 2026-12-20: Added UX, website standards and documentation rules (PROMPT.md 1.11 to 1.13), final review prompt.
- 2026-12-20: Added Step 14 (URLs single source, relative media paths, MySQL standards, Shopify import).
- 2026-12-20: Removed Docker, Redis and MinIO. Native setup.
- 2026-12-20: Initial structure, design screens and logo files.