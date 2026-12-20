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
- Files are stored under `MEDIA_ROOT` (outside the repo) and served at `MEDIA_BASE_URL`.
- Every file (original, each resized version, video, poster, PDF) has its own database row. MySQL stores a relative `storage_key` only, for example `images/2026/12/<id>/960.webp`.
- Full URL = `MEDIA_BASE_URL` + `/` + `storage_key`. Changing the base URL (local, live, CDN) updates every image with no database change.
- Never store Shopify image URLs. Import downloads the files to your own storage.
- Keep a second backup copy of the originals.
- `scripts/verify_media` checks that database rows and files on disk match. Run it after every import or deploy.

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

## Rules that never change
No fake urgency or reviews. Real photos only. SVG for icons only. No secrets in git. No hardcoded URLs. No em dashes in website copy.

## Change log
- 2026-12-20: Added `stored_files` (migration `0003`), strict `storage_key` validation, dedicated URL files (`api/app/core/urls.py`, `web/src/lib/urls.ts`), `scripts/verify_media`, cookieless Nginx `media-server.conf`, and `MediaImage` missing-file placeholder fallback.
- 2026-12-20: Every file stored as a relative path row, dedicated URL files, verify_media check.
- 2026-12-20: Added UX, website standards and documentation rules (PROMPT.md 1.11 to 1.13), final review prompt.
- 2026-12-20: Added Step 14 (URLs single source, relative media paths, MySQL standards, Shopify import).
- 2026-12-20: Removed Docker, Redis and MinIO. Native setup.
- 2026-12-20: Initial structure, design screens and logo files.