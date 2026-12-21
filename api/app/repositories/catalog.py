from dataclasses import dataclass
from math import ceil

from sqlalchemy import and_, case, exists, func, or_, select, text
from sqlalchemy.orm import Session, selectinload

from app.models.catalog import (
    Collection,
    MediaAsset,
    Product,
    ProductCollection,
    ProductVariant,
)
from app.models.order import Review
from app.schemas.catalog import ProductSort


@dataclass(frozen=True)
class ProductFilterParams:
    q: str | None = None
    occasions: tuple[str, ...] = ()
    styles: tuple[str, ...] = ()
    collection_slug: str | None = None
    sizes: tuple[str, ...] = ()
    min_price_paise: int | None = None
    max_price_paise: int | None = None
    sort: ProductSort = "featured"
    page: int = 1
    page_size: int = 12


def _normalize_size_token(raw: str) -> str:
    return raw.lower().replace("ft", "").replace(" ", "").strip()


def _apply_filters(stmt, session: Session, params: ProductFilterParams):  # type: ignore[no-untyped-def]
    stmt = stmt.where(
        Product.status == "published",
        Product.deleted_at.is_(None),
        Product.primary_media_id.is_not(None),
    )

    if params.occasions:
        lowered = [occ.lower() for occ in params.occasions]
        stmt = stmt.where(func.lower(Product.occasion).in_(lowered))

    if params.styles:
        lowered_styles = [st.lower() for st in params.styles]
        stmt = stmt.where(func.lower(Product.style).in_(lowered_styles))

    if params.collection_slug:
        col_subq = (
            select(ProductCollection.product_id)
            .join(Collection, Collection.id == ProductCollection.collection_id)
            .where(
                Collection.slug == params.collection_slug.lower(),
                Collection.status == "published",
            )
        )
        stmt = stmt.where(Product.id.in_(col_subq))

    if params.min_price_paise is not None:
        stmt = stmt.where(Product.starting_price_paise >= params.min_price_paise)

    if params.max_price_paise is not None:
        stmt = stmt.where(Product.starting_price_paise <= params.max_price_paise)

    if params.sizes:
        normalized = {_normalize_size_token(s) for s in params.sizes if s.strip()}
        if normalized:
            size_expr = func.replace(
                func.replace(func.lower(ProductVariant.size_label), "ft", ""),
                " ",
                "",
            )
            variant_subq = select(ProductVariant.product_id).where(
                ProductVariant.status == "active",
                size_expr.in_(normalized),
            )
            stmt = stmt.where(Product.id.in_(variant_subq))

    if params.q and params.q.strip():
        query_text = params.q.strip()
        dialect_name = session.get_bind().dialect.name
        if dialect_name == "mysql":
            ft_clause = text(
                "MATCH(products.name, products.short_description, products.description) "
                "AGAINST(:search_q IN NATURAL LANGUAGE MODE)"
            ).bindparams(search_q=query_text)
            stmt = stmt.where(ft_clause)
        else:
            pattern = f"%{query_text}%"
            stmt = stmt.where(
                or_(
                    Product.name.ilike(pattern),
                    Product.short_description.ilike(pattern),
                    Product.description.ilike(pattern),
                    Product.occasion.ilike(pattern),
                    Product.style.ilike(pattern),
                )
            )

    return stmt


def list_collections_with_counts(session: Session) -> list[tuple[Collection, int]]:
    count_subq = (
        select(
            ProductCollection.collection_id,
            func.count(Product.id).label("cnt"),
        )
        .join(Product, Product.id == ProductCollection.product_id)
        .where(Product.status == "published")
        .group_by(ProductCollection.collection_id)
        .subquery()
    )
    stmt = (
        select(Collection, func.coalesce(count_subq.c.cnt, 0))
        .outerjoin(count_subq, Collection.id == count_subq.c.collection_id)
        .where(Collection.status == "published")
        .order_by(Collection.sort_order.asc(), Collection.name.asc())
    )
    return [(row[0], int(row[1])) for row in session.execute(stmt).all()]


def get_collection_by_slug(session: Session, slug: str) -> tuple[Collection, int] | None:
    col = session.scalar(
        select(Collection).where(Collection.slug == slug, Collection.status == "published")
    )
    if col is None:
        return None
    count = session.scalar(
        select(func.count(Product.id))
        .join(ProductCollection, Product.id == ProductCollection.product_id)
        .where(ProductCollection.collection_id == col.id, Product.status == "published")
    )
    return (col, int(count or 0))


def list_products_paginated(
    session: Session,
    params: ProductFilterParams,
) -> tuple[list[Product], int, int]:
    count_stmt = _apply_filters(select(func.count(Product.id)), session, params)
    total = int(session.scalar(count_stmt) or 0)
    total_pages = max(1, ceil(total / params.page_size)) if total > 0 else 1

    stmt = _apply_filters(
        select(Product).options(
            selectinload(Product.variants),
            selectinload(Product.media_assets),
        ),
        session,
        params,
    )

    has_any_active = exists(
        select(1).where(
            ProductVariant.product_id == Product.id,
            ProductVariant.status == "active",
        )
    )
    has_in_stock = exists(
        select(1).where(
            ProductVariant.product_id == Product.id,
            ProductVariant.status == "active",
            or_(ProductVariant.stock_qty.is_(None), ProductVariant.stock_qty > 0),
        )
    )
    sold_out_rank = case((and_(has_any_active, ~has_in_stock), 1), else_=0).asc()

    if params.sort == "price_asc":
        stmt = stmt.order_by(sold_out_rank, Product.starting_price_paise.asc(), Product.id.asc())
    elif params.sort == "price_desc":
        stmt = stmt.order_by(sold_out_rank, Product.starting_price_paise.desc(), Product.id.asc())
    elif params.sort == "newest":
        stmt = stmt.order_by(sold_out_rank, Product.created_at.desc(), Product.id.desc())
    elif params.sort == "name_asc":
        stmt = stmt.order_by(sold_out_rank, Product.name.asc(), Product.id.asc())
    else:
        stmt = stmt.order_by(sold_out_rank, Product.is_featured.desc(), Product.id.asc())

    offset = (params.page - 1) * params.page_size
    stmt = stmt.offset(offset).limit(params.page_size)
    items = list(session.scalars(stmt).unique().all())
    return items, total, total_pages


def get_catalog_facets(
    session: Session,
) -> tuple[list[tuple[str, int]], list[tuple[str, int]], list[tuple[str, int]]]:
    occasion_rows = session.execute(
        select(Product.occasion, func.count(Product.id))
        .where(Product.status == "published")
        .group_by(Product.occasion)
        .order_by(Product.occasion.asc())
    ).all()

    style_rows = session.execute(
        select(Product.style, func.count(Product.id))
        .where(Product.status == "published", Product.style.is_not(None))
        .group_by(Product.style)
        .order_by(Product.style.asc())
    ).all()

    size_rows = session.execute(
        select(ProductVariant.size_label, func.count(func.distinct(ProductVariant.product_id)))
        .join(Product, Product.id == ProductVariant.product_id)
        .where(Product.status == "published", ProductVariant.status == "active")
        .group_by(ProductVariant.size_label)
        .order_by(func.min(ProductVariant.sort_order).asc(), ProductVariant.size_label.asc())
    ).all()

    return (
        [(str(r[0]), int(r[1])) for r in occasion_rows],
        [(str(r[0]), int(r[1])) for r in style_rows],
        [(str(r[0]), int(r[1])) for r in size_rows],
    )


def get_product_by_slug(session: Session, slug: str) -> Product | None:
    stmt = (
        select(Product)
        .options(
            selectinload(Product.variants),
            selectinload(Product.media_assets),
        )
        .where(Product.slug == slug, Product.status == "published")
    )
    return session.scalar(stmt)


def get_product_collections(session: Session, product_id: int) -> list[Collection]:
    stmt = (
        select(Collection)
        .join(ProductCollection, Collection.id == ProductCollection.collection_id)
        .where(ProductCollection.product_id == product_id, Collection.status == "published")
        .order_by(Collection.sort_order.asc(), Collection.name.asc())
    )
    return list(session.scalars(stmt).all())


def get_verified_review_summary(session: Session, product_id: int) -> tuple[int, float | None]:
    row = session.execute(
        select(func.count(Review.id), func.avg(Review.rating)).where(
            Review.product_id == product_id,
            Review.status == "approved",
            Review.is_verified_purchase.is_(True),
        )
    ).one()
    count = int(row[0] or 0)
    avg = round(float(row[1]), 2) if row[1] is not None and count > 0 else None
    return count, avg


def get_related_products(session: Session, product: Product, limit: int = 3) -> list[Product]:
    stmt = (
        select(Product)
        .options(
            selectinload(Product.variants),
            selectinload(Product.media_assets),
        )
        .where(
            Product.status == "published",
            Product.deleted_at.is_(None),
            Product.primary_media_id.is_not(None),
            Product.id != product.id,
        )
        .order_by(
            (Product.occasion == product.occasion).desc(),
            Product.is_featured.desc(),
            Product.id.asc(),
        )
        .limit(limit)
    )
    return list(session.scalars(stmt).unique().all())


def get_sorted_media(product: Product) -> list[MediaAsset]:
    return sorted(
        (m for m in product.media_assets if m.status == "ready"),
        key=lambda m: (0 if m.id == product.primary_media_id else 1, m.sort_order, m.id),
    )
