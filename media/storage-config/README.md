# Media Storage Configuration (No Docker / No MinIO)

The `/media` pipeline targets the same storage adapter contract used by `/api`:

- **`local` driver (development default):**
  - `MEDIA_STORAGE_DRIVER=local`
  - `MEDIA_LOCAL_ROOT=../media-storage` (outside the git repository)
  - Served at `http://localhost:8000/api/v1/media/files/{key}` by FastAPI (or Nginx in dev).
  - Uploads use the HMAC-signed endpoint `PUT /api/v1/media/upload`.
- **`s3` driver (production):**
  - `MEDIA_STORAGE_DRIVER=s3`
  - Configure `S3_ENDPOINT`, `S3_REGION`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`.
  - Served behind CDN (`https://media.backdropimperia.com`) with 1-year immutable cache headers.
  - Uploads use presigned PUT URLs directly to object storage.

Pipeline scripts in `/media/processing/` should import `load_storage_config()` from `storage_config.py` and delegate writes through the shared `StorageAdapter` interface (`api/app/integrations/storage.py`).
