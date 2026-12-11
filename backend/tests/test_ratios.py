"""Unit tests for the safe-math primitives (app/financial_engine/ratios.py).

No database required.
"""

from app.financial_engine.ratios import cagr, clamp, finite, growth, safe_divide


def test_safe_divide_normal():
    assert safe_divide(10, 2) == 5.0


def test_safe_divide_negative_denominator_allowed():
    assert safe_divide(-10, 2) == -5.0
    assert safe_divide(10, -2) == -5.0


def test_safe_divide_zero_denominator_is_null():
    assert safe_divide(10, 0) is None


def test_safe_divide_missing_input_is_null():
    assert safe_divide(None, 2) is None
    assert safe_divide(10, None) is None
    assert safe_divide(None, None) is None


def test_cagr_normal():
    assert abs(cagr(100.0, 161.0, 3) - 0.17204) < 1e-4


def test_cagr_missing_input_is_null():
    assert cagr(None, 161.0, 3) is None
    assert cagr(100.0, None, 3) is None


def test_cagr_non_positive_start_is_null():
    # CAGR from a zero or negative base is undefined.
    assert cagr(0.0, 161.0, 3) is None
    assert cagr(-100.0, 161.0, 3) is None


def test_cagr_negative_end_is_null():
    assert cagr(100.0, -50.0, 3) is None


def test_cagr_invalid_years_is_null():
    assert cagr(100.0, 161.0, 0) is None
    assert cagr(100.0, 161.0, -2) is None


def test_growth_normal():
    assert abs(growth(100.0, 150.0) - 0.5) < 1e-12


def test_growth_non_positive_start_is_null():
    assert growth(0.0, 150.0) is None
    assert growth(-100.0, 150.0) is None
    assert growth(None, 150.0) is None


def test_clamp():
    assert clamp(0.5, 0.0, 1.0) == 0.5
    assert clamp(-1.0, 0.0, 1.0) == 0.0
    assert clamp(2.0, 0.0, 1.0) == 1.0
    assert clamp(None, 0.0, 1.0) is None


def test_finite_rejects_nan_inf():
    import math

    assert finite(float("nan")) is None
    assert finite(float("inf")) is None
    assert finite(float("-inf")) is None
    assert finite(1.5) == 1.5
    assert finite(None) is None
