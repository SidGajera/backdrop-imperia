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
- Every file (original, each resized version, blur placeholder, video, poster, PDF) has its own database row in `stored_files`. MySQL stores a relative `storage_key` only, for example `products/a3/01ma.../derived/jungle-safari-01-960w.webp`.
- Sharding uses the first 2 hex chars of `sha256(product_public_id.lower())` (256 buckets `00`-`ff`), so no folder ever exceeds 1,000 entries even at 50,000+ products.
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
3. Originals go to `MEDIA_ROOT`, variants are generated, products are created.
4. Back up the originals to a second location.

## Build order
Follow `PROMPT.md` Part 2, steps 1 to 14, one at a time. After each step: tests pass, compare to the design PNG, commit.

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
  products/<shard>/<product_public_id>/original/   # untouched originals (<slug>-<seq>.<ext>)
  products/<shard>/<product_public_id>/derived/    # AVIF/WebP 320..1920w + blur (<slug>-<seq>-<width>w.<ext>)
  collections/   guides/   site/   videos/<shard>/   documents/
  import/        tmp/
  processing/    storage-config/   manifests/      # pipeline scripts (tracked) and JSON manifests (gitignored)
```
Inside the project, outside `web/` and `api/`, gitignored (except `.gitkeep`, `README.md`, and pipeline code). `<shard>` is the first 2 hex chars of `sha256(product_public_id.lower())` (256 buckets `00`-`ff`), because raw ULID prefixes are time-ordered (`01...`) and would collide in one folder. Find files with `scripts/media_find` (queries MySQL), move them with `scripts/media_move`, check health with `scripts/verify_media`.

## Troubleshooting
- Product page shows "This page couldn't load": the API, MySQL or media server is not running, or API_INTERNAL_URL is wrong. Check `curl <API_PUBLIC_URL>/api/v1/health` first. See `docs/TROUBLESHOOTING.md`.
- Images or logo missing: check the media server is running and `MEDIA_BASE_URL` serves a real file. Run `scripts/verify_media`.
- Nothing is "done" until the site crawl test passes (`web/tests/e2e/site-crawl.spec.ts`).

## Rules that never change
No fake urgency or reviews. Real photos only. SVG for icons only. No secrets in git. No hardcoded URLs. No em dashes in website copy.

## Accessibility and Lighthouse CI
- Run axe WCAG 2.2 AA checks (14 routes at `390px` and `1360px`, fails on serious/critical): `cd web && npm run test:a11y`
- Run Lighthouse CI (mobile + desktop, 3 runs each, median scores, all 4 categories >= 90, `LCP <= 2500ms`, `CLS <= 0.1`, uses Playwright Chromium automatically): `cd web && npm run test:lighthouse`
- Reports are written to `web/.lighthouseci/{mobile,desktop}/` (gitignored). Both checks run in `infra/ci/ci.yml`.

## Admin panel
- Lives at `/admin` (isolated Next.js route group & layout, `noindex`, disallowed in `robots.txt`, never in `sitemap.xml`).
- Create the first owner with Argon2id password, TOTP 2FA, and 10 recovery codes:
  `api/.venv/bin/python scripts/create_owner.py --email owner@example.com --name "Store Owner"`
- Full permission matrix, screens, and recovery guide: `docs/ADMIN.md`.

## Change log
- 2026-12-20: Verification gap closed: configured `@axe-core/playwright` (`npm run test:a11y`, 14 routes at 390px and 1360px) and `@lhci/cli` (`npm run test:lighthouse`, mobile + desktop, 3 runs each, 4 categories >= 90, Playwright Chromium auto-detection) and wired both into `infra/ci/ci.yml`. Fixed WebP brand logos (`371 KB -> 38 KB`), AVIF media loader, single-LCP `fetchPriority="high"`, `htmlLimitedBots: /.*/` for `<head>` meta tags, `/shop` sr-only `<h2>`, `/cart` + `/checkout` `min-h-[320px]` CLS stability, and `localhost:3000` LHCI origin matching `CORS_ORIGINS`.
- 2026-12-20: Image quality rules (1.19) and Step 20: originals untouched, SSIM quality gate, AVIF then WebP then JPEG, JPEG for link previews and feeds, error standards.
- 2026-12-20: Responsive standards (1.18) and Step 19: device matrix, automatic layout checks, visual regression.
- 2026-12-20: Conversion standards (1.17) and Step 18: windowed pagination, 24 per page, funnel analytics, no hardcoded badges.
- 2026-12-20: Added no blank space rules (1.16) and Step 17: products without photos are hidden, free stock only for site areas with license records.
- 2026-12-20: Implemented Step 8 Admin Panel (4-role RBAC, Argon2id + mandatory TOTP 2FA + 10 recovery codes, session reuse detection, CSRF double-submit token, sanitized before/after audit log, 14 admin screens, multipart sharded media uploader, real MySQL & Playwright tests, `docs/ADMIN.md`).
- 2026-12-20: Media folder rules (sharded layout, media_find, media_move, folder health checks).
- 2026-12-20: Added runtime verification rule and Step 15 (diagnose and fix whole site, site crawl test, loaders, error pages).
- 2026-12-20: Every file stored as a relative path row, dedicated URL files, verify_media check.
- 2026-12-20: Added UX, website standards and documentation rules (PROMPT.md 1.11 to 1.13), final review prompt.
- 2026-12-20: Added Step 14 (URLs single source, relative media paths, MySQL standards, Shopify import).
- 2026-12-20: Removed Docker, Redis and MinIO. Native setup.
- 2026-12-20: Initial structure, design screens and logo files.