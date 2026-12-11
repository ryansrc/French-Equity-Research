"""Financial fact retrieval for the engine.

Facts live in the long (EAV) financial_facts table: one row per
(company, period, document, concept). Missing values are NULL in the source,
and the engine propagates them as NULL — never inventing 0.

Fiscal years are matched by FinancialPeriod.fiscal_year, so companies with
staggered fiscal calendars line up by year rather than by calendar date.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import FinancialFact, FinancialPeriod


@dataclass(frozen=True)
class MetricResult:
    """Outcome of one formula.

    value is None whenever inputs are missing or the formula is not defined
    (division by zero, negative base for CAGR, sector-excluded metric, ...).
    """

    value: Optional[float]
    unit: Optional[str] = None
    formula: Optional[str] = None
    inputs: Optional[dict] = None


def num(value: Optional[Decimal | float | int]) -> Optional[float]:
    """Coerce a stored value to float; None stays None."""
    if value is None:
        return None
    return float(value)


@dataclass
class FactStore:
    """Session-bound fact accessor for one company.

    Periods are loaded once and indexed by fiscal_year for series lookups.
    """

    session: AsyncSession
    company_id: object  # uuid.UUID

    def __post_init__(self) -> None:
        self._periods: Optional[list[FinancialPeriod]] = None
        self._period_by_fy: Optional[dict[Optional[int], FinancialPeriod]] = None

    async def periods(self, consolidated_only: bool = True) -> list[FinancialPeriod]:
        if self._periods is None:
            stmt = (
                select(FinancialPeriod)
                .where(FinancialPeriod.company_id == self.company_id)
                .order_by(
                    FinancialPeriod.fiscal_year.asc().nullslast(),
                    FinancialPeriod.period_end.asc().nullslast(),
                )
            )
            if consolidated_only:
                stmt = stmt.where(FinancialPeriod.is_consolidated.is_(True))
            self._periods = list((await self.session.execute(stmt)).scalars())
        return self._periods

    async def period_by_fy(self, fiscal_year: Optional[int]) -> Optional[FinancialPeriod]:
        if fiscal_year is None:
            return None
        if self._period_by_fy is None:
            self._period_by_fy = {
                p.fiscal_year: p for p in await self.periods() if p.fiscal_year is not None
            }
        return self._period_by_fy.get(fiscal_year)

    async def fact(self, period_id: object, concepts: list[str]) -> Optional[Decimal]:
        """First non-null fact among `concepts` on a given period."""
        for concept in concepts:
            stmt = select(FinancialFact.value).where(
                FinancialFact.period_id == period_id,
                FinancialFact.concept == concept,
                FinancialFact.value.is_not(None),
            )
            row = (await self.session.execute(stmt)).scalar_one_or_none()
            if row is not None:
                return row
        return None

    async def value(self, period: FinancialPeriod, concepts: list[str]) -> Optional[float]:
        v = await self.fact(period.id, concepts)
        return num(v)

    async def fy_series(self, concepts: list[str]) -> dict[int, float]:
        """One value per fiscal_year for a concept group.

        Picks the latest consolidated period per fiscal_year, then the first
        non-null concept fact on it. Missing years are simply absent.
        """
        stmt = (
            select(FinancialFact.value, FinancialPeriod.fiscal_year)
            .join(FinancialPeriod, FinancialPeriod.id == FinancialFact.period_id)
            .where(
                FinancialFact.company_id == self.company_id,
                FinancialFact.concept.in_(concepts),
                FinancialFact.value.is_not(None),
                FinancialPeriod.is_consolidated.is_(True),
                FinancialPeriod.fiscal_year.is_not(None),
            )
        )
        rows = (await self.session.execute(stmt)).all()
        best: dict[int, tuple[date, float]] = {}
        for value, fiscal_year in rows:
            period = None  # we need period_end for recency; re-join below is easier
            # period_end is not selected; re-query keeping period_end
            best.setdefault(fiscal_year, None)
        # Simpler correct approach: select period_end too and keep max.
        stmt = (
            select(FinancialFact.value, FinancialPeriod.fiscal_year, FinancialPeriod.period_end)
            .join(FinancialPeriod, FinancialPeriod.id == FinancialFact.period_id)
            .where(
                FinancialFact.company_id == self.company_id,
                FinancialFact.concept.in_(concepts),
                FinancialFact.value.is_not(None),
                FinancialPeriod.is_consolidated.is_(True),
                FinancialPeriod.fiscal_year.is_not(None),
            )
        )
        rows = (await self.session.execute(stmt)).all()
        latest: dict[int, tuple[Optional[date], float]] = {}
        for value, fiscal_year, period_end in rows:
            cur = latest.get(fiscal_year)
            if cur is None or (period_end is not None and (cur[0] is None or period_end > cur[0])):
                latest[fiscal_year] = (period_end, num(value))
        return {fy: v for fy, (_, v) in latest.items()}

    async def latest_period(self) -> Optional[FinancialPeriod]:
        ps = await self.periods()
        return ps[-1] if ps else None
