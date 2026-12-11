"""Computed metrics model — cached results of the financial engine."""

from __future__ import annotations

from typing import Annotated, Optional
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPk, UTCDateTime

NumericValue = Annotated[Optional[float], mapped_column(Numeric(38, 10), nullable=True)]


class ComputedMetric(Base, TimestampMixin):
    """A computed ratio/metric for a company/period, cached to avoid recomputation.

    Missing inputs produce NULL, never 0. Each row records how it was derived.
    """

    __tablename__ = "computed_metrics"
    __table_args__ = (
        UniqueConstraint(
            "company_id",
            "period_id",
            "metric_name",
            name="uq_computed_metrics_unique",
        ),
        CheckConstraint(
            "metric_name IS NOT NULL AND metric_name <> ''",
            name="ck_computed_metrics_name_nonempty",
        ),
    )

    id: Mapped[UUIDPk]
    company_id: Mapped[UUID] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    period_id: Mapped[UUID] = mapped_column(
        ForeignKey("financial_periods.id", ondelete="CASCADE"), nullable=False, index=True
    )
    metric_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)  # roe | roic | pe | ...
    value: Mapped[NumericValue]
    unit: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # ratio | percent | eur | ...
    formula: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)  # human-readable formula
    inputs: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)  # input facts used
    computed_at: Mapped[Optional[DateTime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    company: Mapped["Company"] = relationship(lazy="selectin")
    period: Mapped["FinancialPeriod"] = relationship(
        back_populates="computed_metrics", lazy="selectin"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Metric {self.metric_name}={self.value} company={self.company_id}>"
