"""Company, security and financial-period models (referential core)."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Optional
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPk, UTCDateTime

# ---------------------------------------------------------------------------
# Annotated reusable columns
# ---------------------------------------------------------------------------
Name = Annotated[str, mapped_column(String(255), nullable=False)]
SIREN = Annotated[Optional[str], mapped_column(String(14), index=True)]
ISIN = Annotated[Optional[str], mapped_column(String(12), index=True)]
LEI = Annotated[Optional[str], mapped_column(String(20), index=True)]


class Company(Base, TimestampMixin):
    """A listed (or formerly listed) French company."""

    __tablename__ = "companies"
    __table_args__ = (
        UniqueConstraint("siren", name="uq_companies_siren"),
        UniqueConstraint("isin", name="uq_companies_isin"),
        CheckConstraint(
            "char_length(coalesce(siren, '')) <= 14", name="ck_companies_siren_len"
        ),
    )

    id: Mapped[UUIDPk]
    siren: Mapped[SIREN] = mapped_column(nullable=True)
    name: Mapped[Name]
    legal_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    market: Mapped[str] = mapped_column(String(40), nullable=False, index=True)  # euronext_paris | euronext_growth | euronext_access
    sector: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    industry: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    isin: Mapped[ISIN] = mapped_column(nullable=True)
    lei: Mapped[LEI] = mapped_column(nullable=True)
    naf_code: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    website: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    ipo_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    # Delisting tracking (acceptance criterion 1)
    is_delisted: Mapped[bool] = mapped_column(
        Boolean, server_default=text("false"), nullable=False
    )
    delisted_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    # Relationships
    securities: Mapped[list["Security"]] = relationship(
        back_populates="company", cascade="all, delete-orphan", lazy="selectin"
    )
    periods: Mapped[list["FinancialPeriod"]] = relationship(
        back_populates="company", cascade="all, delete-orphan", lazy="selectin"
    )
    documents: Mapped[list["Document"]] = relationship(
        back_populates="company", cascade="all, delete-orphan", lazy="selectin"
    )
    facts: Mapped[list["FinancialFact"]] = relationship(
        back_populates="company", lazy="selectin"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Company id={self.id} name={self.name!r} market={self.market}>"


class Security(Base, TimestampMixin):
    """A financial instrument issued by a company (one company, many securities)."""

    __tablename__ = "securities"
    __table_args__ = (
        UniqueConstraint("isin", name="uq_securities_isin"),
        UniqueConstraint("company_id", "symbol", name="uq_securities_company_symbol"),
    )

    id: Mapped[UUIDPk]
    company_id: Mapped[UUID] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    symbol: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # e.g. MC.PA
    isin: Mapped[Optional[str]] = mapped_column(String(12), index=True, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="EUR", nullable=False)
    market: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    listing_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    company: Mapped["Company"] = relationship(back_populates="securities", lazy="selectin")
    prices: Mapped[list["DailyPrice"]] = relationship(
        back_populates="security", cascade="all, delete-orphan", lazy="selectin"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Security symbol={self.symbol!r} isin={self.isin}>"


class FinancialPeriod(Base, TimestampMixin):
    """A fiscal period for a company (duration or instant)."""

    __tablename__ = "financial_periods"
    __table_args__ = (
        UniqueConstraint(
            "company_id",
            "period_type",
            "period_start",
            "period_end",
            "is_consolidated",
            name="uq_financial_periods_company",
        ),
    )

    id: Mapped[UUIDPk]
    company_id: Mapped[UUID] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    period_type: Mapped[str] = mapped_column(String(20), nullable=False)  # duration | instant
    period_start: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    period_end: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    fiscal_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    is_consolidated: Mapped[bool] = mapped_column(
        Boolean, server_default=text("true"), nullable=False
    )
    currency: Mapped[str] = mapped_column(String(3), default="EUR", nullable=False)
    period_label: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)

    company: Mapped["Company"] = relationship(back_populates="periods", lazy="selectin")
    facts: Mapped[list["FinancialFact"]] = relationship(
        back_populates="period", cascade="all, delete-orphan", lazy="selectin"
    )
    computed_metrics: Mapped[list["ComputedMetric"]] = relationship(
        back_populates="period", cascade="all, delete-orphan", lazy="selectin"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<Period company={self.company_id} "
            f"{self.period_label or self.fiscal_year} type={self.period_type}>"
        )
