from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.integrations.storage import get_storage_adapter
from app.models.catalog import Collection, Product, ProductMedia
from app.repositories.catalog import ProductFilterParams
from app.schemas.catalog import (
    CollectionDetail,
    CollectionSummary,
    ProductDetail,
    ProductListResponse,
    ProductSort,
)
from app.services.catalog import (
    fetch_collection_detail,
    fetch_collections,
    fetch_product_detail,
    fetch_products,
)

router = APIRouter(tags=["catalog"])


def _split_csv(values: list[str] | None) -> tuple[str, ...]:
    if not values:
        return ()
    result: list[str] = []
    for item in values:
        for part in item.split(","):
            cleaned = part.strip()
            if cleaned:
                result.append(cleaned)
    return tuple(result)


@router.get("/collections", response_model=list[CollectionSummary])
def list_collections(db: Session = Depends(get_db)) -> list[CollectionSummary]:  # noqa: B008
    return fetch_collections(db)


@router.get("/collections/{slug}", response_model=CollectionDetail)
def get_collection(slug: str, db: Session = Depends(get_db)) -> CollectionDetail:  # noqa: B008
    col = fetch_collection_detail(db, slug)
    if col is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found.")
    return col


@router.get("/products/suggest")
def suggest_products(
    q: str = Query(default="", max_length=120),
    limit: int = Query(default=6, ge=1, le=12),
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Fast typeahead suggestions for products (with photos) and collections."""
    term = q.strip()
    if len(term) < 2:
        return {"products": [], "collections": []}

    like = f"%{term}%"
    has_media = select(ProductMedia.product_id).distinct()
    prods = list(
        db.scalars(
            select(Product)
            .where(
                Product.status == "published",
                Product.deleted_at.is_(None),
                Product.id.in_(has_media),
                or_(
                    Product.name.ilike(like),
                    Product.slug.ilike(like),
                    Product.occasion.ilike(like),
                    Product.style.ilike(like),
                ),
            )
            .options(selectinload(Product.media_assets))
            .order_by(Product.order_count.desc(), Product.is_featured.desc(), Product.id.asc())
            .limit(limit)
        ).all()
    )
    cols = list(
        db.scalars(
            select(Collection)
            .where(
                Collection.status == "published",
                or_(
                    func.lower(Collection.name).like(like.lower()),
                    func.lower(Collection.slug).like(like.lower()),
                ),
            )
            .order_by(Collection.sort_order.asc())
            .limit(4)
        ).all()
    )
    storage = get_storage_adapter()
    return {
        "products": [
            {
                "slug": p.slug,
                "name": p.name,
                "occasion": p.occasion,
                "starting_price_paise": p.starting_price_paise,
                "thumb_key": (
                    (p.media_assets[0].thumb_storage_key or p.media_assets[0].object_key)
                    if p.media_assets
                    else None
                ),
                "image_url": (
                    storage.get_public_url(
                        p.media_assets[0].thumb_storage_key or p.media_assets[0].object_key
                    )
                    if p.media_assets
                    else None
                ),
            }
            for p in prods
        ],
        "collections": [{"slug": c.slug, "name": c.name} for c in cols],
    }


@router.get("/products", response_model=ProductListResponse)
def list_products(
    q: str | None = Query(default=None, max_length=120),
    occasion: list[str] | None = Query(default=None),  # noqa: B008
    style: list[str] | None = Query(default=None),  # noqa: B008
    collection: str | None = Query(default=None, max_length=180),
    size: list[str] | None = Query(default=None),  # noqa: B008
    min_price_paise: int | None = Query(default=None, ge=0),
    max_price_paise: int | None = Query(default=None, ge=0),
    sort: ProductSort = Query(default="featured"),  # noqa: B008
    page: int = Query(default=1, ge=1, le=50),
    page_size: int = Query(default=24, ge=1, le=48),
    db: Session = Depends(get_db),  # noqa: B008
) -> ProductListResponse:
    if (
        min_price_paise is not None
        and max_price_paise is not None
        and min_price_paise > max_price_paise
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="min_price_paise cannot exceed max_price_paise.",
        )

    params = ProductFilterParams(
        q=q,
        occasions=_split_csv(occasion),
        styles=_split_csv(style),
        collection_slug=collection,
        sizes=_split_csv(size),
        min_price_paise=min_price_paise,
        max_price_paise=max_price_paise,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    return fetch_products(db, params, get_storage_adapter())


@router.get("/products/{slug}", response_model=ProductDetail)
def get_product(slug: str, db: Session = Depends(get_db)) -> ProductDetail:  # noqa: B008
    product = fetch_product_detail(db, slug, get_storage_adapter())
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    return product
