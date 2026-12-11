"""Market data models: daily prices and company events."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Optional
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPk, UTCDateTime

NumericValue = Annotated[Optional[float], mapped_column(Numeric(38, 10), nullable=True)]


class DailyPrice(Base, TimestampMixin):
    """One daily price per security. Missing values stay NULL (never 0)."""

    __tablename__ = "daily_prices"
    __table_args__ = (
        UniqueConstraint("security_id", "date", name="uq_daily_prices_security_date"),
    )

    id: Mapped[UUIDPk]
    security_id: Mapped[UUID] = mapped_column(
        ForeignKey("securities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    open: Mapped[NumericValue]
    high: Mapped[NumericValue]
    low: Mapped[NumericValue]
    close: Mapped[NumericValue]
    adjusted_close: Mapped[NumericValue]
    volume: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    security: Mapped["Security"] = relationship(back_populates="prices", lazy="selectin")

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Price {self.security.symbol if self.security else self.security_id} {self.date} close={self.close}>"


class CompanyEvent(Base, TimestampMixin):
    """Corporate events (dividends, splits, market changes, delistings)."""

    __tablename__ = "company_events"

    id: Mapped[UUIDPk]
    company_id: Mapped[UUID] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)  # dividend | split | delisting | market_change
    event_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    meta: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Event {self.event_type} {self.event_date}>"
