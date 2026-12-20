from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.integrations.storage import get_storage_adapter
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
    page: int = Query(default=1, ge=1, le=100),
    page_size: int = Query(default=12, ge=1, le=48),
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
