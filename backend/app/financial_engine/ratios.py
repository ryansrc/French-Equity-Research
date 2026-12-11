"""Safe math primitives for financial formulas.

Golden rule of this module: undefined operations return None, never 0 and
never raise. Callers decide the unit / formula metadata.
"""

from __future__ import annotations

from typing import Optional

import math


def safe_divide(
    numerator: Optional[float],
    denominator: Optional[float],
) -> Optional[float]:
    """numerator / denominator, or None if missing or denominator is 0.

    Negative denominators are allowed (the result keeps its sign) — the only
    hard failure is division by zero.
    """
    if numerator is None or denominator is None:
        return None
    if denominator == 0:
        return None
    return numerator / denominator


def safe_pct(numerator: Optional[float], denominator: Optional[float]) -> Optional[float]:
    """safe_divide expressed as a percentage."""
    v = safe_divide(numerator, denominator)
    return None if v is None else v * 100.0


def cagr(
    start: Optional[float],
    end: Optional[float],
    years: int,
) -> Optional[float]:
    """Compound annual growth rate from `start` to `end` over `years`.

    Returns None if:
    * either value is missing,
    * years <= 0,
    * start <= 0 (a negative or zero base makes CAGR undefined — it is not
      replaced by 0 or by an arbitrary sign convention).
    """
    if start is None or end is None:
        return None
    if years is None or years <= 0:
        return None
    if start <= 0:
        return None
    if end < 0:
        return None
    return (end / start) ** (1.0 / years) - 1.0


def growth(start: Optional[float], end: Optional[float]) -> Optional[float]:
    """Simple growth (end - start) / start. None on missing input, start <= 0 or start == 0."""
    if start is None or end is None:
        return None
    if start <= 0:
        return None
    return (end - start) / start


def clamp(value: Optional[float], lo: float, hi: float) -> Optional[float]:
    if value is None:
        return None
    return max(lo, min(hi, value))


def is_positive(value: Optional[float]) -> bool:
    return value is not None and value > 0


def is_nonnegative(value: Optional[float]) -> bool:
    return value is not None and value >= 0


def finite(value: Optional[float]) -> Optional[float]:
    """Return None for non-finite floats (inf / nan) so they never reach the DB."""
    if value is None:
        return None
    if math.isnan(value) or math.isinf(value):
        return None
    return value
