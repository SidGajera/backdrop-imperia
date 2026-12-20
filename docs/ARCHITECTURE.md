# Architecture

Browser -> Nginx (TLS, headers, caching) -> Next.js (web, :3000) -> FastAPI (api, :8000) -> MySQL 8.4 (native)
Browser -> CDN (media.backdropimperia.com) -> S3-compatible object storage (production)
Browser -> FastAPI `/api/v1/media/files/...` or Nginx -> `../media-storage` (local dev)

## Principles
- Native runtime only (no Docker or containers). Three independently deployable parts: `web`, `api`, `media`. Media never ships with code.
- MySQL holds metadata and object keys only.
- Storage adapter interface in `/api` supports two drivers selected via `MEDIA_STORAGE_DRIVER`:
  - `local`: writes to `MEDIA_LOCAL_ROOT` (default `../media-storage`) with HMAC-signed upload URLs and dev file serving.
  - `s3`: writes to any S3-compatible store (Cloudflare R2 or Backblaze B2) with presigned browser PUT upload URLs.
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
