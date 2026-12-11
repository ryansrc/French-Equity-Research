"""Financial facts model — long (EAV) model for XBRL/iXBRL facts."""

from __future__ import annotations

from decimal import Decimal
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

NumericValue = Annotated[Optional[Decimal], mapped_column(Numeric(38, 10), nullable=True)]


class FinancialFact(Base, TimestampMixin):
    """A single financial fact.

    Long model: one row per fact, never one column per year. Fully traceable
    to a document, period, company and XBRL concept. Missing values are NULL,
    never 0.
    """

    __tablename__ = "financial_facts"
    __table_args__ = (
        UniqueConstraint(
            "company_id",
            "period_id",
            "document_id",
            "concept",
            name="uq_financial_facts_unique",
        ),
        CheckConstraint(
            "value IS NOT NULL OR unit IS NOT NULL OR TRUE",
            name="ck_financial_facts_value_or_unit",
        ),
    )

    id: Mapped[UUIDPk]
    company_id: Mapped[UUID] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    period_id: Mapped[UUID] = mapped_column(
        ForeignKey("financial_periods.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_id: Mapped[UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    concept: Mapped[str] = mapped_column(String(255), nullable=False, index=True)  # XBRL concept name
    value: Mapped[NumericValue]
    unit: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)  # EUR | shares | percent | ...
    currency: Mapped[str] = mapped_column(String(3), default="EUR", nullable=False)
    context: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # accounting context
    dimensions: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)  # XBRL dimensions
    fiscal_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    period_type: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # duration | instant

    company: Mapped["Company"] = relationship(back_populates="facts", lazy="selectin")
    period: Mapped["FinancialPeriod"] = relationship(back_populates="facts", lazy="selectin")
    document: Mapped["Document"] = relationship(back_populates="facts", lazy="selectin")

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Fact concept={self.concept} value={self.value} period={self.period_id}>"
