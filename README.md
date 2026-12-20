Backdrop Imperia

Custom e-commerce platform for photography backdrops. Built without Shopify, WordPress or Docker. Code and media are separate on purpose.

Live store today: backdropimperia.com (Shopify). This repository is the replacement.

Stack
Frontend: Next.js (latest stable, App Router, TypeScript), Tailwind CSS
Backend: Python, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2
Database: MySQL 8.4 (InnoDB, utf8mb4)
Media: files on the server (or S3 compatible storage later), outside the code tree. MySQL stores only relative paths.
Hosting target: one Linux VPS (Nginx, systemd, native MySQL), media served from its own URL
Folder structure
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
How URLs work (one source of truth)
API reads URLs only in api/app/core/config.py.
Web reads URLs only in web/src/lib/env.ts. Routes are in routes.ts and api-routes.ts.
Per environment files: .env.development, .env.staging, .env.production.
To move from local to live, or to change your domain, change env values only. Nothing else.
CI fails if a hardcoded URL appears in source.
Dedicated URL files
api/app/core/urls.py and web/src/lib/urls.ts are the only places that build URLs (media, site, API, admin). Everything else calls them.
How media works
Files are stored inside the project in the separate top-level media/ folder (MEDIA_ROOT=./media, sibling of web/ and api/), gitignored, and served at MEDIA_BASE_URL (Nginx /media/ in prod, API route in dev).
Every file (original, each resized version, blur placeholder, video, poster, PDF) has its own database row in stored_files. MySQL stores a relative storage_key only, for example products/a3/01ma.../derived/jungle-safari-01-960w.webp.
Sharding uses the first 2 hex chars of sha256(product_public_id.lower()) (256 buckets 00-ff), so no folder ever exceeds 1,000 entries even at 50,000+ products.
Full URL = MEDIA_BASE_URL + / + storage_key, built only in api/app/core/urls.py and web/src/lib/urls.ts. Changing MEDIA_BASE_URL updates every image with no database change.
Never store Shopify image URLs. Import downloads the files to your own storage.
Keep a second backup copy of the originals (never deleted by scripts/media_reorganize).
Media scripts (MySQL-indexed, no disk scans for search/move):
python scripts/media_find.py --slug <slug> (also --sku, --kind, --fragment, --status, --files)
python scripts/media_move.py <old_key> <new_key> (safe move + DB transaction + 301 redirect alias)
python scripts/media_reorganize.py --dry-run / --apply / --rollback <journal.json>
python scripts/verify_media.py (integrity + folder health: max 1,000 entries, depth <= 4, no orphans/missing/mismatches)
Local setup (native, no Docker)
Install Node LTS, latest stable Python and MySQL 8.4.
Copy .env.example to .env.development and fill values.
Run scripts/setup.sh (Windows: scripts/setup.ps1).
Run scripts/dev.sh (Windows: scripts/dev.ps1) to start the API and web together.
Details and troubleshooting: docs/LOCAL_SETUP.md.
Import your existing Shopify products and photos
Make sure MySQL is running and migrations are applied.
Run python media/processing/import_shopify.py. It is resumable and safe to rerun.
Originals go to MEDIA_ROOT, variants are generated, products are created.
Back up the originals to a second location.
Build order

Follow PROMPT.md Part 2, steps 1 to 14, one at a time. After each step: tests pass, compare to the design PNG, commit.

Before launch checklist (short)
Real photos and real product data loaded through admin
No [YOUR ...] placeholders (build fails if any remain)
Policy pages reviewed by a lawyer
Razorpay live keys (KYC approved) and a real small test payment on staging
Tests on real MySQL pass, Lighthouse 90 or higher, security scan clean
Backups running and a restore tested
Repository is private
Full list: docs/CHECKLIST.md
User friendly and standards (summary)
Guest checkout by default, UPI first, no visible captchas, clear errors next to fields, mobile first filters and sticky buy buttons.
Semantic accessible HTML (WCAG 2.2 AA), fast pages (mobile LCP under 2.5 s), server rendered content, custom 404 and 500 pages.
India compliance: seller and GSTIN details, grievance officer, clear returns, GST invoice, no dark patterns, DPDP aware consent.
Full rules: PROMPT.md sections 1.7 to 1.13. After all steps, run the Final review prompt at the end of PROMPT.md.
Keeping docs current

Every change updates README.md, the Change log at the bottom of PROMPT.md, the matching file in docs/, and .env.example when variables change, in the same commit.

Media folder layout
media/
  products/2026-12/bn-7c--cute-teddy-kids-boho-backdrop--2026-12-20/
      original/
      derived/
  collections/<slug>--<date>/   guides/<slug>--<date>/
  site/2026-12/   videos/2026-12/<code>--<slug>--<date>/
  documents/2026-12/<name>--<id>--<date>.pdf
  import/   tmp/

One media folder only, inside the project. Folder names are code, name and date. Max 1,000 entries per folder (overflow goes to -02, -03). Find files with scripts/media_find (MySQL), check health with scripts/verify_media.

Troubleshooting
Product page shows "This page couldn't load": the API, MySQL or media server is not running, or API_INTERNAL_URL is wrong. Check curl <API_PUBLIC_URL>/api/v1/health first. See docs/TROUBLESHOOTING.md.
Images or logo missing: check the media server is running and MEDIA_BASE_URL serves a real file. Run scripts/verify_media.
Nothing is "done" until the site crawl test passes (web/tests/e2e/site-crawl.spec.ts).
Rules that never change

No fake urgency or reviews. Real photos only. SVG for icons only. No secrets in git. No hardcoded URLs. No em dashes in website copy.

Admin panel
Lives at /admin (isolated Next.js route group & layout, noindex, disallowed in robots.txt, never in sitemap.xml).
Create the first owner with Argon2id password, TOTP 2FA, and 10 recovery codes: api/.venv/bin/python scripts/create_owner.py --email owner@example.com --name "Store Owner"
Full permission matrix, screens, and recovery guide: docs/ADMIN.md.
Change log
2026-12-20: Implemented Step 23 Link Previews and WhatsApp Number (`media/processing/generate_previews.py` generated 636 progressive sRGB 1200x630 JPEG previews under 300 KB in `/media` + `stored_files`, central `buildMetadata()` in `web/src/lib/seo.ts`, WhatsApp `+91 98185 35326` centralized in `web/src/lib/site-config.ts` and seeded MySQL `site_settings`, `whatsappLink()` helper, `<ShareButtons />` on product/guide pages, `POST /api/v1/admin/media/regenerate-previews`, `scripts/check_whatsapp_number.py` CI check, `scripts/verify_previews.py` crawl check).
2026-12-20: Implemented Step 22 Readable Media Folders and Fast Media Queries (`0006_readable_media_perf`, `ascii_bin` `VARCHAR(255)` `storage_key`, `products.primary_media_id`, `media_folder_date`/`media_folder_name`, `media_key_aliases` HTTP 301 redirects, `products/2026-12/<code>--<slug>--<yyyy-mm-dd>/` reorganization of 7,284 files, legacy backup moved outside repo, 18-query 50k/500k `explain_queries` pass, `verify_media` `bad_names` and `extra_media_dirs` checks).
2026-12-20: Implemented Step 20 Assets and Error Handling (docs/ASSETS.md, web/src/app/manifest.ts, scripts/check_asset_budgets.mjs warning check in CI, RFC 9457 application/problem+json + X-Request-ID + rolling 5xx/media-404 alerts, PII-scrubbing Sentry, web/src/lib/error-map.ts, OfflineBanner, admin quarantine panel, API/web/Playwright error tests).
2026-12-20: Media folders now use readable names (code--name--date) grouped by month, one /media folder only, media query performance rules (Step 22).
2026-12-20: Crafted icon system (1.20, Step 21): duotone SVG icons, license record, sprite build.
2026-12-20: Image quality rules (1.19) and Step 20: originals untouched, SSIM quality gate, AVIF then WebP then JPEG, JPEG for link previews and feeds, error standards.
2026-12-20: Responsive standards (1.18) and Step 19: device matrix, automatic layout checks, visual regression.
2026-12-20: Conversion standards (1.17) and Step 18: windowed pagination, 24 per page, funnel analytics, no hardcoded badges.
2026-12-20: Added no blank space rules (1.16) and Step 17: products without photos are hidden, free stock only for site areas with license records.
2026-12-20: Implemented Step 8 Admin Panel (4-role RBAC, Argon2id + mandatory TOTP 2FA + 10 recovery codes, session reuse detection, CSRF double-submit token, sanitized before/after audit log, 14 admin screens, multipart sharded media uploader, real MySQL & Playwright tests, docs/ADMIN.md).
2026-12-20: Media folder rules (sharded layout, media_find, media_move, folder health checks).
2026-12-20: Added runtime verification rule and Step 15 (diagnose and fix whole site, site crawl test, loaders, error pages).
2026-12-20: Every file stored as a relative path row, dedicated URL files, verify_media check.
2026-12-20: Added UX, website standards and documentation rules (PROMPT.md 1.11 to 1.13), final review prompt.
2026-12-20: Added Step 14 (URLs single source, relative media paths, MySQL standards, Shopify import).
2026-12-20: Removed Docker, Redis and MinIO. Native setup.
2026-12-20: Initial structure, design screens and logo files.