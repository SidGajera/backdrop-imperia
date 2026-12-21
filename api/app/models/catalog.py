from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CHAR,
    JSON,
    BigInteger,
    Boolean,
    Date,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import BIGINT as MySQLBigInt
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import MYSQL_TABLE_ARGS, Base
from app.models.base import PKType, PublicIdMixin, SoftDeleteMixin, TimestampMixin

UNSIGNED_BYTES_TYPE = (
    BigInteger().with_variant(MySQLBigInt(unsigned=True), "mysql").with_variant(Integer, "sqlite")
)

PUBLISH_STATUS_ENUM = Enum("draft", "published", "archived", name="publish_status")
VARIANT_STATUS_ENUM = Enum("active", "inactive", name="variant_status")
MEDIA_KIND_ENUM = Enum("image", "video", name="media_kind")
MEDIA_STATUS_ENUM = Enum("pending", "processing", "ready", "failed", name="media_status")
MEDIA_VARIANT_ENUM = Enum(
    "320w",
    "640w",
    "960w",
    "1280w",
    "1920w",
    "main",
    "thumb",
    "og",
    "feed",
    "poster",
    "mp4",
    name="media_variant_name",
)
MEDIA_FORMAT_ENUM = Enum("avif", "webp", "jpg", "mp4", name="media_format")
STORED_FILE_KIND_ENUM = Enum(
    "original",
    "image_variant",
    "blur",
    "video",
    "video_poster",
    "invoice_pdf",
    "og_preview",
    "feed_preview",
    name="stored_file_kind",
)
STORED_FILE_STATUS_ENUM = Enum("pending", "ready", "missing", "failed", name="stored_file_status")


class Occasion(TimestampMixin, Base):
    __tablename__ = "occasions"
    __table_args__ = (
        Index("ix_occasions_slug", "slug", unique=True),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Style(TimestampMixin, Base):
    __tablename__ = "styles"
    __table_args__ = (
        Index("ix_styles_slug", "slug", unique=True),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Collection(PublicIdMixin, SoftDeleteMixin, TimestampMixin, Base):
    __tablename__ = "collections"
    __table_args__ = (
        Index("ix_collections_slug", "slug", unique=True),
        Index("ix_collections_status", "status"),
        Index("ix_collections_primary_media_id", "primary_media_id"),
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
    status: Mapped[str] = mapped_column(PUBLISH_STATUS_ENUM, nullable=False, default="draft")
    primary_media_id: Mapped[int | None] = mapped_column(
        PKType,
        ForeignKey("media_assets.id", ondelete="SET NULL"),
        nullable=True,
    )


class Product(PublicIdMixin, SoftDeleteMixin, TimestampMixin, Base):
    __tablename__ = "products"
    __table_args__ = (
        Index("ix_products_slug", "slug", unique=True),
        Index("ix_products_occasion_style", "occasion", "style"),
        Index("ix_products_status_featured_created", "status", "is_featured", "created_at"),
        Index("ix_products_primary_media_id", "primary_media_id"),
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
    # Denormalized counters updated by background job (avoids COUNT on every request).
    review_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rating_average: Mapped[Decimal] = mapped_column(
        Numeric(3, 2), nullable=False, default=Decimal("0.00")
    )
    order_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Denormalized primary media FK for fast list/card queries without joining product_media.
    primary_media_id: Mapped[int | None] = mapped_column(
        PKType,
        ForeignKey("media_assets.id", ondelete="SET NULL", use_alter=True),
        nullable=True,
    )
    # Fixed when the product's media folder is first created; renames never move folders.
    media_folder_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    media_folder_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    seo_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    seo_description: Mapped[str | None] = mapped_column(String(320), nullable=True)
    status: Mapped[str] = mapped_column(PUBLISH_STATUS_ENUM, nullable=False, default="draft")

    variants: Mapped[list["ProductVariant"]] = relationship(
        back_populates="product",
        cascade="all, delete-orphan",
    )
    media_assets: Mapped[list["MediaAsset"]] = relationship(
        back_populates="product",
        foreign_keys="MediaAsset.product_id",
    )
    product_media_links: Mapped[list["ProductMedia"]] = relationship(
        back_populates="product",
        cascade="all, delete-orphan",
    )


class ProductOccasion(Base):
    __tablename__ = "product_occasions"
    __table_args__ = (
        Index("ix_product_occasions_occasion_id", "occasion_id"),
        MYSQL_TABLE_ARGS,
    )

    product_id: Mapped[int] = mapped_column(
        PKType,
        ForeignKey("products.id", ondelete="CASCADE"),
        primary_key=True,
    )
    occasion_id: Mapped[int] = mapped_column(
        PKType,
        ForeignKey("occasions.id", ondelete="CASCADE"),
        primary_key=True,
    )


class ProductStyle(Base):
    __tablename__ = "product_styles"
    __table_args__ = (
        Index("ix_product_styles_style_id", "style_id"),
        MYSQL_TABLE_ARGS,
    )

    product_id: Mapped[int] = mapped_column(
        PKType,
        ForeignKey("products.id", ondelete="CASCADE"),
        primary_key=True,
    )
    style_id: Mapped[int] = mapped_column(
        PKType,
        ForeignKey("styles.id", ondelete="CASCADE"),
        primary_key=True,
    )


class ProductVariant(TimestampMixin, Base):
    __tablename__ = "product_variants"
    __table_args__ = (
        Index("ix_product_variants_sku", "sku", unique=True),
        Index("ix_product_variants_status", "status"),
        Index("ix_product_variants_product_id", "product_id"),
        Index("ix_product_variants_product_size", "product_id", "size_label"),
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
    stock_qty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(VARIANT_STATUS_ENUM, nullable=False, default="active")

    product: Mapped[Product] = relationship(back_populates="variants")


class ProductCollection(Base):
    __tablename__ = "product_collections"
    __table_args__ = (
        UniqueConstraint("product_id", "collection_id", name="uq_product_collection"),
        Index("ix_product_collections_collection_id", "collection_id"),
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


class MediaAsset(PublicIdMixin, SoftDeleteMixin, TimestampMixin, Base):
    __tablename__ = "media_assets"
    __table_args__ = (
        Index("ix_media_assets_object_key", "object_key", unique=True),
        Index("ix_media_assets_storage_key", "storage_key", unique=True),
        Index("ix_media_assets_checksum_sha256", "checksum_sha256", unique=False),
        Index("ix_media_assets_product_sort", "product_id", "sort_order"),
        Index("ix_media_assets_kind", "kind"),
        Index("ix_media_assets_status", "status"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    # Relative storage paths only (never full URLs).
    object_key: Mapped[str] = mapped_column(String(512), nullable=False)
    storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    main_storage_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    thumb_storage_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    webp_quality: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ssim_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    quality_flagged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    kind: Mapped[str] = mapped_column(MEDIA_KIND_ENUM, nullable=False, default="image")
    asset_type: Mapped[str] = mapped_column(String(16), nullable=False)
    mime: Mapped[str | None] = mapped_column(String(64), nullable=True)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    bytes: Mapped[int | None] = mapped_column(UNSIGNED_BYTES_TYPE, nullable=True)
    checksum_sha256: Mapped[str | None] = mapped_column(CHAR(64), nullable=True)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    alt_text: Mapped[str] = mapped_column(String(300), nullable=False)
    blur_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    blur_data_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    variants_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    product_id: Mapped[int | None] = mapped_column(
        PKType,
        ForeignKey("products.id", ondelete="SET NULL"),
        nullable=True,
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(MEDIA_STATUS_ENUM, nullable=False, default="pending")

    product: Mapped[Product | None] = relationship(
        back_populates="media_assets",
        foreign_keys=[product_id],
    )
    media_variants: Mapped[list["MediaVariant"]] = relationship(
        back_populates="asset",
        cascade="all, delete-orphan",
    )


class MediaVariant(TimestampMixin, Base):
    __tablename__ = "media_variants"
    __table_args__ = (
        UniqueConstraint("asset_id", "variant", "format", name="uq_media_variant_asset_var_fmt"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    asset_id: Mapped[int] = mapped_column(
        PKType,
        ForeignKey("media_assets.id", ondelete="CASCADE"),
        nullable=False,
    )
    variant: Mapped[str] = mapped_column(MEDIA_VARIANT_ENUM, nullable=False)
    format: Mapped[str] = mapped_column(MEDIA_FORMAT_ENUM, nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bytes: Mapped[int | None] = mapped_column(UNSIGNED_BYTES_TYPE, nullable=True)

    asset: Mapped[MediaAsset] = relationship(back_populates="media_variants")


class ProductMedia(Base):
    __tablename__ = "product_media"
    __table_args__ = (
        Index("ix_product_media_product_sort", "product_id", "sort_order"),
        Index("ix_product_media_asset_id", "asset_id"),
        MYSQL_TABLE_ARGS,
    )

    product_id: Mapped[int] = mapped_column(
        PKType,
        ForeignKey("products.id", ondelete="CASCADE"),
        primary_key=True,
    )
    asset_id: Mapped[int] = mapped_column(
        PKType,
        ForeignKey("media_assets.id", ondelete="CASCADE"),
        primary_key=True,
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    product: Mapped[Product] = relationship(back_populates="product_media_links")
    asset: Mapped[MediaAsset] = relationship()


class StoredFile(PublicIdMixin, TimestampMixin, Base):
    """One row per physical file stored on disk or S3 under MEDIA_ROOT.

    Covers originals, every image variant width/format, blur placeholders,
    videos, video posters, and generated invoice PDFs.
    """

    __tablename__ = "stored_files"
    __table_args__ = (
        Index("ix_stored_files_storage_key", "storage_key", unique=True),
        Index("ix_stored_files_checksum_sha256", "checksum_sha256"),
        Index("ix_stored_files_kind_status", "kind", "status"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    storage_key: Mapped[str] = mapped_column(String(255), nullable=False)
    kind: Mapped[str] = mapped_column(STORED_FILE_KIND_ENUM, nullable=False)
    mime: Mapped[str] = mapped_column(String(64), nullable=False)
    bytes: Mapped[int] = mapped_column(UNSIGNED_BYTES_TYPE, nullable=False, default=0)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    quality: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ssim_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    checksum_sha256: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    status: Mapped[str] = mapped_column(STORED_FILE_STATUS_ENUM, nullable=False, default="ready")


class MediaKeyAlias(TimestampMixin, Base):
    """Maps old storage_keys (e.g. hash-sharded paths) to new readable keys for 301 redirects."""

    __tablename__ = "media_key_aliases"
    __table_args__ = (
        Index("uq_media_key_aliases_old_key", "old_key", unique=True),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    old_key: Mapped[str] = mapped_column(String(255), nullable=False)
    new_key: Mapped[str] = mapped_column(String(255), nullable=False)
