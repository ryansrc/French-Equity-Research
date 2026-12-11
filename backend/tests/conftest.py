"""Pytest fixtures for the FER financial engine test suite.

Tests run against a real PostgreSQL database (the same driver/stack as the
application): `postgresql+psycopg://fer:***@localhost:5432/fer` by default,
overridable with FER_TEST_DATABASE_URL. When PostgreSQL is unavailable the
session fixture skips, so unit tests (no DB) still run.
"""

from __future__ import annotations

import asyncio
import os
import sys
from typing import Optional

if sys.platform == "win32":
    # psycopg's asyncio driver requires a selector event loop on Windows.
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.models.base import Base

TEST_DATABASE_URL = os.environ.get(
    "FER_TEST_DATABASE_URL",
    "postgresql+psycopg://fer:fer-dev-change-me@localhost:5432/fer",
)


@pytest.fixture
async def pg_engine():
    engine = create_async_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    try:
        async with engine.begin() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception as exc:  # pragma: no cover - depends on environment
        await engine.dispose()
        pytest.skip(
            f"PostgreSQL unavailable at {TEST_DATABASE_URL}: {exc!r}"
        )
    yield engine
    await engine.dispose()


@pytest.fixture
async def session(pg_engine) -> AsyncSession:
    async with pg_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSession(pg_engine, expire_on_commit=False) as sess:
        yield sess
    await sess.close()
    async with pg_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
