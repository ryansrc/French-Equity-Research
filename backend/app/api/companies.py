"""Company endpoints: referential, financials, metrics, documents."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import SessionDep
from app.models import (
    Company,
    ComputedMetric,
    Document,
    FinancialFact,
    FinancialPeriod,
    Security,
)
from app.schemas import (
    CompanyDetail,
    CompanyOut,
    FinancialsOut,
    MetricsOut,
    PaginatedCompanies,
)

router = APIRouter()


@router.get("/companies", response_model=PaginatedCompanies)
async def list_companies(
    session: SessionDep,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    market: Optional[str] = Query(None),
    sector: Optional[str] = Query(None),
    include_delisted: bool = Query(False),
):
    stmt = select(Company)
    if not include_delisted:
        stmt = stmt.where(Company.is_delisted.is_(False))
    if market:
        stmt = stmt.where(Company.market == market)
    if sector:
        stmt = stmt.where(Company.sector == sector)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await session.execute(count_stmt)).scalar_one()

    stmt = (
        stmt.order_by(Company.name)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = (await session.execute(stmt)).scalars().all()
    return PaginatedCompanies(
        items=[CompanyOut.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/companies/{company_id}", response_model=CompanyDetail)
async def get_company(company_id: UUID, session: SessionDep):
    stmt = (
        select(Company)
        .options(selectinload(Company.securities))
        .where(Company.id == company_id)
    )
    company = (await session.execute(stmt)).scalar_one_or_none()
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found")
    return CompanyDetail.model_validate(company)


@router.get("/companies/{company_id}/financials", response_model=FinancialsOut)
async def get_financials(company_id: UUID, session: SessionDep):
    company = (await session.execute(select(Company).where(Company.id == company_id))).scalar_one_or_none()
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found")

    periods = (
        await session.execute(
            select(FinancialPeriod)
            .where(FinancialPeriod.company_id == company_id)
            .order_by(FinancialPeriod.fiscal_year.desc().nullslast(), FinancialPeriod.period_end.desc().nullslast())
        )
    ).scalars().all()

    facts = (
        await session.execute(
            select(FinancialFact)
            .join(FinancialPeriod, FinancialFact.period_id == FinancialPeriod.id)
            .where(FinancialPeriod.company_id == company_id)
            .order_by(FinancialFact.concept)
        )
    ).scalars().all()

    return FinancialsOut(
        company_id=company_id,
        periods=periods,
        facts=facts,
    )


@router.get("/companies/{company_id}/metrics", response_model=MetricsOut)
async def get_metrics(company_id: UUID, session: SessionDep):
    company = (await session.execute(select(Company).where(Company.id == company_id))).scalar_one_or_none()
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found")

    metrics = (
        await session.execute(
            select(ComputedMetric)
            .where(ComputedMetric.company_id == company_id)
            .order_by(ComputedMetric.metric_name)
        )
    ).scalars().all()
    return MetricsOut(company_id=company_id, metrics=metrics)


@router.get("/companies/{company_id}/documents")
async def get_documents(company_id: UUID, session: SessionDep):
    company = (await session.execute(select(Company).where(Company.id == company_id))).scalar_one_or_none()
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found")
    docs = (
        await session.execute(
            select(Document)
            .where(Document.company_id == company_id)
            .order_by(Document.collected_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": str(d.id),
            "source": d.source,
            "document_type": d.document_type,
            "title": d.title,
            "published_at": d.published_at.isoformat() if d.published_at else None,
            "collected_at": d.collected_at.isoformat(),
            "sha256": d.sha256,
            "file_format": d.file_format,
        }
        for d in docs
    ]


__all__ = ["router"]
