"""Watchlist endpoints."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import SessionDep
from app.models import Company, Watchlist, WatchlistItem
from app.schemas import WatchlistCreate, WatchlistItemAdd, WatchlistOut

router = APIRouter()


@router.post("/watchlists", response_model=WatchlistOut, status_code=201)
async def create_watchlist(payload: WatchlistCreate, session: SessionDep):
    wl = Watchlist(name=payload.name)
    session.add(wl)
    await session.commit()
    await session.refresh(wl)
    return WatchlistOut.model_validate(wl)


@router.get("/watchlists", response_model=list[WatchlistOut])
async def list_watchlists(session: SessionDep):
    rows = (await session.execute(select(Watchlist).order_by(Watchlist.created_at.desc()))).scalars().all()
    return [WatchlistOut.model_validate(r) for r in rows]


@router.post("/watchlists/{watchlist_id}/companies", status_code=204)
async def add_company_to_watchlist(
    watchlist_id: UUID,
    payload: WatchlistItemAdd,
    session: SessionDep,
):
    wl = (await session.execute(select(Watchlist).where(Watchlist.id == watchlist_id))).scalar_one_or_none()
    if wl is None:
        raise HTTPException(status_code=404, detail="Watchlist not found")
    company = (await session.execute(select(Company).where(Company.id == payload.company_id))).scalar_one_or_none()
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found")
    exists = (
        await session.execute(
            select(WatchlistItem).where(
                WatchlistItem.watchlist_id == watchlist_id,
                WatchlistItem.company_id == payload.company_id,
            )
        )
    ).scalar_one_or_none()
    if exists is None:
        session.add(WatchlistItem(watchlist_id=watchlist_id, company_id=payload.company_id))
        await session.commit()
    return None


@router.get("/watchlists/{watchlist_id}/companies")
async def list_watchlist_companies(watchlist_id: UUID, session: SessionDep):
    wl = (await session.execute(select(Watchlist).where(Watchlist.id == watchlist_id))).scalar_one_or_none()
    if wl is None:
        raise HTTPException(status_code=404, detail="Watchlist not found")
    rows = (
        await session.execute(
            select(Company)
            .join(WatchlistItem, WatchlistItem.company_id == Company.id)
            .where(WatchlistItem.watchlist_id == watchlist_id)
            .order_by(Company.name)
        )
    ).scalars().all()
    return [
        {"id": str(c.id), "name": c.name, "market": c.market, "sector": c.sector, "isin": c.isin}
        for c in rows
    ]


__all__ = ["router"]
