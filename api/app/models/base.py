from datetime import datetime

from sqlalchemy import CHAR, BigInteger, DateTime, Integer, func
from sqlalchemy.dialects.mysql import BIGINT as MySQLBigInt
from sqlalchemy.orm import Mapped, mapped_column

from app.core.ulid import generate_ulid

# Use BIGINT UNSIGNED on MySQL 8.4+ and INTEGER on SQLite so autoincrement works in both.
PKType = BigInteger().with_variant(MySQLBigInt(unsigned=True), "mysql").with_variant(
    Integer, "sqlite"
)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class SoftDeleteMixin:
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class PublicIdMixin:
    public_id: Mapped[str] = mapped_column(
        CHAR(26),
        nullable=False,
        unique=True,
        default=generate_ulid,
    )
