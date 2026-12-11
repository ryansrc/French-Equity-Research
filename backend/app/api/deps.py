"""FastAPI dependencies."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session

# Dependency injected into path operations: `session: SessionDep`.
SessionDep = Annotated[AsyncSession, Depends(get_session)]

__all__ = ["SessionDep"]
