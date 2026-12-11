"""FER data collectors package.

Public API
----------
BaseCollector, CollectionResult, RawArchive, SourceUnavailable, SourceMalformed,
fetch_with_retry
"""

from app.collectors.base import (  # noqa: F401
    BaseCollector,
    CollectionResult,
    RawArchive,
    SourceMalformed,
    SourceUnavailable,
    fetch_with_retry,
)
from app.collectors.amf import AmfCollector  # noqa: F401
from app.collectors.esef import EsefCollector  # noqa: F401
from app.collectors.prices import PricesCollector  # noqa: F401
from app.collectors.referential import ReferentialCollector  # noqa: F401

__all__ = [
    "BaseCollector",
    "CollectionResult",
    "RawArchive",
    "SourceMalformed",
    "SourceUnavailable",
    "fetch_with_retry",
    "AmfCollector",
    "EsefCollector",
    "PricesCollector",
    "ReferentialCollector",
]
