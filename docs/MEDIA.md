# Media Pipeline & Storage

Media files (photos and videos) stay completely separate from application code and MySQL. MySQL stores only metadata, dimensions, alt text, blur placeholders, and object keys.

## Storage Adapter (`api/app/integrations/storage.py`)

Selected by `MEDIA_STORAGE_DRIVER` in `.env`:

| Driver | Use case | Storage location | Upload flow | Public URL |
| --- | --- | --- | --- | --- |
| `local` | Local dev (default) | `MEDIA_LOCAL_ROOT` outside repo (default `../media-storage`) | HMAC-SHA256 signed `PUT /api/v1/media/upload` | `GET /api/v1/media/files/{key}` (immutable cache headers) |
| `s3` | Production | S3-compatible bucket (Cloudflare R2 or Backblaze B2) | Presigned S3 `PUT` URL directly to bucket | `https://media.backdropimperia.com/{key}` |

Note: Relative `MEDIA_LOCAL_ROOT` paths always resolve relative to the repository root so `/api` and `/media/processing` write to and serve from the exact same folder.

## Key Naming (Step 22 Readable Layout, Supersedes Step 16 Hash Shards)

Exactly **one** media folder exists in the project: `/media` (controlled by `MEDIA_ROOT`).

```text
media/
  products/<yyyy-mm>/<product_code>--<slug>--<yyyy-mm-dd>/original/<slug>-<seq>.<ext>
  products/<yyyy-mm>/<product_code>--<slug>--<yyyy-mm-dd>/derived/<slug>-<seq>-<width>w.<ext>
  collections/<slug>--<yyyy-mm-dd>/<slug>-<seq>-<width>w.<ext>
  guides/<slug>--<yyyy-mm-dd>/<slug>-<seq>-<width>w.<ext>
  site/<yyyy-mm>/<slug>-<seq>-<width>w.<ext>
  videos/<yyyy-mm>/<product_code>--<slug>--<yyyy-mm-dd>/<slug>-<seq>-<variant>.<ext>
  documents/<yyyy-mm>/<name>--<id>--<yyyy-mm-dd>.pdf
  import/   tmp/   manifests/   processing/   storage-config/
```

Examples:
- `products/2026-12/bd-19--birthday-backdrop-19--2026-12-20/derived/birthday-backdrop-19-01-1280w.avif`
- `site/2026-12/pipeline-test-01-1280w.avif`
- `documents/2026-12/gst-invoice--bi10042--2026-12-20.pdf`

Rules:
- `<product_code>` strips optional `BI-` prefix and size suffix (`-5X7`), lowercased; falls back to the last 8 chars of `public_id`.
- Slug capped at **60 characters**, lowercase hyphenated ASCII only.
- Date is fixed in `products.media_folder_date` and folder path locked in `products.media_folder_name`, so renaming a product never moves folders.
- Month bucket overflows at 1,000 entries into `<yyyy-mm>-02`, `<yyyy-mm>-03`, ...
- Old hash-sharded keys remain mapped in `media_key_aliases` and resolve with **HTTP 301** in `GET /api/v1/media/files/{key}`.
- `scripts/verify_media.py` checks missing files, orphans, checksums, `<= 1,000` entries per folder, `bad_names` (readable naming pattern), and `extra_media_dirs` (one `/media` folder only).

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

## Social Link Preview Cards (`generate_previews.py`, Step 23)
- Generates **1200x630 progressive sRGB JPEG** preview images under `300 KB` (never AVIF or WebP) using brand tokens (`#12241D`, `#F5EFE4`, `#B08A4A`, `#E6D3A8`), the horizontal logo mark, smart subject cropping (`centering=(0.5, 0.35)`), and safe-margin text framing.
- Stored in the readable `/media` layout and registered in MySQL `stored_files`:
  - Static pages (`13`): `site/2026-12/og-<page>-01-1200w.jpg`
  - Guides (`3`): `guides/<slug>--<date>/<slug>-og-1200w.jpg`
  - Collections (`15`): `collections/<slug>--<date>/<slug>-og-1200w.jpg`
  - Products (`605`): `products/<yyyy-mm>/<code>--<slug>--<date>/derived/<slug>-og-1200w.jpg`
- Batch command (dry-run by default; resumable with `--skip-existing`):
  ```powershell
  api\.venv\Scripts\python.exe media\processing\generate_previews.py --dry-run
  api\.venv\Scripts\python.exe media\processing\generate_previews.py --apply
  ```
- Admin action: `POST /api/v1/admin/media/regenerate-previews` (audited) and the `"Regenerate previews"` button in `/admin/media`.
- Verification: `api\.venv\Scripts\python.exe scripts\verify_previews.py` verifies tags, HTTP `200`, `image/jpeg`, `1200x630`, `< 300 KB`, and uniqueness across crawled routes.
- Typography note: Pillow uses `CormorantGaramond-Medium.ttf` / `HankenGrotesk-*.ttf` from `media/processing/fonts/` when present, otherwise falls back cleanly to system serif/sans fonts (`georgia.ttf`, `segoeui.ttf`).

## Single-Format WebP Policy (Step 24, Supersedes Multi-Format/Multi-Width)
Every photo keeps **exactly three files** (zero AVIF, zero extra widths, zero blur file on disk):
1. `original/` untouched archive source (never served publicly).
2. `derived/<base>-main.webp` at native width capped at `2560 px`, never upscaled, quality `90+` (`method=6`), pure-Pillow SSIM gate `>= 0.985` (`webp_quality`, `ssim_score`, `quality_flagged` stored in `media_assets` & `stored_files`).
3. `derived/<base>-thumb.webp` at `480 px` wide (never upscaled) for cards, lists, cart/checkout, and admin tables.
- Blur placeholder is stored inline as base64 `blur_data_url` in MySQL (no disk file).
- Link preview & catalog feed exceptions (primary photo of each live product, collection, and guide, plus branded static cards):
  - `og_preview`: progressive sRGB JPEG `1200x630` `< 300 KB` (`-og-1200w.jpg`).
  - `feed_preview`: progressive sRGB JPEG `1200x1200` `< 300 KB` (`-feed-1200w.jpg`), wired into Google Merchant and Meta catalog XML feeds.
- Pipeline guard: `image_quality.assert_single_delivery_format()` and `api/app/repositories/media.py` refuse AVIF or non-WebP delivery formats for photos.
- Frontend: `MediaImage` (`web/src/components/ui/media-image.tsx`) renders a plain `<img>` with `variant="thumb"` or `variant="main"`, lazy loading (`eager` + `fetchPriority="high"` for LCP), inline blur placeholder, and neutral fallback on error.
- Migration script: `scripts/media_consolidate.py` (`--dry-run`, `--apply --batch-size 50`, `--rollback <journal.json>`). Moves obsolete derivatives into `media/tmp/consolidate-trash/` (never deletes) and records single-hop HTTP 301 aliases in `media_key_aliases`.
- `scripts/verify_media.py` enforces zero AVIF/disallowed delivery JPEGs, checks `main_storage_key`, `thumb_storage_key`, and `blur_data_url` on every image asset, and reports `trash_saved_mb`.
