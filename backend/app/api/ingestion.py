"""Ingestion status endpoint."""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import SessionDep
from app.models import IngestionRun

router = APIRouter()


@router.get("/ingestion/status", response_model=list[dict])
async def ingestion_status(session: SessionDep):
    rows = (
        await session.execute(
            select(
                IngestionRun.source,
                IngestionRun.status,
                IngestionRun.finished_at,
                IngestionRun.records_processed,
                IngestionRun.error_message,
            )
            .order_by(IngestionRun.started_at.desc())
        )
    ).all()
    return [
        {
            "source": r.source,
            "status": r.status,
            "last_run_at": r.finished_at.isoformat() if r.finished_at else None,
            "records_processed": r.records_processed,
            "error_message": r.error_message,
        }
        for r in rows
    ]


__all__ = ["router"]
