"""Unit tests for market statistics (app/financial_engine/market.py).

No database required.
"""

from app.financial_engine.market import max_drawdown, volatility


def test_volatility_insufficient_data_is_null():
    assert volatility([100.0] * 10) is None  # only 9 returns
    assert volatility([None] * 40) is None
    assert volatility([]) is None


def test_volatility_flat_series_is_zero():
    assert volatility([100.0] * 40) == 0.0


def test_volatility_skips_missing_prices():
    prices = [100.0] * 5 + [None] * 5 + [101.0] * 35
    v = volatility(prices)
    assert v is not None and v >= 0.0


def test_volatility_is_percent_scale():
    # Alternating +/- 2% daily returns -> annualised ~ 2%*sqrt(252)
    prices = []
    p = 100.0
    for i in range(100):
        prices.append(p)
        p = p * (1.02 if i % 2 == 0 else 1 / 1.02)
    v = volatility(prices)
    assert v is not None
    assert abs(v - 2.0 * (252 ** 0.5)) < 1.0


def test_max_drawdown_rising_series_is_zero():
    assert max_drawdown([100.0, 110.0, 120.0]) == 0.0


def test_max_drawdown_classic_case():
    # peak 110, trough 90 -> -18.18%, then new peak 120
    dd = max_drawdown([100.0, 110.0, 90.0, 120.0])
    assert abs(dd - (-0.181818 * 100.0)) < 0.01


def test_max_drawdown_skips_missing_and_null_when_empty():
    assert max_drawdown([100.0, None, 80.0]) == -20.0
    assert max_drawdown([]) is None
    assert max_drawdown([None, None]) is None
