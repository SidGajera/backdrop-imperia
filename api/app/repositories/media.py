from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.catalog import MediaAsset
from app.schemas.media import MediaAssetRegisterRequest


def upsert_media_asset(session: Session, payload: MediaAssetRegisterRequest) -> MediaAsset:
    existing = session.scalar(
        select(MediaAsset).where(MediaAsset.object_key == payload.object_key)
    )
    if existing is None:
        asset = MediaAsset(
            object_key=payload.object_key,
            asset_type=payload.asset_type,
            mime_type=payload.mime_type,
            width=payload.width,
            height=payload.height,
            duration_seconds=payload.duration_seconds,
            alt_text=payload.alt_text,
            blur_data_url=payload.blur_data_url,
            variants_json=payload.variants_json,
            product_id=payload.product_id,
            sort_order=payload.sort_order,
            status=payload.status,
        )
        session.add(asset)
        session.commit()
        session.refresh(asset)
        return asset

    existing.asset_type = payload.asset_type
    existing.mime_type = payload.mime_type
    existing.width = payload.width
    existing.height = payload.height
    existing.duration_seconds = payload.duration_seconds
    existing.alt_text = payload.alt_text
    existing.blur_data_url = payload.blur_data_url
    existing.variants_json = payload.variants_json
    existing.product_id = payload.product_id
    existing.sort_order = payload.sort_order
    existing.status = payload.status
    session.commit()
    session.refresh(existing)
    return existing


def list_media_assets(session: Session, limit: int = 50) -> list[MediaAsset]:
    stmt = (
        select(MediaAsset)
        .order_by(MediaAsset.created_at.desc(), MediaAsset.id.desc())
        .limit(limit)
    )
    return list(session.scalars(stmt).all())


def get_media_asset_by_id(session: Session, asset_id: int) -> MediaAsset | None:
    return session.get(MediaAsset, asset_id)
