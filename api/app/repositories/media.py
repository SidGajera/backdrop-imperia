import hashlib
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.storage_keys import validate_storage_key
from app.models.catalog import MediaAsset, MediaVariant, ProductMedia
from app.schemas.media import MediaAssetRegisterRequest


def _to_relative_storage_key(object_key: str) -> str:
    clean = object_key.strip().lstrip("/")
    if urlparse(clean).scheme.lower() in {"http", "https"}:
        raise ValueError("Refusing to store a full URL in media storage_key.")
    if clean.startswith("media/"):
        clean = clean[len("media/") :]
    return validate_storage_key(clean.lower())


def _sync_variants_and_product_link(
    session: Session,
    asset: MediaAsset,
    payload: MediaAssetRegisterRequest,
) -> None:
    if payload.product_id is not None:
        link = session.scalar(
            select(ProductMedia).where(
                ProductMedia.product_id == payload.product_id,
                ProductMedia.asset_id == asset.id,
            )
        )
        if link is None:
            has_primary = session.scalar(
                select(ProductMedia.asset_id)
                .where(
                    ProductMedia.product_id == payload.product_id,
                    ProductMedia.is_primary.is_(True),
                )
                .limit(1)
            )
            session.add(
                ProductMedia(
                    product_id=payload.product_id,
                    asset_id=asset.id,
                    sort_order=payload.sort_order,
                    is_primary=has_primary is None,
                )
            )
        else:
            link.sort_order = payload.sort_order

    if isinstance(payload.variants_json, dict):
        for width_str, entry in payload.variants_json.items():
            if not isinstance(entry, dict):
                continue
            var_name = f"{width_str}w"
            if var_name not in {"320w", "640w", "960w", "1280w", "1920w"}:
                continue
            w_val = entry.get("width")
            h_val = entry.get("height")
            for fmt in ("webp", "avif"):
                fmt_obj = entry.get(fmt)
                if not isinstance(fmt_obj, dict) or not fmt_obj.get("key"):
                    continue
                rel_vk = _to_relative_storage_key(str(fmt_obj["key"]))
                existing_v = session.scalar(
                    select(MediaVariant).where(
                        MediaVariant.asset_id == asset.id,
                        MediaVariant.variant == var_name,
                        MediaVariant.format == fmt,
                    )
                )
                if existing_v is None:
                    session.add(
                        MediaVariant(
                            asset_id=asset.id,
                            variant=var_name,
                            format=fmt,
                            storage_key=rel_vk,
                            width=w_val,
                            height=h_val,
                            bytes=fmt_obj.get("bytes"),
                        )
                    )
                else:
                    existing_v.storage_key = rel_vk
                    existing_v.width = w_val
                    existing_v.height = h_val
                    existing_v.bytes = fmt_obj.get("bytes")


def upsert_media_asset(session: Session, payload: MediaAssetRegisterRequest) -> MediaAsset:
    rel_key = _to_relative_storage_key(payload.object_key)
    checksum = hashlib.sha256(f"key:{rel_key}".encode()).hexdigest()
    kind = "video" if payload.asset_type.lower() == "video" else "image"

    existing = session.scalar(
        select(MediaAsset).where(MediaAsset.object_key == payload.object_key)
    )
    if existing is None:
        asset = MediaAsset(
            object_key=payload.object_key,
            storage_key=rel_key,
            kind=kind,
            asset_type=payload.asset_type,
            mime=payload.mime_type,
            mime_type=payload.mime_type,
            checksum_sha256=checksum,
            width=payload.width,
            height=payload.height,
            duration_seconds=payload.duration_seconds,
            alt_text=payload.alt_text,
            blur_hash=payload.blur_data_url,
            blur_data_url=payload.blur_data_url,
            variants_json=payload.variants_json,
            product_id=payload.product_id,
            sort_order=payload.sort_order,
            status=payload.status,
        )
        session.add(asset)
        session.flush()
        _sync_variants_and_product_link(session, asset, payload)
        session.commit()
        session.refresh(asset)
        return asset

    existing.storage_key = rel_key
    existing.kind = kind
    existing.asset_type = payload.asset_type
    existing.mime = payload.mime_type
    existing.mime_type = payload.mime_type
    if not existing.checksum_sha256:
        existing.checksum_sha256 = checksum
    existing.width = payload.width
    existing.height = payload.height
    existing.duration_seconds = payload.duration_seconds
    existing.alt_text = payload.alt_text
    existing.blur_hash = payload.blur_data_url
    existing.blur_data_url = payload.blur_data_url
    existing.variants_json = payload.variants_json
    existing.product_id = payload.product_id
    existing.sort_order = payload.sort_order
    existing.status = payload.status
    session.flush()
    _sync_variants_and_product_link(session, existing, payload)
    session.commit()
    session.refresh(existing)
    return existing


def list_media_assets(session: Session, limit: int = 50) -> list[MediaAsset]:
    stmt = (
        select(MediaAsset)
        .where(MediaAsset.deleted_at.is_(None))
        .order_by(MediaAsset.created_at.desc(), MediaAsset.id.desc())
        .limit(limit)
    )
    return list(session.scalars(stmt).all())


def get_media_asset_by_id(session: Session, asset_id: int) -> MediaAsset | None:
    return session.get(MediaAsset, asset_id)
