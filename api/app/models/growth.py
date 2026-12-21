"""Growth & consent ORM models (Step 28 + DB standards audit 0010)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Index, Integer, String, Text, func
from sqlalchemy.dialects.mysql import BIGINT as MYSQL_BIGINT
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import MYSQL_TABLE_ARGS, Base

PKType = BigInteger().with_variant(MYSQL_BIGINT(unsigned=True), "mysql").with_variant(
    Integer(), "sqlite"
)


class NewsletterSubscriber(Base):
    __tablename__ = "newsletter_subscribers"
    __table_args__ = (
        Index("uq_newsletter_email", "email", unique=True),
        Index("uq_newsletter_token_hash", "confirm_token_hash", unique=True),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    confirm_token_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    unsubscribe_token_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    consent_version: Mapped[str] = mapped_column(String(32), nullable=False, default="2026-12-v1")
    source: Mapped[str | None] = mapped_column(String(64), nullable=True, default="footer")
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    unsubscribed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class NewsletterConsentLog(Base):
    """Append-only proof of consent / confirmation / unsubscribe events (DPDP Act)."""

    __tablename__ = "newsletter_consent_log"
    __table_args__ = (
        Index("ix_newsletter_consent_email", "email"),
        Index("ix_newsletter_consent_created_at", "created_at"),
        MYSQL_TABLE_ARGS,
    )

    id: Mapped[int] = mapped_column(PKType, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    consent_version: Mapped[str] = mapped_column(String(32), nullable=False, default="2026-12-v1")
    consent_text_snapshot: Mapped[str] = mapped_column(Text, nullable=False, default="")
    source: Mapped[str] = mapped_column(String(64), nullable=False, default="footer")
    ip_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
