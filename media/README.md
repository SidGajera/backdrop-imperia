# Media Folder (`/media`)

All uploaded and derived media files for Backdrop Imperia live in this top-level folder, separate from `/web` and `/api`. Git ignores every media file except `.gitkeep`, this `README.md`, and the pipeline scripts in `processing/` and `storage-config/`.

## Layout (max depth 4, max 1,000 entries per folder)

```
media/
  products/
    <shard>/                   # first 2 hex chars of sha256(product_public_id.lower()), 00-ff (256 folders max)
      <product_public_id>/     # lowercase 26-char ULID
        original/              # untouched source photo (<slug>-<seq>.<ext>)
        derived/               # AVIF & WebP at 320, 640, 960, 1280, 1920 + blur (<slug>-<seq>-<width>w.<ext>)
  collections/                 # collection hero and card images
  guides/                      # /guides article images
  site/                        # hero, banners, misc site assets (and non-product test media)
  videos/
    <shard>/                   # sharded H.264 MP4s and posters
  documents/                   # size charts, generated GST invoice PDFs
  import/                      # staging folder for bulk imports
  tmp/                         # in-progress work, cleaned by retention job
  processing/                  # tracked Python media pipeline & Shopify importer
  storage-config/              # tracked storage config documentation/helpers
  manifests/                   # gitignored JSON manifests from pipeline runs
```

## Why `sha256(public_id.lower())[:2]` for `<shard>`?
ULIDs start with a timestamp prefix (`01...` for the next several decades), so slicing `public_id[:2]` would place all 50,000 products into a single `01/` folder. Hashing the lowercase `public_id` with SHA-256 and taking the first 2 hex characters guarantees an even spread across at most 256 folders (`00` through `ff`), keeping every folder well under 1,000 entries.

## Rules
- MySQL stores only relative `storage_key` values (e.g. `products/a3/01ma.../derived/jungle-safari-01-1280w.webp`), never full URLs and never protocols/ports.
- Build public URLs ONLY via `api/app/core/urls.py` (`media_url`) and `web/src/lib/urls.ts` (`mediaUrl`).
- Every file under the data folders must have a matching row in `stored_files` with its SHA-256 checksum.
- Never scan disk to find media. Use the database tools:
  - Search: `python scripts/media_find.py --slug <slug>` (or `--sku`, `--kind`, `--fragment`, `--status`)
  - Move/rename: `python scripts/media_move.py <old_key> <new_key>`
  - Health & integrity check: `python scripts/verify_media.py`
  - One-time reorganize from legacy paths: `python scripts/media_reorganize.py --dry-run` (then `--apply`)
- Back up `/media` separately (rsync, object storage sync, or scheduled backup). Do not commit media files to Git.
- Keep `MEDIA_ROOT=./media` in `.env` (or point it to another disk/mount in production with zero code changes).
