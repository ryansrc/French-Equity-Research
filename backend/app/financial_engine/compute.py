"""Orchestration: compute every documented metric for a company/period and
persist the results to computed_metrics.

Entry points:
    compute_period(session, company, period)  -> list[dict]
    compute_company(session, company)         -> list[dict]  (all periods)
    compute_all(session)                      -> dict[company_id, list[dict]]

Every row is upserted on the (company_id, period_id, metric_name) unique
constraint. Missing inputs produce NULL rows — the engine never invents data.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Company, ComputedMetric, FinancialPeriod, DailyPrice, Security
from app.financial_engine.facts import FactStore, MetricResult
from app.financial_engine.config import EngineConfig, sector_group
from app.financial_engine.growth import (
    revenue_cagr_3y,
    revenue_cagr_5y,
    revenue_cagr_10y,
    ebit_cagr_3y,
    eps_cagr_3y,
)
from app.financial_engine.profitability import (
    gross_margin,
    ebitda_margin,
    ebit_margin,
    net_margin,
    roe,
    roa,
    roic,
)
from app.financial_engine.cashflow import (
    ocf,
    capex,
    fcf,
    fcf_margin,
    fcf_conversion,
    fcf_series,
    fcf_cagr_3y,
)
from app.financial_engine.health import (
    net_debt,
    net_debt_ebitda,
    interest_coverage,
    current_ratio,
    quick_ratio,
    altman_z,
    piotroski_f,
)
from app.financial_engine.valuation import (
    market_context,
    pe,
    pb,
    ev_ebitda,
    ev_ebit,
    ev_sales,
    fcf_yield,
    dividend_yield,
)
from app.financial_engine.dividends import dividend_payout
from app.financial_engine.dilution import dilution_1y, dilution_3y
from app.financial_engine.market import volatility as market_volatility, max_drawdown
from app.financial_engine.scores import (
    quality_score,
    financial_health_score,
    valuation_score,
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def _upsert(
    session: AsyncSession,
    company_id: object,
    period_id: object,
    fiscal_year: Optional[int],
    name: str,
    result: MetricResult,
) -> None:
    stmt = insert(ComputedMetric).values(
        company_id=company_id,
        period_id=period_id,
        metric_name=name,
        value=result.value,
        unit=result.unit,
        formula=result.formula,
        inputs=result.inputs,
        computed_at=_now(),
    )
    stmt = stmt.on_conflict_do_update(
        constraint="uq_computed_metrics_unique",
        set_=dict(
            value=stmt.excluded.value,
            unit=stmt.excluded.unit,
            formula=stmt.excluded.formula,
            inputs=stmt.excluded.inputs,
            computed_at=stmt.excluded.computed_at,
        ),
    )
    await session.execute(stmt)


async def compute_period(
    session: AsyncSession,
    company: Company,
    period: FinancialPeriod,
    config: Optional[EngineConfig] = None,
    closes: Optional[list[Optional[float]]] = None,
) -> list[dict]:
    """Compute and persist every metric for one (company, period)."""
    config = config or EngineConfig()
    store = FactStore(session, company.id)
    fy = period.fiscal_year
    prior_period = None
    if fy is not None:
        prior_period = await store.period_by_fy(fy - 1)

    ctx = await market_context(session, store, period, company.sector)
    cache: dict = {}

    rows: list[dict] = []

    def add(name: str, result: MetricResult) -> None:
        rows.append(
            dict(
                metric_name=name,
                value=result.value,
                unit=result.unit,
                formula=result.formula,
                inputs=result.inputs,
            )
        )

    # --- Growth ---
    add("revenue_cagr_3y", await revenue_cagr_3y(session, store, period, cache))
    add("revenue_cagr_5y", await revenue_cagr_5y(session, store, period, cache))
    add("revenue_cagr_10y", await revenue_cagr_10y(session, store, period, cache))
    add("ebit_cagr_3y", await ebit_cagr_3y(session, store, period, cache))
    add("eps_cagr_3y", await eps_cagr_3y(session, store, period, cache))

    # --- Cash flow ---
    fcf_per_fy = await fcf_series(session, store, cache)
    cache["fcf_series"] = fcf_per_fy
    add("ocf", await ocf(session, store, period))
    add("capex", await capex(session, store, period))
    add("fcf", await fcf(session, store, period))
    add("fcf_margin", await fcf_margin(session, store, period))
    add("fcf_conversion", await fcf_conversion(session, store, period))
    add("fcf_cagr_3y", await fcf_cagr_3y(session, store, period, cache))

    # --- Profitability ---
    add("gross_margin", await gross_margin(session, store, period))
    add("ebitda_margin", await ebitda_margin(session, store, period))
    add("ebit_margin", await ebit_margin(session, store, period))
    add("net_margin", await net_margin(session, store, period))
    add("roe", await roe(session, store, period))
    add("roa", await roa(session, store, period))
    add("roic", await roic(session, store, period, company.sector))

    # --- Debt / health ---
    add("net_debt", await net_debt(session, store, period, company.sector))
    add(
        "net_debt_ebitda",
        await net_debt_ebitda(session, store, period, company.sector),
    )
    add("interest_coverage", await interest_coverage(session, store, period))
    add("current_ratio", await current_ratio(session, store, period))
    add("quick_ratio", await quick_ratio(session, store, period))
    add(
        "altman_z",
        await altman_z(session, store, period, ctx.market_cap),
    )
    add(
        "piotroski_f",
        await piotroski_f(session, store, period, prior_period),
    )

    # --- Valuation (market-data driven) ---
    add("pe", await pe(session, store, period, ctx))
    add("pb", await pb(session, store, period, ctx))
    add("ev_ebitda", await ev_ebitda(session, store, period, ctx, company.sector))
    add("ev_ebit", await ev_ebit(session, store, period, ctx, company.sector))
    add("ev_sales", await ev_sales(session, store, period, ctx, company.sector))
    add("fcf_yield", await fcf_yield(session, store, period, ctx))
    add("dividend_yield", await dividend_yield(session, store, period, ctx))

    # --- Dividends / dilution ---
    add("dividend_payout", await dividend_payout(session, store, period))
    add("dilution_1y", await dilution_1y(session, store, period))
    add("dilution_3y", await dilution_3y(session, store, period))

    # --- Market statistics (company-level; attached to this period) ---
    if closes is not None:
        add(
            "volatility",
            MetricResult(
                value=market_volatility(closes),
                unit="percent",
                formula="Annualised sample stdev of daily returns (252 trading days), in percent",
                inputs={"n_returns": len([c for c in closes if c is not None]) - 1},
            ),
        )
        add(
            "max_drawdown",
            MetricResult(
                value=max_drawdown(closes),
                unit="percent",
                formula="Largest peak-to-trough decline over the price series, in percent (negative)",
                inputs={},
            ),
        )

    # --- Persist ---
    for row in rows:
        await _upsert(
            session,
            company.id,
            period.id,
            period.fiscal_year,
            row["metric_name"],
            MetricResult(
                value=row["value"],
                unit=row["unit"],
                formula=row["formula"],
                inputs=row["inputs"],
            ),
        )
    await session.flush()
    return rows


async def compute_company(
    session: AsyncSession,
    company: Company,
    config: Optional[EngineConfig] = None,
) -> list[dict]:
    """Compute every period of one company, plus composite scores on the
    latest period."""
    config = config or EngineConfig()
    store = FactStore(session, company.id)
    periods = await store.periods(consolidated_only=True)

    # Market statistics once per company (latest price series).
    closes: list[Optional[float]] = []
    stmt = (
        select(Security.id)
        .where(Security.company_id == company.id)
        .order_by(Security.listing_date.asc().nullslast())
        .limit(1)
    )
    security_id = (await session.execute(stmt)).scalar_one_or_none()
    if security_id is not None:
        price_rows = (
            await session.execute(
                select(DailyPrice.adjusted_close, DailyPrice.close)
                .where(DailyPrice.security_id == security_id)
                .order_by(DailyPrice.date.asc())
            )
        ).all()
        closes = [
            float(a) if a is not None else (float(b) if b is not None else None)
            for a, b in price_rows
        ]

    all_rows: list[dict] = []
    latest_results: dict[str, Optional[float]] = {}
    for period in periods:
        rows = await compute_period(
            session, company, period, config=config, closes=closes
        )
        for row in rows:
            all_rows.append(dict(row, company_id=company.id, period_id=period.id, fiscal_year=period.fiscal_year))
            latest_results[row["metric_name"]] = row["value"]

    # --- Composite scores on the latest period ---
    latest = periods[-1] if periods else None
    if latest is not None:
        sector = company.sector
        quality = quality_score(latest_results, sector)
        health = financial_health_score(latest_results, sector)
        valuation = valuation_score(latest_results, sector)
        for name, value in (
            ("quality_score", quality),
            ("financial_health_score", health),
            ("valuation_score", valuation),
        ):
            await _upsert(
                session,
                company.id,
                latest.id,
                latest.fiscal_year,
                name,
                MetricResult(
                    value=value,
                    unit="score",
                    formula=f"{name}: weighted average of available component sub-scores (0..100 bands, sector-adjusted weights)",
                    inputs={
                        "sector": sector,
                        "sector_group": sector_group(sector),
                    },
                ),
            )
        await session.flush()
        all_rows.extend(
            dict(
                metric_name=name,
                value=value,
                unit="score",
                company_id=company.id,
                period_id=latest.id,
                fiscal_year=latest.fiscal_year,
            )
            for name, value in (
                ("quality_score", quality),
                ("financial_health_score", health),
                ("valuation_score", valuation),
            )
        )
    return all_rows


async def compute_all(
    session: AsyncSession,
    config: Optional[EngineConfig] = None,
) -> dict[object, list[dict]]:
    """Compute every metric for every company. Returns {company_id: rows}."""
    from sqlalchemy import select

    stmt = select(Company).order_by(Company.name.asc())
    companies = list((await session.execute(stmt)).scalars())
    out: dict[object, list[dict]] = {}
    for company in companies:
        out[company.id] = await compute_company(session, company, config=config)
    return out
