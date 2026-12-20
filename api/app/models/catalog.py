from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import MYSQL_TABLE_ARGS, Base
from app.models.base import PKType, TimestampMixin


class Collection(TimestampMixin, Base):
    __tablename__ = "collections"
    __table_args__ = (
        Index("ix_collections_slug", "slug", unique=True),
        Index("ix_collections_status", "status"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(180), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    collection_type: Mapped[str] = mapped_column(String(32), nullable=False, default="occasion")
    intro_copy: Mapped[str | None] = mapped_column(Text, nullable=True)
    seo_title: Mapped[str | None] = mapped_column(String(180), nullable=True)
    seo_description: Mapped[str | None] = mapped_column(String(320), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")


class Product(TimestampMixin, Base):
    __tablename__ = "products"
    __table_args__ = (
        Index("ix_products_slug", "slug", unique=True),
        Index("ix_products_status", "status"),
        Index("ix_products_occasion_style", "occasion", "style"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(180), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    occasion: Mapped[str] = mapped_column(String(64), nullable=False)
    style: Mapped[str | None] = mapped_column(String(64), nullable=True)
    badge: Mapped[str | None] = mapped_column(String(32), nullable=True)
    short_description: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    fabric_details: Mapped[str | None] = mapped_column(String(300), nullable=True)
    care_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    hsn_code: Mapped[str] = mapped_column(String(16), nullable=False, default="6307")
    starting_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    is_featured: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    seo_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    seo_description: Mapped[str | None] = mapped_column(String(320), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")

    variants: Mapped[list["ProductVariant"]] = relationship(
        back_populates="product",
        cascade="all, delete-orphan",
    )
    media_assets: Mapped[list["MediaAsset"]] = relationship(
        back_populates="product",
    )


class ProductVariant(TimestampMixin, Base):
    __tablename__ = "product_variants"
    __table_args__ = (
        Index("ix_product_variants_sku", "sku", unique=True),
        Index("ix_product_variants_status", "status"),
        Index("ix_product_variants_product_id", "product_id"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(
        PKType,
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
    )
    sku: Mapped[str] = mapped_column(String(64), nullable=False)
    size_label: Mapped[str] = mapped_column(String(40), nullable=False)
    width_ft: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height_ft: Mapped[int | None] = mapped_column(Integer, nullable=True)
    price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    compare_at_paise: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")

    product: Mapped[Product] = relationship(back_populates="variants")


class ProductCollection(Base):
    __tablename__ = "product_collections"
    __table_args__ = (
        UniqueConstraint("product_id", "collection_id", name="uq_product_collection"),
        MYSQL_TABLE_ARGS,
    )

    product_id: Mapped[int] = mapped_column(
        PKType,
        ForeignKey("products.id", ondelete="CASCADE"),
        primary_key=True,
    )
    collection_id: Mapped[int] = mapped_column(
        PKType,
        ForeignKey("collections.id", ondelete="CASCADE"),
        primary_key=True,
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class MediaAsset(TimestampMixin, Base):
    __tablename__ = "media_assets"
    __table_args__ = (
        Index("ix_media_assets_object_key", "object_key", unique=True),
        Index("ix_media_assets_product_sort", "product_id", "sort_order"),
        Index("ix_media_assets_status", "status"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    object_key: Mapped[str] = mapped_column(String(512), nullable=False)
    asset_type: Mapped[str] = mapped_column(String(16), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    alt_text: Mapped[str] = mapped_column(String(300), nullable=False)
    blur_data_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    variants_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    product_id: Mapped[int | None] = mapped_column(
        PKType,
        ForeignKey("products.id", ondelete="SET NULL"),
        nullable=True,
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")

    product: Mapped[Product | None] = relationship(back_populates="media_assets")
