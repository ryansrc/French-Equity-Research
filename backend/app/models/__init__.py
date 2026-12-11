"""FER SQLAlchemy models package.

Importing this module registers every declarative table with `Base.metadata`,
which Alembic uses for autogenerate and which FastAPI uses to create tables.
"""

from app.models.base import Base, TimestampMixin, UUIDPk, UTCDateTime  # noqa: F401
from app.models.company import Company, FinancialPeriod, Security  # noqa: F401
from app.models.document import DataSource, Document, IngestionRun  # noqa: F401
from app.models.fact import FinancialFact  # noqa: F401
from app.models.market import CompanyEvent, DailyPrice  # noqa: F401
from app.models.computed import ComputedMetric  # noqa: F401
from app.models.portfolio import (  # noqa: F401
    Watchlist,
    WatchlistItem,
    Portfolio,
    PortfolioPosition,
)

__all__ = [
    "Base",
    "TimestampMixin",
    "UUIDPk",
    "UTCDateTime",
    "Company",
    "Security",
    "FinancialPeriod",
    "Document",
    "DataSource",
    "IngestionRun",
    "FinancialFact",
    "DailyPrice",
    "CompanyEvent",
    "ComputedMetric",
    "Watchlist",
    "WatchlistItem",
    "Portfolio",
    "PortfolioPosition",
]
