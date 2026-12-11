"""Market overview endpoint."""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import func, select

from app.api.deps import SessionDep
from app.models import Company

router = APIRouter()


@router.get("/market/overview")
async def market_overview(session: SessionDep):
    total = (await session.execute(select(func.count()).select_from(Company))).scalar_one()

    by_market = (
        await session.execute(
            select(Company.market, func.count(Company.id))
            .where(Company.is_delisted.is_(False))
            .group_by(Company.market)
        )
    ).all()

    by_sector = (
        await session.execute(
            select(Company.sector, func.count(Company.id))
            .where(Company.is_delisted.is_(False))
            .where(Company.sector.is_not(None))
            .group_by(Company.sector)
        )
    ).all()

    return {
        "companies_count": total,
        "by_market": {m or "unknown": n for m, n in by_market},
        "by_sector": {s or "unknown": n for s, n in by_sector},
        "latest_publications": [],
    }


__all__ = ["router"]
