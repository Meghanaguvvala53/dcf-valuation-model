"""
Tests for the DCF engine. Financial math needs to be exactly right.
Each test pins a specific expected output so regressions are obvious.
"""

import sys
import pytest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dcf import project_fcf, terminal_value, run_dcf, sensitivity_table
from assumptions import (
    HistoricalData, ScenarioAssumptions, SAMPLE_HISTORICAL, SAMPLE_CONFIG
)


@pytest.fixture
def simple_hist():
    return HistoricalData(
        revenue=1000.0, ebitda=200.0, depreciation=40.0,
        capex=60.0, net_working_capital_change=20.0,
        tax_rate=0.25, shares_outstanding=100.0, net_debt=0.0,
    )


@pytest.fixture
def simple_scenario():
    return ScenarioAssumptions(
        name="Test",
        revenue_growth_rates=[0.10, 0.10, 0.10, 0.10, 0.10],
        ebitda_margin=0.20,
        capex_pct_revenue=0.06,
        nwc_change_pct_revenue=0.02,
        wacc=0.10,
        terminal_growth_rate=0.025,
    )


# ---- FCF projection ----

def test_revenue_grows_correctly(simple_hist, simple_scenario):
    projs = project_fcf(simple_hist, simple_scenario, 5)
    assert len(projs) == 5
    # year 1 revenue = 1000 * 1.10 = 1100
    assert abs(projs[0].revenue - 1100.0) < 0.1


def test_fcf_is_nopat_plus_da_minus_capex_minus_nwc(simple_hist, simple_scenario):
    projs = project_fcf(simple_hist, simple_scenario, 1)
    p = projs[0]
    expected = p.nopat + p.da - p.capex - p.nwc_change
    assert abs(p.free_cash_flow - expected) < 0.01


def test_discount_factor_year1(simple_hist, simple_scenario):
    projs = project_fcf(simple_hist, simple_scenario, 1)
    # 1 / (1 + 0.10)^1 = 0.9091
    assert abs(projs[0].discount_factor - 1/1.10) < 0.0001


def test_pv_fcf_equals_fcf_times_discount(simple_hist, simple_scenario):
    projs = project_fcf(simple_hist, simple_scenario, 5)
    for p in projs:
        assert abs(p.pv_fcf - p.free_cash_flow * p.discount_factor) < 0.1


# ---- terminal value ----

def test_terminal_value_formula():
    # TV = FCF * (1+g) / (wacc - g)
    tv = terminal_value(100.0, wacc=0.10, terminal_growth_rate=0.025)
    expected = 100.0 * 1.025 / (0.10 - 0.025)
    assert abs(tv - expected) < 0.01


def test_terminal_value_raises_when_wacc_le_growth():
    with pytest.raises(ValueError, match="must exceed"):
        terminal_value(100.0, wacc=0.025, terminal_growth_rate=0.025)


def test_terminal_value_raises_when_wacc_less_than_growth():
    with pytest.raises(ValueError):
        terminal_value(100.0, wacc=0.02, terminal_growth_rate=0.03)


# ---- full DCF ----

def test_equity_value_is_ev_minus_net_debt(simple_hist, simple_scenario):
    result = run_dcf(simple_hist, simple_scenario, 5, current_price=10.0)
    assert abs(result.equity_value - (result.enterprise_value - simple_hist.net_debt)) < 0.1


def test_net_cash_adds_to_equity(simple_hist, simple_scenario):
    hist_net_cash = HistoricalData(**{**simple_hist.__dict__, "net_debt": -200.0})
    r_base = run_dcf(simple_hist, simple_scenario, 5, 10.0)
    r_cash = run_dcf(hist_net_cash, simple_scenario, 5, 10.0)
    # net cash company should have higher equity value
    assert r_cash.equity_value > r_base.equity_value


def test_higher_wacc_lowers_value(simple_hist, simple_scenario):
    sc_low  = ScenarioAssumptions(**{**simple_scenario.__dict__, "wacc": 0.08})
    sc_high = ScenarioAssumptions(**{**simple_scenario.__dict__, "wacc": 0.14})
    r_low  = run_dcf(simple_hist, sc_low,  5, 10.0)
    r_high = run_dcf(simple_hist, sc_high, 5, 10.0)
    assert r_low.intrinsic_value_per_share > r_high.intrinsic_value_per_share


def test_bull_beats_base_beats_bear():
    scenarios = {s.name: s for s in SAMPLE_CONFIG.scenarios}
    r_bull = run_dcf(SAMPLE_HISTORICAL, scenarios["Bull"], 5, SAMPLE_CONFIG.current_price)
    r_base = run_dcf(SAMPLE_HISTORICAL, scenarios["Base"], 5, SAMPLE_CONFIG.current_price)
    r_bear = run_dcf(SAMPLE_HISTORICAL, scenarios["Bear"], 5, SAMPLE_CONFIG.current_price)
    assert r_bull.intrinsic_value_per_share > r_base.intrinsic_value_per_share > r_bear.intrinsic_value_per_share


# ---- sensitivity ----

def test_sensitivity_table_shape(simple_hist, simple_scenario):
    sens = sensitivity_table(simple_hist, simple_scenario, 5, 10.0)
    assert len(sens) == 5        # 5 WACC rows
    first_row = next(iter(sens.values()))
    assert len(first_row) == 5   # 5 TGR columns


def test_higher_growth_rate_higher_value(simple_hist, simple_scenario):
    sens = sensitivity_table(simple_hist, simple_scenario, 5, 10.0)
    wacc = simple_scenario.wacc
    growth_vals = sorted(sens[wacc].keys())
    values = [sens[wacc][g] for g in growth_vals if sens[wacc][g] is not None]
    # ascending growth rate -> ascending value
    assert values == sorted(values)
