"""Watchlist and portfolio models (personal, secondary after MVP)."""

from __future__ import annotations

from typing import Annotated, Optional
from uuid import UUID

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPk, UTCDateTime

NumericValue = Annotated[Optional[float], mapped_column(Numeric(38, 10), nullable=True)]


class Watchlist(Base, TimestampMixin):
    """A named watchlist of companies."""

    __tablename__ = "watchlists"

    id: Mapped[UUIDPk]
    name: Mapped[str] = mapped_column(String(100), nullable=False)

    items: Mapped[list["WatchlistItem"]] = relationship(
        back_populates="watchlist", cascade="all, delete-orphan", lazy="selectin"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Watchlist name={self.name!r}>"


class WatchlistItem(Base, TimestampMixin):
    """A company inside a watchlist."""

    __tablename__ = "watchlist_items"
    __table_args__ = (
        UniqueConstraint("watchlist_id", "company_id", name="uq_watchlist_items_unique"),
    )

    id: Mapped[UUIDPk]
    watchlist_id: Mapped[UUID] = mapped_column(
        ForeignKey("watchlists.id", ondelete="CASCADE"), nullable=False, index=True
    )
    company_id: Mapped[UUID] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )

    watchlist: Mapped["Watchlist"] = relationship(back_populates="items", lazy="selectin")

    def __repr__(self) -> str:  # pragma: no cover
        return f"<WatchlistItem watchlist={self.watchlist_id} company={self.company_id}>"


class Portfolio(Base, TimestampMixin):
    """A personal portfolio (secondary after MVP)."""

    __tablename__ = "portfolios"

    id: Mapped[UUIDPk]
    name: Mapped[str] = mapped_column(String(100), nullable=False)

    positions: Mapped[list["PortfolioPosition"]] = relationship(
        back_populates="portfolio", cascade="all, delete-orphan", lazy="selectin"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Portfolio name={self.name!r}>"


class PortfolioPosition(Base, TimestampMixin):
    """A position in a security inside a portfolio."""

    __tablename__ = "portfolio_positions"
    __table_args__ = (
        UniqueConstraint("portfolio_id", "security_id", name="uq_portfolio_positions_unique"),
    )

    id: Mapped[UUIDPk]
    portfolio_id: Mapped[UUID] = mapped_column(
        ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    security_id: Mapped[UUID] = mapped_column(
        ForeignKey("securities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantity: Mapped[NumericValue]
    cost_basis: Mapped[NumericValue]

    portfolio: Mapped["Portfolio"] = relationship(back_populates="positions", lazy="selectin")

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Position security={self.security_id} qty={self.quantity}>"
