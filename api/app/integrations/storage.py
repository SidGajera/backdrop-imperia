"""Media storage adapter interface with `local` and `s3` drivers.

- `local`: writes files to a configurable directory outside the code tree
  (default `../media-storage`). Uses HMAC-SHA256 signed upload URLs handled by
  `/api/v1/media/upload` and serves files via `/api/v1/media/files/{key}` (or Nginx).
- `s3`: targets any S3-compatible object store (Cloudflare R2 or Backblaze B2)
  with presigned PUT upload URLs so browsers upload straight to storage.
"""

import hashlib
import hmac
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path, PurePosixPath
from typing import Any, Protocol
from urllib.parse import urlencode

from app.core.config import Settings, get_settings


class StorageError(RuntimeError):
    """Raised on invalid keys, bad signatures, or storage failures."""


@dataclass(frozen=True)
class SignedUploadSpec:
    driver: str
    object_key: str
    upload_url: str
    method: str
    headers: dict[str, str]
    expires_at: int
    public_url: str


class StorageAdapter(Protocol):
    driver_name: str

    def create_signed_upload(
        self,
        object_key: str,
        content_type: str,
        max_bytes: int,
        expires_in_seconds: int = 900,
    ) -> SignedUploadSpec: ...

    def put_bytes(self, object_key: str, data: bytes, content_type: str) -> str: ...

    def get_public_url(self, object_key: str) -> str: ...

    def exists(self, object_key: str) -> bool: ...

    def delete(self, object_key: str) -> None: ...


def normalize_object_key(object_key: str) -> str:
    """Validate and normalize an S3-style relative POSIX key, blocking traversal."""
    cleaned = object_key.strip().lstrip("/").replace("\\", "/")
    if not cleaned or "\x00" in cleaned:
        raise StorageError("Invalid media object key.")
    pure = PurePosixPath(cleaned)
    if pure.is_absolute() or ".." in pure.parts:
        raise StorageError("Invalid media object key: path traversal blocked.")
    return str(pure)


def _compute_local_signature(
    secret: str,
    object_key: str,
    content_type: str,
    max_bytes: int,
    expires_at: int,
) -> str:
    payload = f"{object_key}\n{content_type}\n{max_bytes}\n{expires_at}".encode()
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


class LocalStorageAdapter:
    """Stores media on the local filesystem outside the code tree."""

    driver_name = "local"

    def __init__(
        self,
        root_dir: str | Path,
        public_base_url: str,
        upload_endpoint_url: str,
        signing_secret: str,
    ) -> None:
        self.root_dir = Path(root_dir).resolve()
        self.public_base_url = public_base_url.rstrip("/")
        self.upload_endpoint_url = upload_endpoint_url.rstrip("/")
        self.signing_secret = signing_secret

    def resolve_path(self, object_key: str) -> Path:
        key = normalize_object_key(object_key)
        target = (self.root_dir / key).resolve()
        if target != self.root_dir and self.root_dir not in target.parents:
            raise StorageError("Resolved path escapes local media storage root.")
        return target

    def create_signed_upload(
        self,
        object_key: str,
        content_type: str,
        max_bytes: int,
        expires_in_seconds: int = 900,
    ) -> SignedUploadSpec:
        key = normalize_object_key(object_key)
        expires_at = int(time.time()) + expires_in_seconds
        signature = _compute_local_signature(
            self.signing_secret,
            key,
            content_type,
            max_bytes,
            expires_at,
        )
        query = urlencode(
            {
                "key": key,
                "content_type": content_type,
                "max_bytes": str(max_bytes),
                "expires": str(expires_at),
                "sig": signature,
            }
        )
        return SignedUploadSpec(
            driver=self.driver_name,
            object_key=key,
            upload_url=f"{self.upload_endpoint_url}?{query}",
            method="PUT",
            headers={"Content-Type": content_type},
            expires_at=expires_at,
            public_url=self.get_public_url(key),
        )

    def verify_signed_upload(
        self,
        object_key: str,
        content_type: str,
        max_bytes: int,
        expires_at: int,
        signature: str,
    ) -> str:
        key = normalize_object_key(object_key)
        if expires_at < int(time.time()):
            raise StorageError("Signed upload URL has expired.")
        expected = _compute_local_signature(
            self.signing_secret,
            key,
            content_type,
            max_bytes,
            expires_at,
        )
        if not hmac.compare_digest(expected, signature):
            raise StorageError("Invalid upload signature.")
        return key

    def put_bytes(self, object_key: str, data: bytes, content_type: str) -> str:
        _ = content_type
        target = self.resolve_path(object_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return self.get_public_url(object_key)

    def get_public_url(self, object_key: str) -> str:
        key = normalize_object_key(object_key)
        return f"{self.public_base_url}/{key}"

    def exists(self, object_key: str) -> bool:
        return self.resolve_path(object_key).is_file()

    def delete(self, object_key: str) -> None:
        target = self.resolve_path(object_key)
        if target.is_file():
            target.unlink()


class S3StorageAdapter:
    """Stores media in any S3-compatible object store (Cloudflare R2, Backblaze B2)."""

    driver_name = "s3"

    def __init__(
        self,
        bucket: str,
        public_base_url: str,
        endpoint_url: str = "",
        region: str = "auto",
        access_key: str = "",
        secret_key: str = "",
    ) -> None:
        self.bucket = bucket
        self.public_base_url = public_base_url.rstrip("/")
        self.endpoint_url = endpoint_url or None
        self.region = region
        self.access_key = access_key
        self.secret_key = secret_key
        self._client: Any | None = None

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                import boto3
            except ImportError as exc:
                raise StorageError(
                    "boto3 is required when MEDIA_STORAGE_DRIVER=s3. "
                    "Install with `pip install '.[s3]'`."
                ) from exc
            self._client = boto3.client(
                "s3",
                endpoint_url=self.endpoint_url,
                region_name=self.region,
                aws_access_key_id=self.access_key or None,
                aws_secret_access_key=self.secret_key or None,
            )
        return self._client

    def create_signed_upload(
        self,
        object_key: str,
        content_type: str,
        max_bytes: int,
        expires_in_seconds: int = 900,
    ) -> SignedUploadSpec:
        _ = max_bytes
        key = normalize_object_key(object_key)
        client = self._get_client()
        upload_url = str(
            client.generate_presigned_url(
                "put_object",
                Params={
                    "Bucket": self.bucket,
                    "Key": key,
                    "ContentType": content_type,
                },
                ExpiresIn=expires_in_seconds,
            )
        )
        return SignedUploadSpec(
            driver=self.driver_name,
            object_key=key,
            upload_url=upload_url,
            method="PUT",
            headers={"Content-Type": content_type},
            expires_at=int(time.time()) + expires_in_seconds,
            public_url=self.get_public_url(key),
        )

    def put_bytes(self, object_key: str, data: bytes, content_type: str) -> str:
        key = normalize_object_key(object_key)
        client = self._get_client()
        client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
            CacheControl="public, max-age=31536000, immutable",
        )
        return self.get_public_url(key)

    def get_public_url(self, object_key: str) -> str:
        key = normalize_object_key(object_key)
        return f"{self.public_base_url}/{key}"

    def exists(self, object_key: str) -> bool:
        from botocore.exceptions import ClientError

        key = normalize_object_key(object_key)
        try:
            self._get_client().head_object(Bucket=self.bucket, Key=key)
            return True
        except ClientError:
            return False

    def delete(self, object_key: str) -> None:
        key = normalize_object_key(object_key)
        self._get_client().delete_object(Bucket=self.bucket, Key=key)


def build_storage_adapter(settings: Settings) -> StorageAdapter:
    if settings.media_storage_driver == "s3":
        return S3StorageAdapter(
            bucket=settings.s3_bucket,
            public_base_url=settings.media_cdn_url,
            endpoint_url=settings.s3_endpoint,
            region=settings.s3_region,
            access_key=settings.s3_access_key,
            secret_key=settings.s3_secret_key,
        )
    return LocalStorageAdapter(
        root_dir=settings.resolved_media_local_root,
        public_base_url=settings.media_cdn_url,
        upload_endpoint_url=f"{settings.api_url.rstrip('/')}{settings.api_v1_prefix}/media/upload",
        signing_secret=settings.media_signing_secret,
    )


@lru_cache(maxsize=1)
def get_storage_adapter() -> StorageAdapter:
    return build_storage_adapter(get_settings())
