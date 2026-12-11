"""Screener endpoint: combined filters over companies + computed metrics."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Body, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import SessionDep
from app.models import Company, ComputedMetric, FinancialPeriod
from app.schemas import ScreenerOut, ScreenerRequest, ScreenerRow

router = APIRouter()

SCREENER_METRICS = ("quality_score", "roic", "fcf_yield", "pe", "ev_ebitda")


def _metric_subquery(metric_name: str):
    """Latest value of a computed metric for the outer company (by fiscal_year)."""
    return (
        select(ComputedMetric.value)
        .join(
            FinancialPeriod,
            FinancialPeriod.id == ComputedMetric.period_id,
        )
        .where(ComputedMetric.company_id == Company.id)
        .where(ComputedMetric.metric_name == metric_name)
        .order_by(FinancialPeriod.fiscal_year.desc().nullslast())
        .limit(1)
        .scalar_subquery()
    )


async def _screener_impl(
    session: AsyncSession,
    market: Optional[str],
    sector: Optional[str],
    min_quality_score: Optional[float],
    min_roic: Optional[float],
    min_fcf_yield: Optional[float],
    max_pe: Optional[float],
    max_ev_ebitda: Optional[float],
    page: int,
    page_size: int,
    sort_by: Optional[str],
    sort_order: str,
) -> ScreenerOut:
    value_cols = {name: _metric_subquery(name) for name in SCREENER_METRICS}

    stmt = select(Company)
    for name in SCREENER_METRICS:
        stmt = stmt.add_columns(value_cols[name].label(name))

    stmt = stmt.where(Company.is_delisted.is_(False))
    if market:
        stmt = stmt.where(Company.market == market)
    if sector:
        stmt = stmt.where(Company.sector == sector)
    if min_quality_score is not None:
        stmt = stmt.where(value_cols["quality_score"] >= min_quality_score)
    if min_roic is not None:
        stmt = stmt.where(value_cols["roic"] >= min_roic)
    if min_fcf_yield is not None:
        stmt = stmt.where(value_cols["fcf_yield"] >= min_fcf_yield)
    if max_pe is not None:
        stmt = stmt.where(value_cols["pe"] <= max_pe)
    if max_ev_ebitda is not None:
        stmt = stmt.where(value_cols["ev_ebitda"] <= max_ev_ebitda)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await session.execute(count_stmt)).scalar_one()

    sort_col = None
    if sort_by in SCREENER_METRICS:
        sort_col = value_cols[sort_by]
    elif sort_by == "name":
        sort_col = Company.name
    elif sort_by == "market":
        sort_col = Company.market
    if sort_col is not None:
        stmt = stmt.order_by(sort_col.asc() if sort_order == "asc" else sort_col.desc())
    else:
        stmt = stmt.order_by(Company.name.asc())

    stmt = stmt.offset((page - 1) * page_size).limit(page_size)

    rows = (await session.execute(stmt)).all()
    items = []
    for company, *metric_values in rows:
        metrics = dict(zip(SCREENER_METRICS, metric_values))
        items.append(
            ScreenerRow(
                id=company.id,
                name=company.name,
                symbol=None,
                market=company.market,
                sector=company.sector,
                quality_score=metrics.get("quality_score"),
                roic=metrics.get("roic"),
                fcf_yield=metrics.get("fcf_yield"),
                pe=metrics.get("pe"),
                ev_ebitda=metrics.get("ev_ebitda"),
                data_completeness=None,
            )
        )
    return ScreenerOut(items=items, total=total)


@router.post("/screener", response_model=ScreenerOut)
async def screener_post(
    session: SessionDep,
    body: ScreenerRequest = Body(...),
):
    return await _screener_impl(
        session=session,
        market=body.market,
        sector=body.sector,
        min_quality_score=body.min_quality_score,
        min_roic=body.min_roic,
        min_fcf_yield=body.min_fcf_yield,
        max_pe=body.max_pe,
        max_ev_ebitda=body.max_ev_ebitda,
        page=body.page,
        page_size=body.page_size,
        sort_by=body.sort_by,
        sort_order=body.sort_order,
    )


@router.get("/screener", response_model=ScreenerOut)
async def screener_get(
    session: SessionDep,
    market: Optional[str] = Query(None),
    sector: Optional[str] = Query(None),
    min_quality_score: Optional[float] = Query(None),
    min_roic: Optional[float] = Query(None),
    min_fcf_yield: Optional[float] = Query(None),
    max_pe: Optional[float] = Query(None),
    max_ev_ebitda: Optional[float] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    sort_by: Optional[str] = Query(None),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
):
    return await _screener_impl(
        session=session,
        market=market,
        sector=sector,
        min_quality_score=min_quality_score,
        min_roic=min_roic,
        min_fcf_yield=min_fcf_yield,
        max_pe=max_pe,
        max_ev_ebitda=max_ev_ebitda,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_order=sort_order,
    )


__all__ = ["router"]
