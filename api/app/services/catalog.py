from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.integrations.storage import StorageAdapter
from app.models.catalog import MediaAsset, Product
from app.repositories.catalog import (
    ProductFilterParams,
    get_catalog_facets,
    get_collection_by_slug,
    get_product_by_slug,
    get_product_collections,
    get_related_products,
    get_sorted_media,
    get_verified_review_summary,
    list_collections_with_counts,
    list_products_paginated,
)
from app.schemas.catalog import (
    CatalogFacets,
    CollectionDetail,
    CollectionSummary,
    FacetOption,
    ProductDetail,
    ProductListItem,
    ProductListResponse,
    ProductMediaOut,
    ProductVariantOut,
    ReviewSummary,
)


def _to_media_out(asset: MediaAsset, storage: StorageAdapter) -> ProductMediaOut:
    main_key = asset.main_storage_key or asset.object_key
    thumb_key = asset.thumb_storage_key or main_key
    return ProductMediaOut(
        id=asset.id,
        object_key=main_key,
        main_storage_key=asset.main_storage_key,
        thumb_storage_key=asset.thumb_storage_key,
        public_url=storage.get_public_url(main_key),
        thumb_url=storage.get_public_url(thumb_key),
        asset_type=asset.asset_type,
        mime_type="image/webp" if asset.main_storage_key else asset.mime_type,
        width=asset.width,
        height=asset.height,
        alt_text=asset.alt_text,
        blur_data_url=asset.blur_data_url,
        sort_order=asset.sort_order,
    )


def _compute_real_badge(product: Product) -> str | None:
    """Compute product badge strictly from real DB metrics (PROMPT.md 1.17)."""
    settings = get_settings()
    if (
        settings.badge_bestseller_min_orders > 0
        and product.order_count >= settings.badge_bestseller_min_orders
    ):
        return "Bestseller"
    if settings.badge_new_days > 0 and product.created_at is not None:
        created = (
            product.created_at
            if product.created_at.tzinfo is not None
            else product.created_at.replace(tzinfo=UTC)
        )
        age_days = (datetime.now(UTC) - created).days
        if 0 <= age_days <= settings.badge_new_days:
            return "New"
    return None


def _to_product_list_item(product: Product, storage: StorageAdapter) -> ProductListItem:
    media = get_sorted_media(product)
    active_variants = sorted(
        (v for v in product.variants if v.status == "active"),
        key=lambda v: (v.sort_order, v.price_paise),
    )
    return ProductListItem(
        id=product.id,
        slug=product.slug,
        name=product.name,
        occasion=product.occasion,
        style=product.style,
        badge=_compute_real_badge(product),
        short_description=product.short_description,
        starting_price_paise=product.starting_price_paise,
        is_featured=product.is_featured,
        primary_media=_to_media_out(media[0], storage) if media else None,
        available_sizes=[v.size_label for v in active_variants],
        created_at=product.created_at,
    )


def fetch_collections(session: Session) -> list[CollectionSummary]:
    rows = list_collections_with_counts(session)
    return [
        CollectionSummary(
            id=col.id,
            slug=col.slug,
            name=col.name,
            collection_type=col.collection_type,
            intro_copy=col.intro_copy,
            sort_order=col.sort_order,
            product_count=count,
        )
        for col, count in rows
    ]


def fetch_collection_detail(session: Session, slug: str) -> CollectionDetail | None:
    row = get_collection_by_slug(session, slug)
    if row is None:
        return None
    col, count = row
    return CollectionDetail(
        id=col.id,
        slug=col.slug,
        name=col.name,
        collection_type=col.collection_type,
        intro_copy=col.intro_copy,
        sort_order=col.sort_order,
        product_count=count,
        seo_title=col.seo_title,
        seo_description=col.seo_description,
    )


def fetch_products(
    session: Session,
    params: ProductFilterParams,
    storage: StorageAdapter,
) -> ProductListResponse:
    items, total, total_pages = list_products_paginated(session, params)
    occasions, styles, sizes = get_catalog_facets(session)

    facets = CatalogFacets(
        occasions=[FacetOption(value=v.lower(), label=v, count=c) for v, c in occasions],
        styles=[FacetOption(value=v.lower(), label=v, count=c) for v, c in styles],
        sizes=[FacetOption(value=v, label=v, count=c) for v, c in sizes],
    )
    return ProductListResponse(
        items=[_to_product_list_item(p, storage) for p in items],
        total=total,
        page=params.page,
        page_size=params.page_size,
        total_pages=total_pages,
        facets=facets,
    )


def fetch_product_detail(
    session: Session,
    slug: str,
    storage: StorageAdapter,
) -> ProductDetail | None:
    product = get_product_by_slug(session, slug)
    if product is None:
        return None

    variants = sorted(
        (v for v in product.variants if v.status == "active"),
        key=lambda v: (v.sort_order, v.price_paise),
    )
    collections = get_product_collections(session, product.id)
    media = get_sorted_media(product)
    review_count = product.review_count
    avg_rating = float(product.rating_average) if review_count > 0 else None
    if review_count == 0:
        review_count, avg_rating = get_verified_review_summary(session, product.id)
    related = get_related_products(session, product, limit=3)

    return ProductDetail(
        id=product.id,
        slug=product.slug,
        name=product.name,
        occasion=product.occasion,
        style=product.style,
        badge=product.badge,
        short_description=product.short_description,
        description=product.description,
        fabric_details=product.fabric_details,
        care_instructions=product.care_instructions,
        hsn_code=product.hsn_code,
        starting_price_paise=product.starting_price_paise,
        is_featured=product.is_featured,
        seo_title=product.seo_title,
        seo_description=product.seo_description,
        variants=[
            ProductVariantOut(
                id=v.id,
                sku=v.sku,
                size_label=v.size_label,
                width_ft=v.width_ft,
                height_ft=v.height_ft,
                price_paise=v.price_paise,
                compare_at_paise=v.compare_at_paise,
                sort_order=v.sort_order,
                status=v.status,
                stock_qty=v.stock_qty,
            )
            for v in variants
        ],
        collections=[
            CollectionSummary(
                id=c.id,
                slug=c.slug,
                name=c.name,
                collection_type=c.collection_type,
                intro_copy=c.intro_copy,
                sort_order=c.sort_order,
            )
            for c in collections
        ],
        media=[_to_media_out(m, storage) for m in media],
        review_summary=ReviewSummary(review_count=review_count, average_rating=avg_rating),
        related=[_to_product_list_item(r, storage) for r in related],
        created_at=product.created_at,
    )
