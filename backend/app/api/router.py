"""Top-level API router assembling all feature routers (prefix /api)."""

from fastapi import APIRouter

from app.api import companies, ingestion, market, screener, valuation, watchlists

api_router = APIRouter(prefix="/api")

api_router.include_router(companies.router, tags=["companies"])
api_router.include_router(screener.router, tags=["screener"])
api_router.include_router(valuation.router, tags=["valuation"])
api_router.include_router(watchlists.router, tags=["watchlists"])
api_router.include_router(market.router, tags=["market"])
api_router.include_router(ingestion.router, tags=["ingestion"])

__all__ = ["api_router"]
