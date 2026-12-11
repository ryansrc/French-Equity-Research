"""Unit tests for scoring bands and composite scores (app/financial_engine/scores.py).

No database required.
"""

from app.financial_engine.config import band_score
from app.financial_engine.scores import (
    financial_health_score,
    quality_score,
    valuation_score,
    sector_group,
)


def test_sector_group_mapping():
    assert sector_group("banks") == "financial"
    assert sector_group("insurance") == "financial"
    assert sector_group("reit") == "reit"
    assert sector_group("industrials") == "industrial"
    assert sector_group(None) == "industrial"
    assert sector_group("") == "industrial"


def test_band_score_null_input_is_null():
    assert band_score(None, None) is None


def test_band_score_linear_mapping():
    from app.financial_engine.config import Band

    band = Band(0.0, 0.15, True)
    assert band_score(0.0, band) == 0.0
    assert band_score(0.15, band) == 100.0
    assert abs(band_score(0.075, band) - 50.0) < 1e-9
    assert band_score(-5.0, band) == 0.0   # clamped
    assert band_score(1.0, band) == 100.0  # clamped


def test_band_score_inverted_lower_is_better():
    from app.financial_engine.config import Band

    band = Band(35.0, 8.0, False)  # P/E style
    assert band_score(8.0, band) == 100.0
    assert band_score(35.0, band) == 0.0
    assert abs(band_score(21.5, band) - 50.0) < 1e-9


def test_quality_score_full_data():
    m = {
        "roic": 20.0,
        "roe": 15.0,
        "net_margin": 15.0,
        "ebitda_margin": 25.0,
        "fcf_conversion": 1.25,
    }
    s = quality_score(m, "industrials")
    assert s is not None
    assert abs(s - 100.0) < 1e-9


def test_quality_score_missing_components_prorate():
    m = {"roic": 10.0}  # 10/20 -> 50 pts, weight 30
    s = quality_score(m, "industrials")
    assert s is not None
    assert abs(s - 50.0) < 1e-9


def test_quality_score_no_data_is_null():
    assert quality_score({}, "industrials") is None
    assert quality_score({"roic": None}, "industrials") is None


def test_health_score_full_data():
    m = {
        "current_ratio": 3.0,
        "quick_ratio": 1.5,
        "interest_coverage": 8.0,
        "net_debt_ebitda": -1.0,
        "altman_z": 3.0,
    }
    s = financial_health_score(m, "industrials")
    assert s is not None
    assert abs(s - 100.0) < 1e-9


def test_valuation_score_inverted():
    m = {"pe": 8.0, "pb": 1.0, "ev_ebitda": 6.0, "ev_sales": 1.0, "fcf_yield": 10.0}
    s = valuation_score(m, "industrials")
    assert s is not None
    assert abs(s - 100.0) < 1e-9


def test_financial_sector_drops_roic():
    # Financials weight roe/roa/net_margin; roic has no band -> ignored.
    m = {"roe": 12.0, "roa": 3.0, "net_margin": 20.0, "roic": 50.0}
    s = quality_score(m, "banks")
    assert s is not None
    assert abs(s - 100.0) < 1e-9
