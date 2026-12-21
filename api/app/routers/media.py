import mimetypes
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.media_paths import ALLOWED_MEDIA_EXTENSIONS
from app.core.urls import media_url
from app.integrations.clamav import MalwareDetectedError, scan_bytes_with_clamav
from app.integrations.storage import LocalStorageAdapter, StorageError, get_storage_adapter
from app.models.catalog import MediaAsset, MediaKeyAlias
from app.repositories.media import (
    get_media_asset_by_id,
    list_media_assets,
    upsert_media_asset,
)
from app.schemas.media import (
    ALLOWED_IMAGE_MIMES,
    ALLOWED_VIDEO_MIMES,
    MediaAssetRegisterRequest,
    MediaAssetResponse,
    SignedUploadRequest,
    SignedUploadResponse,
)

router = APIRouter(prefix="/media", tags=["media"])


def _to_asset_response(asset: MediaAsset) -> MediaAssetResponse:
    adapter = get_storage_adapter()
    main_key = asset.main_storage_key or asset.object_key
    thumb_key = asset.thumb_storage_key or main_key
    public_url = adapter.get_public_url(main_key)
    return MediaAssetResponse(
        id=asset.id,
        object_key=main_key,
        main_storage_key=asset.main_storage_key,
        thumb_storage_key=asset.thumb_storage_key,
        webp_quality=asset.webp_quality,
        ssim_score=asset.ssim_score,
        quality_flagged=asset.quality_flagged,
        public_url=public_url,
        thumb_url=adapter.get_public_url(thumb_key),
        asset_type=asset.asset_type,
        mime_type="image/webp" if asset.main_storage_key else asset.mime_type,
        width=asset.width,
        height=asset.height,
        duration_seconds=asset.duration_seconds,
        alt_text=asset.alt_text,
        blur_data_url=asset.blur_data_url,
        variants_json=asset.variants_json,
        product_id=asset.product_id,
        sort_order=asset.sort_order,
        status=asset.status,
        created_at=asset.created_at,
    )


@router.post("/signed-upload", response_model=SignedUploadResponse)
def create_signed_upload_url(payload: SignedUploadRequest) -> SignedUploadResponse:
    """Issue a signed direct-upload URL using the active storage driver (`local` or `s3`)."""
    settings = get_settings()
    allowed = ALLOWED_IMAGE_MIMES if payload.asset_type == "images" else ALLOWED_VIDEO_MIMES
    if payload.content_type not in allowed:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported content type '{payload.content_type}' for {payload.asset_type}.",
        )
    if payload.max_bytes > settings.media_max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Requested size exceeds limit of {settings.media_max_upload_bytes} bytes.",
        )

    now = datetime.now(UTC)
    asset_id = payload.asset_id or uuid4().hex[:16]
    ext = payload.ext.lower().lstrip(".")
    object_key = f"media/{payload.asset_type}/{now:%Y}/{now:%m}/{asset_id}/{payload.variant}.{ext}"

    adapter = get_storage_adapter()
    spec = adapter.create_signed_upload(
        object_key=object_key,
        content_type=payload.content_type,
        max_bytes=payload.max_bytes,
    )
    return SignedUploadResponse(
        driver=spec.driver,
        object_key=spec.object_key,
        upload_url=spec.upload_url,
        method=spec.method,
        headers=spec.headers,
        expires_at=spec.expires_at,
        public_url=spec.public_url,
    )


@router.put("/upload")
async def upload_local_media(
    request: Request,
    key: str = Query(..., min_length=1),
    content_type: str = Query(..., min_length=1),
    max_bytes: int = Query(..., gt=0),
    expires: int = Query(..., gt=0),
    sig: str = Query(..., min_length=1),
) -> JSONResponse:
    """Receive a signed direct upload when MEDIA_STORAGE_DRIVER=local."""
    adapter = get_storage_adapter()
    if not isinstance(adapter, LocalStorageAdapter):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Local upload endpoint is disabled when using the s3 storage driver.",
        )

    settings = get_settings()
    effective_max = min(max_bytes, settings.media_max_upload_bytes)
    try:
        verified_key = adapter.verify_signed_upload(
            object_key=key,
            content_type=content_type,
            max_bytes=max_bytes,
            expires_at=expires,
            signature=sig,
        )
    except StorageError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    body = await request.body()
    if len(body) > effective_max:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Upload exceeds maximum allowed size of {effective_max} bytes.",
        )
    if not body:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload payload is empty.",
        )

    try:
        scan_bytes_with_clamav(body, verified_key)
    except MalwareDetectedError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    public_url = adapter.put_bytes(verified_key, body, content_type)
    return JSONResponse(
        status_code=status.HTTP_201_CREATED,
        content={"object_key": verified_key, "size": len(body), "public_url": public_url},
    )


@router.post("/register", response_model=MediaAssetResponse, status_code=status.HTTP_201_CREATED)
def register_media_asset(
    payload: MediaAssetRegisterRequest,
    db: Session = Depends(get_db),  # noqa: B008
) -> MediaAssetResponse:
    """Register or update a processed media asset metadata record in MySQL."""
    asset = upsert_media_asset(db, payload)
    return _to_asset_response(asset)


@router.get("/assets", response_model=list[MediaAssetResponse])
def get_media_assets(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),  # noqa: B008
) -> list[MediaAssetResponse]:
    """List registered media assets with resolved public URLs."""
    return [_to_asset_response(asset) for asset in list_media_assets(db, limit=limit)]


@router.get("/assets/{asset_id}", response_model=MediaAssetResponse)
def get_media_asset(
    asset_id: int,
    db: Session = Depends(get_db),  # noqa: B008
) -> MediaAssetResponse:
    """Fetch a single registered media asset."""
    asset = get_media_asset_by_id(db, asset_id)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media asset not found.")
    return _to_asset_response(asset)


@router.get("/files/{object_key:path}", response_model=None)
@router.head("/files/{object_key:path}", include_in_schema=False, response_model=None)
def serve_local_media(
    object_key: str,
    db: Session = Depends(get_db),  # noqa: B008
) -> FileResponse | RedirectResponse:
    """Serve files from local media storage in dev when MEDIA_STORAGE_DRIVER=local."""
    adapter = get_storage_adapter()
    if not isinstance(adapter, LocalStorageAdapter):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Local media serving is disabled when using the s3 storage driver.",
        )

    if any(part.startswith(".") for part in object_key.split("/")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    try:
        path = adapter.resolve_path(object_key)
    except StorageError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if path.suffix.lower() not in ALLOWED_MEDIA_EXTENSIONS:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="File type not allowed.")

    if not path.is_file():
        # Follow 301 alias for moved/reorganized keys (e.g. old hash-sharded paths).
        alias_new_key = db.scalar(
            select(MediaKeyAlias.new_key).where(MediaKeyAlias.old_key == object_key.lower())
        )
        if alias_new_key:
            return RedirectResponse(
                url=media_url(alias_new_key),
                status_code=status.HTTP_301_MOVED_PERMANENTLY,
                headers={"Cache-Control": "public, max-age=86400"},
            )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media file not found.")

    guessed_type, _ = mimetypes.guess_type(path.name)
    media_type = guessed_type
    if path.suffix.lower() == ".avif":
        media_type = "image/avif"
    elif path.suffix.lower() == ".webp":
        media_type = "image/webp"

    return FileResponse(
        path=path,
        media_type=media_type or "application/octet-stream",
        headers={
            "Cache-Control": "public, max-age=31536000, immutable",
            "X-Content-Type-Options": "nosniff",
        },
    )
