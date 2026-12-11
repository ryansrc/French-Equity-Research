"""Unit tests for the DCF module (app/financial_engine/dcf.py).

No database required. Expected values computed independently of the module.
"""

from app.financial_engine.dcf import DCFHypotheses, dcf_valuation

H = DCFHypotheses(
    revenue_start=100.0,
    growth_rate=0.05,
    operating_margin=0.20,
    tax_rate=0.25,
    capex=5.0,
    working_capital_change=2.0,
    wacc=0.10,
    terminal_growth=0.02,
    net_debt=20.0,
    shares_outstanding=10.0,
    current_price=8.0,
)


def test_dcf_base_scenario_values():
    scenarios = dcf_valuation(H)
    base = scenarios["base"]
    assert base is not None
    assert abs(base.enterprise_value - 134.979048) < 1e-4
    assert abs(base.equity_value - 114.979048) < 1e-4
    assert abs(base.value_per_share - 11.497905) < 1e-4
    assert abs(base.margin_of_safety - 0.437238) < 1e-4


def test_dcf_bear_is_worse_than_base():
    scenarios = dcf_valuation(H)
    assert scenarios["bear"] is not None
    assert scenarios["bear"].enterprise_value < scenarios["base"].enterprise_value
    assert scenarios["bear"].margin_of_safety < scenarios["base"].margin_of_safety


def test_dcf_bull_is_better_than_base():
    scenarios = dcf_valuation(H)
    assert scenarios["bull"] is not None
    assert scenarios["bull"].enterprise_value > scenarios["base"].enterprise_value
    assert scenarios["bull"].margin_of_safety > scenarios["base"].margin_of_safety


def test_dcf_missing_required_input_is_null():
    h = DCFHypotheses(revenue_start=100.0)  # only revenue_start
    scenarios = dcf_valuation(h)
    assert scenarios["base"] is None
    assert scenarios["bear"] is None
    assert scenarios["bull"] is None


def test_dcf_terminal_value_undefined_when_wacc_le_growth():
    h = DCFHypotheses(
        revenue_start=100.0,
        growth_rate=0.05,
        operating_margin=0.20,
        wacc=0.02,
        terminal_growth=0.02,
        shares_outstanding=10.0,
    )
    assert dcf_valuation(h)["base"] is None


def test_dcf_zero_shares_is_null():
    h = DCFHypotheses(
        revenue_start=100.0,
        growth_rate=0.05,
        operating_margin=0.20,
        wacc=0.10,
        shares_outstanding=0.0,
    )
    assert dcf_valuation(h)["base"] is None
