# Architecture

Browser -> Nginx (TLS, headers, caching) -> Next.js (web, :3000) -> FastAPI (api, :8000) -> MySQL 8.4 (native)
Browser -> CDN (media.backdropimperia.com) -> S3-compatible object storage (production)
Browser -> FastAPI `/api/v1/media/files/...` or Nginx `/media/` -> `./media` (top-level `/media`, gitignored)

## Principles
- Native runtime only (no Docker or containers). Three independently deployable parts: `web`, `api`, `media`. Media files never ship with code or git.
- MySQL holds metadata and relative `storage_key` paths only (never full URLs or file bytes).
- Storage adapter interface in `/api` supports two drivers selected via `MEDIA_STORAGE_DRIVER`:
  - `local`: writes to `MEDIA_ROOT` (default `media`, a sibling of `web/` and `api/`) using sharded paths (`products/<shard>/<public_id>/{original,derived}/<slug>-<seq>-<width>w.<ext>`), HMAC-signed upload URLs, and dev/Nginx serving.
  - `s3`: writes to any S3-compatible store (Cloudflare R2 or Backblaze B2) with presigned browser PUT upload URLs.
- Sharding uses the first 2 hex chars of `sha256(public_id.lower())` (256 buckets `00`-`ff`), guaranteeing every directory stays well under 1,000 entries even at 50,000+ products.
- Search and file management go through MySQL (`scripts/media_find`, `scripts/media_move`, `scripts/verify_media`), never disk scans.
- Rate limiting and caching sit behind Protocol interfaces in `/api/app/core/rate_limit.py` and `/api/app/core/cache.py`. Currently implemented with in-process memory backends (**single server process only**; with multiple gunicorn workers each worker keeps independent state until Redis is plugged in later).
- Everything public is cached: pages by ISR, media by CDN with immutable hashed paths.

## Where each concern lives
- SEO: `web` (metadata, sitemap, JSON-LD) fed by `api` data.
- Security: Nginx edge headers, `web` CSP, `api` auth and validation, least-privilege DB user.
- Marketing: `web` consent-aware tags plus `api` server-side events (Meta CAPI, GA4 MP).
- Media processing: `/media` scripts create AVIF, WebP and video variants, write through the configured storage driver (`local` or `s3`), then register metadata via the API.

## Docs
- `LOCAL_SETUP.md`: native Windows/macOS/Linux setup (Node, Python, MySQL 8.4).
- `DEPLOYMENT.md`: systemd, Nginx + certbot, native MySQL backups/restore, deploy & rollback.
- To add as built: `SEO.md`, `SECURITY.md`, `MARKETING.md`, `MEDIA.md`, `CHECKLIST.md`.
