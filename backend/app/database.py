"""Database session & engine setup for FER.

Single source of truth for the async SQLAlchemy engine and session factory.
PostgreSQL is reached only via DATABASE_URL (never exposed publicly).

The engine is created lazily on first use so the module can be imported and
tested without a live database or driver present.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy declarative models."""


_engine: Optional[object] = None
_session_factory: Optional[object] = None


def create_engine_and_session(database_url: str | None = None):
    url = database_url or settings.database_url
    engine = create_async_engine(
        url,
        echo=settings.app_debug,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
    )
    session_factory = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    return engine, session_factory


def _build():
    global _engine, _session_factory
    if _engine is None:
        _engine, _session_factory = create_engine_and_session()
    return _engine, _session_factory


async def get_session() -> AsyncSession:
    _, factory = _build()
    async with factory() as session:
        yield session


# Module-level engine/session factory (created lazily on first access, but
# exported eagerly so `app.api.deps` and worker entrypoints can import them
# without a live database at import time).
engine, AsyncSessionLocal = create_engine_and_session()


def get_engine() -> object:
    _build()
    return _engine
