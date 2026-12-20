"""Admin media library & multipart upload pipeline (writes into sharded 1.15 /media layout)."""

from __future__ import annotations

import shutil
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import REPO_ROOT, get_settings
from app.core.database import get_db
from app.core.errors import get_alert_summary
from app.core.media_paths import (
    build_product_folder_relpath,
    extract_product_code,
    normalize_folder_date,
)
from app.core.ulid import generate_ulid
from app.core.urls import media_url
from app.integrations.clamav import MalwareDetectedError, scan_bytes_with_clamav
from app.integrations.storage import LocalStorageAdapter, get_storage_adapter
from app.models.catalog import MediaAsset, MediaVariant, Product, ProductMedia, StoredFile
from app.models.user import User
from app.repositories.media import upsert_media_asset
from app.routers.admin import require_permission
from app.schemas.admin import AdminMediaRegister, AdminMediaUpdate
from app.schemas.media import (
    ALLOWED_IMAGE_MIMES,
    ALLOWED_VIDEO_MIMES,
    MediaAssetRegisterRequest,
    SignedUploadRequest,
    SignedUploadResponse,
)
from app.services.audit import record_audit_log

MEDIA_PROC_DIR = REPO_ROOT / "media" / "processing"
if str(MEDIA_PROC_DIR) not in sys.path:
    sys.path.insert(0, str(MEDIA_PROC_DIR))

import process_media  # noqa: E402

router = APIRouter(prefix="/admin/media", tags=["admin-media"])


def _next_product_seq(db: Session, product_id: int) -> int:
    existing = list(
        db.scalars(
            select(MediaAsset.sort_order).where(
                MediaAsset.product_id == product_id,
                MediaAsset.deleted_at.is_(None),
            )
        ).all()
    )
    return (max(existing) if existing else 0) + 1


@router.get("")
def admin_list_media(
    product_id: int | None = None,
    unlinked: bool = False,
    before_id: int | None = None,
    limit: int = Query(default=48, ge=1, le=100),
    _: User = Depends(require_permission("media:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    stmt = select(MediaAsset).where(MediaAsset.deleted_at.is_(None))
    if product_id is not None:
        stmt = stmt.where(MediaAsset.product_id == product_id)
    if unlinked:
        stmt = stmt.where(MediaAsset.product_id.is_(None))
    if before_id is not None:
        stmt = stmt.where(MediaAsset.id < before_id)

    rows = list(db.scalars(stmt.order_by(MediaAsset.id.desc()).limit(limit + 1)).all())
    has_more = len(rows) > limit
    page = rows[:limit]

    # Map primary flags in one query (no N+1).
    primary_map: dict[tuple[int, int], bool] = {}
    asset_ids = [m.id for m in page]
    if asset_ids:
        links = list(
            db.scalars(select(ProductMedia).where(ProductMedia.asset_id.in_(asset_ids))).all()
        )
        for lnk in links:
            primary_map[(lnk.product_id, lnk.asset_id)] = bool(lnk.is_primary)

    return {
        "items": [
            {
                "id": m.id,
                "public_id": m.public_id,
                "storage_key": m.storage_key or m.object_key,
                "object_key": m.object_key,
                "public_url": media_url(m.storage_key or m.object_key),
                "kind": m.kind,
                "mime": m.mime or m.mime_type,
                "width": m.width,
                "height": m.height,
                "alt_text": m.alt_text,
                "blur_data_url": m.blur_data_url,
                "product_id": m.product_id,
                "sort_order": m.sort_order,
                "is_primary": (
                    primary_map.get((m.product_id, m.id), False)
                    if m.product_id is not None
                    else False
                ),
                "status": m.status,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in page
        ],
        "next_cursor": page[-1].id if has_more and page else None,
        "has_more": has_more,
    }


@router.get("/quarantine")
def admin_list_quarantined_media(
    _: User = Depends(require_permission("media:read")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """List quarantined media assets and rolling error-rate alert counters."""
    rows = list(
        db.scalars(
            select(MediaAsset)
            .where(MediaAsset.status == "quarantined", MediaAsset.deleted_at.is_(None))
            .order_by(MediaAsset.id.desc())
            .limit(100)
        ).all()
    )
    return {
        "items": [
            {
                "id": m.id,
                "public_id": m.public_id,
                "storage_key": m.storage_key or m.object_key,
                "kind": m.kind,
                "mime": m.mime or m.mime_type,
                "alt_text": m.alt_text,
                "status": m.status,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in rows
        ],
        "total": len(rows),
        "alerts": get_alert_summary(),
    }


@router.post("/regenerate-previews")
def admin_regenerate_previews(
    request: Request,
    limit: int | None = Query(default=None, ge=1, le=2000),
    actor: User = Depends(require_permission("media:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Regenerate 1200x630 progressive JPEG social preview cards and stored_files rows."""
    import generate_previews  # type: ignore[import-not-found]

    counts = generate_previews.generate_all_previews(apply=True, skip_existing=False, limit=limit)
    record_audit_log(
        db,
        actor,
        "regenerate_previews",
        "media_asset",
        0,
        after=counts,
        request=request,
    )
    return {"status": "ok", "counts": counts}


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def admin_upload_media_file(
    request: Request,
    file: UploadFile = File(...),  # noqa: B008
    alt_text: str = Form(..., min_length=3, max_length=300),
    product_id: int | None = Form(default=None),
    scope: str = Form(default="site"),
    is_primary: bool = Form(default=False),
    actor: User = Depends(require_permission("media:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Validate, strip EXIF GPS, process AVIF/WebP variants into sharded /media, and save rows."""
    clean_alt = alt_text.strip()
    if len(clean_alt) < 3:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Alt text is required (at least 3 characters).",
        )

    settings = get_settings()
    data = await file.read()
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty."
        )
    if len(data) > settings.media_max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds limit of {settings.media_max_upload_bytes // (1024 * 1024)} MB.",
        )

    try:
        scan_bytes_with_clamav(data, file.filename or "upload")
    except MalwareDetectedError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    product: Product | None = None
    seq = 1
    if product_id is not None:
        product = db.get(Product, product_id)
        if product is None or product.deleted_at is not None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
        seq = _next_product_seq(db, product.id)

    clean_scope = scope.strip().lower()
    if clean_scope not in {"collections", "guides", "site"}:
        clean_scope = "site"

    tmp_dir = Path(tempfile.mkdtemp(prefix="bi_upload_"))
    try:
        suffix = Path(file.filename or "upload.jpg").suffix.lower() or ".jpg"
        tmp_src = tmp_dir / f"source{suffix}"
        tmp_src.write_bytes(data)

        try:
            sniffed_mime = process_media.sniff_mime(tmp_src)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=str(exc),
            ) from exc

        if sniffed_mime not in ALLOWED_IMAGE_MIMES:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=f"Unsupported image type '{sniffed_mime}'. Upload JPEG, PNG, WebP, or AVIF.",
            )

        storage = get_storage_adapter()
        now = datetime.now(UTC)
        folder_date_str: str | None = None
        folder_relpath: str | None = None
        product_code_str: str | None = None
        if product is not None:
            folder_date_str = normalize_folder_date(
                product.media_folder_date or product.created_at or now
            )
            if product.media_folder_name:
                folder_relpath = product.media_folder_name
            else:
                first_sku = product.variants[0].sku if product.variants else None
                product_code_str = extract_product_code(
                    first_sku, product.name, product.public_id
                )
                folder_relpath = build_product_folder_relpath(
                    product_code=product_code_str,
                    slug=product.slug,
                    folder_date=folder_date_str,
                )
                product.media_folder_date = datetime.strptime(
                    folder_date_str, "%Y-%m-%d"
                ).date()
                product.media_folder_name = folder_relpath
                db.commit()
        asset_id_tok = process_media.sha256_prefix(tmp_src, length=16)
        manifest = process_media.process_image(
            source_path=tmp_src,
            mime_type=sniffed_mime,
            asset_id=asset_id_tok,
            year_month=(f"{now.year:04d}", f"{now.month:02d}"),
            derived_root=tmp_dir / "work",
            storage=storage,
            product_public_id=product.public_id if product else None,
            product_slug=(product.slug if product else Path(file.filename or "upload").stem),
            product_code=product_code_str,
            folder_date=folder_date_str or now.strftime("%Y-%m-%d"),
            folder_relpath=folder_relpath,
            seq=seq,
            scope=clean_scope,
            store_original=True,
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    asset = upsert_media_asset(
        db,
        MediaAssetRegisterRequest(
            object_key=manifest["object_key"],
            asset_type="image",
            mime_type="image/webp",
            width=manifest.get("width"),
            height=manifest.get("height"),
            duration_seconds=None,
            alt_text=clean_alt,
            blur_data_url=manifest.get("blur_data_url"),
            variants_json=manifest.get("variants"),
            product_id=product.id if product else None,
            sort_order=seq,
            status="ready",
        ),
    )

    for sf in manifest.get("stored_files") or []:
        existing_sf = db.scalar(select(StoredFile).where(StoredFile.storage_key == sf["key"]))
        if existing_sf is None:
            db.add(
                StoredFile(
                    public_id=generate_ulid(),
                    storage_key=sf["key"],
                    kind=sf["kind"],
                    mime=sf["mime"],
                    bytes=int(sf["bytes"]),
                    width=sf.get("width"),
                    height=sf.get("height"),
                    checksum_sha256=sf["checksum"],
                    status="ready",
                )
            )
        else:
            existing_sf.bytes = int(sf["bytes"])
            existing_sf.checksum_sha256 = sf["checksum"]
            existing_sf.status = "ready"

    if product is not None and (is_primary or product.primary_media_id is None):
        product.primary_media_id = asset.id
        links = list(
            db.scalars(select(ProductMedia).where(ProductMedia.product_id == product.id)).all()
        )
        for lnk in links:
            lnk.is_primary = lnk.asset_id == asset.id

    db.commit()
    db.refresh(asset)
    record_audit_log(
        db,
        actor,
        "upload",
        "media_asset",
        asset.id,
        after={
            "storage_key": asset.storage_key or asset.object_key,
            "product_id": asset.product_id,
            "alt_text": clean_alt,
            "exif_gps_stripped": manifest.get("exif_gps_detected_and_stripped"),
        },
        request=request,
    )
    rel_key = asset.storage_key or asset.object_key
    return {
        "id": asset.id,
        "public_id": asset.public_id,
        "storage_key": rel_key,
        "object_key": asset.object_key,
        "public_url": media_url(rel_key),
        "alt_text": asset.alt_text,
        "product_id": asset.product_id,
        "sort_order": asset.sort_order,
        "width": asset.width,
        "height": asset.height,
        "exif_gps_stripped": manifest.get("exif_gps_detected_and_stripped"),
    }


@router.post("/upload-url", response_model=SignedUploadResponse)
def admin_media_upload_url(
    payload: SignedUploadRequest,
    _: User = Depends(require_permission("media:write")),  # noqa: B008
) -> SignedUploadResponse:
    settings = get_settings()
    allowed = ALLOWED_IMAGE_MIMES if payload.asset_type == "images" else ALLOWED_VIDEO_MIMES
    if payload.content_type not in allowed:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported media content type.",
        )
    if payload.max_bytes > settings.media_max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="File exceeds max upload size.",
        )
    now = datetime.now(UTC)
    asset_id = payload.asset_id or uuid4().hex[:16]
    ext = payload.ext.lower().lstrip(".")
    object_key = f"import/{now:%Y}/{now:%m}/{asset_id}-{payload.variant}.{ext}"
    spec = get_storage_adapter().create_signed_upload(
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


@router.post("/register", status_code=status.HTTP_201_CREATED)
def admin_register_media(
    payload: AdminMediaRegister,
    request: Request,
    actor: User = Depends(require_permission("media:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    asset = upsert_media_asset(
        db,
        MediaAssetRegisterRequest(
            object_key=payload.object_key,
            asset_type=payload.asset_type,
            mime_type=payload.mime_type,
            width=payload.width,
            height=payload.height,
            alt_text=payload.alt_text.strip(),
            product_id=payload.product_id,
            sort_order=payload.sort_order,
            status=payload.status,
        ),
    )
    rel_key = asset.storage_key or asset.object_key
    record_audit_log(
        db,
        actor,
        "register",
        "media_asset",
        asset.id,
        after={"storage_key": rel_key, "product_id": asset.product_id},
        request=request,
    )
    return {
        "id": asset.id,
        "storage_key": rel_key,
        "object_key": asset.object_key,
        "public_url": media_url(rel_key),
        "alt_text": asset.alt_text,
        "product_id": asset.product_id,
    }


@router.patch("/{media_id}")
def admin_update_media(
    media_id: int,
    payload: AdminMediaUpdate,
    request: Request,
    actor: User = Depends(require_permission("media:write")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    asset = db.get(MediaAsset, media_id)
    if asset is None or asset.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media asset not found.")

    changes = payload.model_dump(exclude_unset=True)
    is_primary = changes.pop("is_primary", None)
    before = {k: getattr(asset, k) for k in changes}
    for field, value in changes.items():
        setattr(asset, field, value)

    if asset.product_id is not None and (
        is_primary is not None or "sort_order" in changes or "product_id" in changes
    ):
        link = db.scalar(
            select(ProductMedia).where(
                ProductMedia.product_id == asset.product_id,
                ProductMedia.asset_id == asset.id,
            )
        )
        if link is None:
            link = ProductMedia(
                product_id=asset.product_id,
                asset_id=asset.id,
                sort_order=asset.sort_order,
                is_primary=bool(is_primary),
            )
            db.add(link)
        elif "sort_order" in changes:
            link.sort_order = asset.sort_order
        if is_primary:
            all_links = list(
                db.scalars(
                    select(ProductMedia).where(ProductMedia.product_id == asset.product_id)
                ).all()
            )
            for other in all_links:
                other.is_primary = other.asset_id == asset.id

    db.commit()
    after = {k: getattr(asset, k) for k in changes}
    if is_primary is not None:
        after["is_primary"] = bool(is_primary)
    record_audit_log(
        db, actor, "update", "media_asset", asset.id, before=before, after=after, request=request
    )
    return {
        "id": asset.id,
        "product_id": asset.product_id,
        "alt_text": asset.alt_text,
        "sort_order": asset.sort_order,
    }


@router.delete("/{media_id}")
def admin_delete_media(
    media_id: int,
    request: Request,
    actor: User = Depends(require_permission("media:delete")),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Delete a media asset's disk files, stored_files rows, variants, and link together."""
    asset = db.get(MediaAsset, media_id)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media asset not found.")

    rel_key = asset.storage_key or asset.object_key
    keys_to_delete: set[str] = {rel_key}
    for mv in db.scalars(select(MediaVariant).where(MediaVariant.asset_id == asset.id)).all():
        keys_to_delete.add(mv.storage_key)

    # Also match sibling original/blur files under the same product/slug/seq stem.
    filename = rel_key.rsplit("/", 1)[-1]
    stem_match = filename.rsplit("-", 1)[0] if "-" in filename else ""
    if stem_match and rel_key.startswith("products/"):
        parts = rel_key.split("/")
        prod_prefix = "/".join(parts[:3]) + "/"
        sibling_rows = list(
            db.scalars(select(StoredFile).where(StoredFile.storage_key.like(f"{prod_prefix}%"))).all()
        )
        for sf in sibling_rows:
            sf_name = sf.storage_key.rsplit("/", 1)[-1]
            if sf_name.startswith(stem_match):
                keys_to_delete.add(sf.storage_key)

    # Delete physical files via storage adapter.
    adapter = get_storage_adapter()
    removed_files = 0
    for key in sorted(keys_to_delete):
        if isinstance(adapter, LocalStorageAdapter):
            path = adapter.resolve_path(key)
            if path.is_file():
                path.unlink()
                removed_files += 1
        elif adapter.exists(key):
            adapter.delete(key)
            removed_files += 1

    # Remove DB rows together.
    sf_to_delete = list(
        db.scalars(select(StoredFile).where(StoredFile.storage_key.in_(keys_to_delete))).all()
    )
    for sf in sf_to_delete:
        db.delete(sf)
    for lnk in db.scalars(select(ProductMedia).where(ProductMedia.asset_id == asset.id)).all():
        db.delete(lnk)
    db.delete(asset)
    db.commit()

    record_audit_log(
        db,
        actor,
        "delete",
        "media_asset",
        media_id,
        before={"storage_key": rel_key, "product_id": asset.product_id},
        after={"removed_files": removed_files, "removed_stored_file_rows": len(sf_to_delete)},
        request=request,
    )
    return {"status": "deleted", "removed_files": removed_files}
