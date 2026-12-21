from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ProductSort = Literal["featured", "newest", "price_asc", "price_desc", "name_asc"]


class FacetOption(BaseModel):
    value: str
    label: str
    count: int


class CatalogFacets(BaseModel):
    occasions: list[FacetOption]
    styles: list[FacetOption]
    sizes: list[FacetOption]


class CollectionSummary(BaseModel):
    id: int
    slug: str
    name: str
    collection_type: str
    intro_copy: str | None
    sort_order: int
    product_count: int = 0


class CollectionDetail(CollectionSummary):
    seo_title: str | None
    seo_description: str | None


class ProductVariantOut(BaseModel):
    id: int
    sku: str
    size_label: str
    width_ft: int | None
    height_ft: int | None
    price_paise: int
    compare_at_paise: int | None
    sort_order: int
    status: str
    stock_qty: int | None = None


class ProductMediaOut(BaseModel):
    id: int
    object_key: str
    main_storage_key: str | None = None
    thumb_storage_key: str | None = None
    public_url: str
    thumb_url: str | None = None
    asset_type: str
    mime_type: str
    width: int | None
    height: int | None
    alt_text: str
    blur_data_url: str | None
    sort_order: int


class ReviewSummary(BaseModel):
    review_count: int = 0
    average_rating: float | None = None


class ProductListItem(BaseModel):
    id: int
    slug: str
    name: str
    occasion: str
    style: str | None
    badge: str | None
    short_description: str
    starting_price_paise: int
    is_featured: bool
    primary_media: ProductMediaOut | None = None
    available_sizes: list[str] = Field(default_factory=list)
    created_at: datetime


class ProductListResponse(BaseModel):
    items: list[ProductListItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    facets: CatalogFacets


class ProductDetail(BaseModel):
    id: int
    slug: str
    name: str
    occasion: str
    style: str | None
    badge: str | None
    short_description: str
    description: str | None
    fabric_details: str | None
    care_instructions: str | None
    hsn_code: str
    starting_price_paise: int
    is_featured: bool
    seo_title: str | None
    seo_description: str | None
    variants: list[ProductVariantOut]
    collections: list[CollectionSummary]
    media: list[ProductMediaOut]
    review_summary: ReviewSummary
    related: list[ProductListItem]
    created_at: datetime
