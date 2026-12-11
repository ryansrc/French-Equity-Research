"""Integration tests for the financial engine (DB-backed).

These run against a real PostgreSQL database (see tests/conftest.py). They
exercise the full flow: seed facts -> compute -> assert computed_metrics rows.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models import ComputedMetric, FinancialPeriod
from app.financial_engine.compute import compute_company
from tests.helpers import (
    seed_company,
    seed_document,
    seed_fact,
    seed_period,
    seed_price,
    seed_security,
)

INDUSTRIAL_FACTS = {
    "Revenues": Decimal("161"),
    "CostOfRevenue": Decimal("60"),
    "OperatingIncomeLoss": Decimal("40"),
    "DepreciationDepletionAndAmortization": Decimal("10"),
    "NetIncomeLoss": Decimal("30"),
    "EarningsPerShareDiluted": Decimal("3"),
    "CommonStockSharesOutstanding": Decimal("10"),
    "Assets": Decimal("500"),
    "StockholdersEquity": Decimal("200"),
    "CashAndCashEquivalents": Decimal("30"),
    "LongTermDebtNoncurrent": Decimal("80"),
    "ShortTermBorrowings": Decimal("20"),
    "CurrentAssets": Decimal("120"),
    "CurrentLiabilities": Decimal("60"),
    "Inventory": Decimal("20"),
    "NetCashProvidedByUsedInOperatingActivities": Decimal("50"),
    "PaymentsToAcquirePropertyPlantAndEquipment": Decimal("-15"),
    "RetainedEarnings": Decimal("80"),
    "TotalLiabilities": Decimal("300"),
    "InterestExpense": Decimal("5"),
    "PaymentsOfDividends": Decimal("12"),
    "DividendsPerShare": Decimal("1.2"),
}

FY2022_FACTS = {
    "NetIncomeLoss": Decimal("25"),
    "Assets": Decimal("480"),
    "NetCashProvidedByUsedInOperatingActivities": Decimal("45"),
    "LongTermDebtNoncurrent": Decimal("70"),
    "ShortTermBorrowings": Decimal("15"),
    "CurrentAssets": Decimal("110"),
    "CurrentLiabilities": Decimal("55"),
    "Inventory": Decimal("15"),
    "CostOfRevenue": Decimal("50"),
    "Revenues": Decimal("140"),
    "CommonStockSharesOutstanding": Decimal("10"),
}

FY2020_FACTS = {
    "Revenues": Decimal("100"),
    "OperatingIncomeLoss": Decimal("20"),
    "NetIncomeLoss": Decimal("10"),
    "CommonStockSharesOutstanding": Decimal("10"),
}


async def _seed_industrial_company(session, sector="industrial") -> object:
    company = await seed_company(session, name="TestCo", sector=sector, siren="123456789", isin="FR0000TEST1")
    doc = await seed_document(session, company_id=company.id, sha256="a" * 64)
    periods = {}
    for fy, end in ((2020, date(2020, 12, 31)), (2022, date(2022, 12, 31)), (2023, date(2023, 12, 31))):
        periods[fy] = await seed_period(session, company, fiscal_year=fy, period_end=end)
    # staggered period for the same fiscal year 2023 (different month-end)
    periods["2023b"] = await seed_period(
        session, company, fiscal_year=2023, period_start=date(2022, 7, 1),
        period_end=date(2023, 6, 30), label="FY2023 staggered",
    )
    for fy, facts in ((2023, INDUSTRIAL_FACTS), (2022, FY2022_FACTS), (2020, FY2020_FACTS)):
        for concept, value in facts.items():
            await seed_fact(session, company, periods[fy], doc, concept, value,
                            period_type="duration" if fy != 2023 or concept not in (
                                "Assets", "StockholdersEquity", "CashAndCashEquivalents",
                                "LongTermDebtNoncurrent", "ShortTermBorrowings",
                                "CurrentAssets", "CurrentLiabilities", "Inventory",
                                "CommonStockSharesOutstanding",
                            ) else "instant",
                            fiscal_year=fy)
    # staggered 2023b period repeats revenue (same fiscal year -> same series value)
    await seed_fact(session, company, periods["2023b"], doc, "Revenues", Decimal("161"),
                    period_type="duration", fiscal_year=2023)
    security = await seed_security(session, company, symbol="TEST.PA", isin="FR0000TEST2")
    await seed_price(session, security, date(2023, 12, 31), close=30.0)
    return company


async def _metric_values(session, company_id) -> dict:
    rows = (
        await session.execute(select(ComputedMetric).where(ComputedMetric.company_id == company_id))
    ).scalars().all()
    return {r.metric_name: r for r in rows}


@pytest.mark.integration
async def test_compute_industrial_full(session):
    company = await _seed_industrial_company(session, sector="industrial")
    rows = await compute_company(session, company)
    await session.commit()

    m = await _metric_values(session, company.id)
    names = {r["metric_name"] for r in rows}
    assert "quality_score" in names and "financial_health_score" in names and "valuation_score" in names

    def val(name):
        v = m[name].value
        return None if v is None else float(v)

    # --- Growth (FY2020 -> FY2023, exactly 3 years) ---
    assert abs(val("revenue_cagr_3y") - 17.2039) < 0.01      # (161/100)^(1/3)-1
    assert abs(val("ebit_cagr_3y") - 25.9921) < 0.01         # (40/20)^(1/3)-1
    assert abs(val("eps_cagr_3y") - 44.2249) < 0.01          # (30/10)^(1/3)-1
    assert val("revenue_cagr_5y") is None                    # FY2018 absent
    assert val("revenue_cagr_10y") is None

    # --- Cash flow ---
    assert val("ocf") == 50
    assert val("capex") == 15                                 # -15 stored, abs taken
    assert val("fcf") == 35
    assert abs(val("fcf_margin") - 21.7391) < 0.01           # 35/161
    assert abs(val("fcf_conversion") - 1.1667) < 0.01           # 35/30
    assert val("fcf_cagr_3y") is None                         # FCF FY2020 absent

    # --- Profitability ---
    assert abs(val("gross_margin") - 62.7329) < 0.01
    assert abs(val("ebitda_margin") - 31.0559) < 0.01        # (40+10)/161
    assert abs(val("ebit_margin") - 24.8447) < 0.01
    assert abs(val("net_margin") - 18.6335) < 0.01
    assert val("roe") == 15                                   # 30/200
    assert val("roa") == 6                                    # 30/500
    assert abs(val("roic") - 14.8148) < 0.01                 # 40/(200+70)

    # --- Debt / health ---
    assert val("net_debt") == 70                              # 100-30
    assert val("net_debt_ebitda") == 1.4                      # 70/50
    assert val("interest_coverage") == 8                      # 40/5
    assert val("current_ratio") == 2                          # 120/60
    assert abs(val("quick_ratio") - 1.66667) < 0.01          # (120-20)/60
    assert abs(val("altman_z") - 1.554) < 0.01
    assert val("piotroski_f") == 6                            # 9 criteria, 6 met

    # --- Valuation (price 30, shares 10 -> cap 300, EV 370) ---
    assert val("pe") == 10                                    # 30/3
    assert val("pb") == 1.5                                   # 30/(200/10)
    assert val("ev_ebitda") == 7.4                            # 370/50
    assert val("ev_ebit") == 9.25                             # 370/40
    assert abs(val("ev_sales") - 2.2981) < 0.01              # 370/161
    assert abs(val("fcf_yield") - 11.6667) < 0.01            # 35/300
    assert val("dividend_yield") == 4                         # 1.2/30

    # --- Dividends / dilution ---
    assert val("dividend_payout") == 40                       # 12/30
    assert val("dilution_1y") == 0                            # shares stable FY2022->FY2023
    assert val("dilution_3y") == 0                            # shares stable FY2020->FY2023

    # --- Market stats (single price) ---
    assert val("volatility") is None                          # not enough returns
    assert val("max_drawdown") == 0.0

    # --- Scores ---
    for key in ("quality_score", "financial_health_score", "valuation_score"):
        v = val(key)
        assert v is not None and 0 <= v <= 100, (key, v)
    assert abs(val("quality_score") - 90.0) < 0.5
    assert abs(val("financial_health_score") - 57.5) < 0.5
    assert abs(val("valuation_score") - 86.66) < 0.5

    # --- Row metadata ---
    fcf_row = m["fcf"]
    assert fcf_row.unit == "eur"
    assert fcf_row.formula is not None and "FCF = OCF - CapEx" in fcf_row.formula
    assert fcf_row.inputs is not None
    assert fcf_row.computed_at is not None
    assert fcf_row.period.fiscal_year == 2023

    # staggered period for FY2023 must produce the same series result
    from sqlalchemy.orm import selectinload

    rows_b = (
        await session.execute(
            select(ComputedMetric)
            .options(selectinload(ComputedMetric.period))
            .where(
                ComputedMetric.company_id == company.id,
                ComputedMetric.metric_name == "revenue_cagr_3y",
            )
        )
    ).scalars().all()
    by_label = {r.period.period_label: (None if r.value is None else float(r.value)) for r in rows_b}
    assert abs(by_label["FY2023"] - 17.2039) < 0.01
    assert abs(by_label["FY2023 staggered"] - 17.2039) < 0.01
    assert by_label["FY2020"] is None   # FY2017 absent
    assert by_label["FY2022"] is None   # FY2019 absent


@pytest.mark.integration
async def test_compute_bank_sector_exclusions(session):
    company = await _seed_industrial_company(session, sector="banks")
    await compute_company(session, company)
    await session.commit()

    m = await _metric_values(session, company.id)
    # Leverage / EV-based metrics are not meaningful for banks/insurers.
    assert m["net_debt"].value is None
    assert m["net_debt_ebitda"].value is None
    assert m["roic"].value is None
    assert m["ev_ebitda"].value is None
    assert m["ev_ebit"].value is None
    assert m["ev_sales"].value is None
    # But profitability and price multiples still compute.
    assert m["roe"].value == 15
    assert m["pe"].value == 10
    assert m["pb"].value == 1.5


@pytest.mark.integration
async def test_compute_missing_data_is_null_never_zero(session):
    company = await seed_company(session, name="EmptyCo", sector="industrial", siren="987654321", isin="FR0000TEST3")
    doc = await seed_document(session, company_id=company.id, sha256="b" * 64)
    period = await seed_period(session, company, fiscal_year=2023, period_end=date(2023, 12, 31))
    await seed_fact(session, company, period, doc, "Revenues", Decimal("0"),
                    period_type="duration", fiscal_year=2023)
    await compute_company(session, company)
    await session.commit()

    m = await _metric_values(session, company.id)
    # Revenue is 0 -> every margin is NULL (division by zero), never 0.
    assert m["net_margin"].value is None
    assert m["ebit_margin"].value is None
    assert m["roe"].value is None
    assert m["roa"].value is None
    assert m["pe"].value is None
    assert m["pb"].value is None
    assert m["fcf"].value is None


@pytest.mark.integration
async def test_compute_upsert_is_idempotent(session):
    company = await _seed_industrial_company(session, sector="industrial")
    await compute_company(session, company)
    await compute_company(session, company)  # second run must not violate uniqueness
    await session.commit()

    m = await _metric_values(session, company.id)
    assert m["roe"].value == 15
    assert m["fcf"].value == 35
    # exactly one row per metric for the FY2023 period after two runs
    latest_period_label = (
        await session.execute(select(FinancialPeriod.period_label).where(FinancialPeriod.company_id == company.id).order_by(FinancialPeriod.fiscal_year.desc(), FinancialPeriod.period_end.desc()).limit(1))
    ).scalar_one()
    for name in ("roe", "fcf", "revenue_cagr_3y", "quality_score"):
        rows = (
            await session.execute(
                select(ComputedMetric)
                .join(FinancialPeriod, FinancialPeriod.id == ComputedMetric.period_id)
                .where(
                    ComputedMetric.company_id == company.id,
                    ComputedMetric.metric_name == name,
                    FinancialPeriod.period_label == latest_period_label,
                )
            )
        ).scalars().all()
        assert len(rows) == 1
