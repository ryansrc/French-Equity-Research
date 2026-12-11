"""Seed helpers for integration tests.

Creates the minimal graph: document -> company -> period -> facts, plus
security and daily prices. Every fact references one document per company.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Company,
    Document,
    FinancialFact,
    FinancialPeriod,
    Security,
    DailyPrice,
)


async def seed_document(
    session: AsyncSession,
    sha256: str,
    company_id=None,
    source: str = "test",
    document_type: str = "annual_report",
) -> Document:
    doc = Document(
        company_id=company_id,
        source=source,
        document_type=document_type,
        title="Test document",
        sha256=sha256,
    )
    session.add(doc)
    await session.flush()
    return doc


async def seed_company(
    session: AsyncSession,
    name: str = "Test Company",
    sector: Optional[str] = "industrial",
    market: str = "euronext_paris",
    siren: Optional[str] = None,
    isin: Optional[str] = None,
) -> Company:
    company = Company(
        name=name,
        legal_name=f"Legal {name}",
        market=market,
        sector=sector,
        siren=siren,
        isin=isin,
    )
    session.add(company)
    await session.flush()
    return company


async def seed_period(
    session: AsyncSession,
    company: Company,
    fiscal_year: int,
    period_end: date,
    period_start: Optional[date] = None,
    label: Optional[str] = None,
    currency: str = "EUR",
) -> FinancialPeriod:
    period = FinancialPeriod(
        company_id=company.id,
        period_type="duration",
        period_start=period_start,
        period_end=period_end,
        fiscal_year=fiscal_year,
        is_consolidated=True,
        currency=currency,
        period_label=label or f"FY{fiscal_year}",
    )
    session.add(period)
    await session.flush()
    return period


async def seed_fact(
    session: AsyncSession,
    company: Company,
    period: FinancialPeriod,
    document: Document,
    concept: str,
    value,
    unit: str = "EUR",
    currency: str = "EUR",
    fiscal_year: Optional[int] = None,
    period_type: str = "duration",
) -> FinancialFact:
    fact = FinancialFact(
        company_id=company.id,
        period_id=period.id,
        document_id=document.id,
        concept=concept,
        value=Decimal(str(value)) if value is not None else None,
        unit=unit,
        currency=currency,
        fiscal_year=fiscal_year or period.fiscal_year,
        period_type=period_type,
    )
    session.add(fact)
    await session.flush()
    return fact


async def seed_security(
    session: AsyncSession,
    company: Company,
    symbol: str = "TEST.PA",
    isin: Optional[str] = None,
) -> Security:
    security = Security(
        company_id=company.id,
        symbol=symbol,
        isin=isin,
        currency="EUR",
    )
    session.add(security)
    await session.flush()
    return security


async def seed_price(
    session: AsyncSession,
    security: Security,
    day: date,
    close: float,
    adjusted: Optional[float] = None,
) -> DailyPrice:
    price = DailyPrice(
        security_id=security.id,
        date=day,
        close=close,
        adjusted_close=adjusted if adjusted is not None else close,
    )
    session.add(price)
    await session.flush()
    return price
