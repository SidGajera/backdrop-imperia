# Media Pipeline & Storage

Media files (photos and videos) stay completely separate from application code and MySQL. MySQL stores only metadata, dimensions, alt text, blur placeholders, and object keys.

## Storage Adapter (`api/app/integrations/storage.py`)

Selected by `MEDIA_STORAGE_DRIVER` in `.env`:

| Driver | Use case | Storage location | Upload flow | Public URL |
| --- | --- | --- | --- | --- |
| `local` | Local dev (default) | `MEDIA_LOCAL_ROOT` outside repo (default `../media-storage`) | HMAC-SHA256 signed `PUT /api/v1/media/upload` | `GET /api/v1/media/files/{key}` (immutable cache headers) |
| `s3` | Production | S3-compatible bucket (Cloudflare R2 or Backblaze B2) | Presigned S3 `PUT` URL directly to bucket | `https://media.backdropimperia.com/{key}` |

Note: Relative `MEDIA_LOCAL_ROOT` paths always resolve relative to the repository root so `/api` and `/media/processing` write to and serve from the exact same folder.

## Key Naming

```text
media/{type}/{yyyy}/{mm}/{asset_id}/{variant}.{ext}
```

Examples:
- `media/images/2026/12/a1b2c3d4e5f60718/320.avif`
- `media/images/2026/12/a1b2c3d4e5f60718/1280.webp`
- `media/images/2026/12/a1b2c3d4e5f60718/blur.webp`
- `media/video/2026/12/f0e1d2c3b4a59687/video.mp4`
- `media/video/2026/12/f0e1d2c3b4a59687/poster.webp`

`asset_id` is the first 16 hex chars of the source file's SHA-256 hash, making re-runs idempotent.

## Processing Pipeline (`media/processing/process_media.py`)

Run one command from the repository root after placing files in `media/originals/`:

```powershell
# Windows
api\.venv\Scripts\python.exe media\processing\process_media.py

# macOS / Linux
api/.venv/bin/python media/processing/process_media.py
```

What the pipeline does:
1. **Validates MIME by magic bytes** (JPEG, PNG, WebP, AVIF, MP4, MOV, WebM). File extension alone is never trusted.
2. **Enforces size limits** (`--max-image-mb 25`, `--max-video-mb 200`).
3. **Optional ClamAV scan hook** (`CLAMAV_SCAN=true` runs `clamscan --no-summary` before publishing).
4. **Strips EXIF GPS & location metadata** (applies orientation transpose, then re-encodes fresh pixels with zero EXIF).
5. **Images:** generates AVIF and WebP at widths `320, 640, 960, 1280, 1920` (no upscaling beyond original width) plus a 20 px blurred WebP placeholder and base64 `blur_data_url`.
6. **Videos:** transcodes to H.264 MP4 (`-crf 23 -preset veryfast -pix_fmt yuv420p -movflags +faststart -map_metadata -1`), extracts poster (`poster.webp`, `poster.avif`), and builds a 20 px blur placeholder.
7. **Uploads via the active storage driver** (`local` or `s3`), writes local derived copies to `media/derived/` (gitignored), saves JSON manifest to `media/manifests/{asset_id}.json`, and upserts metadata into MySQL `media_assets`.

Optional flags:
- Process a single file: `process_media.py path\to\photo.jpg`
- Skip MySQL registration (offline dry run): `--skip-register`

## API Endpoints

- `POST /api/v1/media/signed-upload`: validates content type and size limit, issues a signed upload URL (`local` HMAC or `s3` presigned PUT).
- `PUT /api/v1/media/upload`: receives signed local uploads (`local` driver only).
- `GET /api/v1/media/files/{object_key}`: serves local media with `Cache-Control: public, max-age=31536000, immutable` and `X-Content-Type-Options: nosniff` (`local` driver only).
- `POST /api/v1/media/register`: idempotently registers processed asset metadata in MySQL.
- `GET /api/v1/media/assets` & `GET /api/v1/media/assets/{id}`: returns registered assets with resolved public URLs.

## Frontend Integration (`next/image` Loader)

- Loader: [media-loader.ts](file:///c:/Users/Apple/Downloads/backdrop-imperia/web/src/lib/media-loader.ts) reads `NEXT_PUBLIC_MEDIA_CDN_URL` and snaps widths to `320, 640, 960, 1280, 1920`.
- Component: [media-image.tsx](file:///c:/Users/Apple/Downloads/backdrop-imperia/web/src/components/ui/media-image.tsx) wraps `next/image` with `mediaImageLoader` and automatic `blurDataURL`.
- Verification page: `/media-test` (`noindex`) displays the `next/image` render, 20 px blur placeholder, and all 5 widths in both AVIF and WebP.

## Caching, Backup & Lifecycle Rules (Production S3 / CDN)

- **Cache headers:** Serve derived variants with `Cache-Control: public, max-age=31536000, immutable` because keys contain content-hashed `asset_id` values.
- **Originals backup:** Store raw master photos outside the web bucket (versioned private backup bucket or encrypted off-site archive with Infrequent Access / Glacier lifecycle after 90 days).
- **Bucket lifecycle:** Abort incomplete multipart uploads after 7 days. Never auto-expire active derived variants referenced in MySQL.
- **Cookieless subdomain:** Serve production media from `media.backdropimperia.com` with no session cookies.
- **Security:** Keep bucket private except public read on derived prefixes (or CDN origin access control). Never grant browser direct write without short-lived presigned URLs.

## Dedicated URL Builders & Reconciliation (`scripts/verify_media`)
- **Two dedicated URL builders only:** `api/app/core/urls.py` (`media_url`, `site_url`, `api_url`, `admin_url`) and `web/src/lib/urls.ts` (same functions). No other file may concatenate base URLs.
- **Strict `storage_key` validation (`api/app/core/storage_keys.py`):** lowercase only, `a-z 0-9 - _ . /`, no spaces, no `..`, no leading slash, max 255 chars, never a domain/protocol/port.
- **Per-file registry (`stored_files`):** every physical file under `MEDIA_ROOT` (originals, every image variant, blur placeholder, video, video poster, invoice PDF) has its own row with `public_id` (ULID), unique `storage_key`, `kind`, `mime`, `bytes`, and SHA-256 `checksum_sha256`.
- **Dedicated Nginx media server:** [media-server.conf](file:///c:/Users/Apple/Downloads/backdrop-imperia/infra/nginx/media-server.conf) serves `MEDIA_ROOT` on a cookieless domain (`GET`/`HEAD` only, `autoindex off`, script extensions blocked, `X-Content-Type-Options: nosniff`, immutable 1-year cache headers).
- **Reconciliation command (run after every import, deploy, and in staging CI):**
  ```powershell
  # Initial sync from existing MEDIA_ROOT files
  api\.venv\Scripts\python.exe scripts\verify_media.py --sync

  # Strict CI / deploy check (exits non-zero on missing, orphan, invalid key, or checksum mismatch)
  api\.venv\Scripts\python.exe scripts\verify_media.py
  ```
- **Missing media fallback:** `MediaImage` catches load errors, logs the failing `storage_key`, and renders a neutral grey placeholder block instead of a broken image icon.
