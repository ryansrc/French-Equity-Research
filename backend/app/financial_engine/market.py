"""Market-implied statistics from daily prices.

Volatility: annualised sample standard deviation of daily returns
(adjusted close preferred), in percent. Needs at least 30 returns.
Max drawdown: largest peak-to-trough decline over the series, as a negative
percent (0.0 when the series only rises). Missing prices are skipped, never
treated as 0.
"""

from __future__ import annotations

import math
from typing import Optional


def volatility(
    closes: list[Optional[float]],
    min_returns: int = 30,
    trading_days_per_year: int = 252,
) -> Optional[float]:
    prices = [c for c in closes if c is not None and c > 0]
    if len(prices) < min_returns + 1:
        return None
    returns = [
        prices[i] / prices[i - 1] - 1.0 for i in range(1, len(prices))
    ]
    if len(returns) < min_returns:
        return None
    mean = sum(returns) / len(returns)
    variance = sum((r - mean) ** 2 for r in returns) / (len(returns) - 1)
    return math.sqrt(variance * trading_days_per_year) * 100.0


def max_drawdown(closes: list[Optional[float]]) -> Optional[float]:
    peak: Optional[float] = None
    worst = 0.0
    any_price = False
    for c in closes:
        if c is None or c <= 0:
            continue
        any_price = True
        if peak is None or c > peak:
            peak = c
        drawdown = (c - peak) / peak  # <= 0
        if drawdown < worst:
            worst = drawdown
    if not any_price:
        return None
    return worst * 100.0  # negative percent, 0.0 if no drawdown
