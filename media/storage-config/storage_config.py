"""Shared media storage configuration loader for /media pipeline scripts.

Uses the exact same environment variables as /api so pipeline outputs
write cleanly to either `local` (default ../media-storage) or `s3`.
"""

from dataclasses import dataclass
import os
from pathlib import Path


@dataclass(frozen=True)
class MediaStorageConfig:
    driver: str
    local_root: Path
    cdn_base_url: str
    s3_endpoint: str
    s3_region: str
    s3_bucket: str
    s3_access_key: str
    s3_secret_key: str


def load_storage_config() -> MediaStorageConfig:
    driver = os.getenv("MEDIA_STORAGE_DRIVER", "local").strip().lower()
    if driver not in {"local", "s3"}:
        raise ValueError(f"Unsupported MEDIA_STORAGE_DRIVER: {driver!r}")

    return MediaStorageConfig(
        driver=driver,
        local_root=Path(os.getenv("MEDIA_LOCAL_ROOT", "../media-storage")).resolve(),
        cdn_base_url=os.getenv("MEDIA_CDN_URL", "http://localhost:8000/api/v1/media/files").rstrip(
            "/"
        ),
        s3_endpoint=os.getenv("S3_ENDPOINT", ""),
        s3_region=os.getenv("S3_REGION", "auto"),
        s3_bucket=os.getenv("S3_BUCKET", "backdrop-media"),
        s3_access_key=os.getenv("S3_ACCESS_KEY", ""),
        s3_secret_key=os.getenv("S3_SECRET_KEY", ""),
    )
