"""
DCF engine. Projects free cash flows, discounts them to present value,
adds a terminal value using Gordon Growth, and backs out equity value per share.

The math is standard IB textbook. The implementation decisions worth noting:
- NOPAT-based FCF (operating income after tax + D&A - capex - NWC change)
  rather than a cash-flow-statement approach, because we're projecting forward
  from assumptions rather than reading historical statements line by line
- Gordon Growth terminal value: TV = FCF_final * (1 + g) / (WACC - g)
  where g is the terminal growth rate assumption
- Equity value = enterprise value - net debt (net debt can be negative for
  a net cash company, which correctly adds to equity value)
"""

from dataclasses import dataclass
import numpy as np
from assumptions import HistoricalData, ScenarioAssumptions


@dataclass
class FCFProjection:
    year: int
    revenue: float
    ebitda: float
    ebit: float
    nopat: float          # net operating profit after tax
    da: float
    capex: float
    nwc_change: float
    free_cash_flow: float
    discount_factor: float
    pv_fcf: float


@dataclass
class ValuationResult:
    scenario_name: str
    fcf_projections: list[FCFProjection]
    terminal_value: float
    pv_terminal_value: float
    enterprise_value: float
    equity_value: float
    intrinsic_value_per_share: float
    upside_pct: float         # vs current market price


def project_fcf(
    hist: HistoricalData,
    scenario: ScenarioAssumptions,
    n_years: int,
) -> list[FCFProjection]:
    projections = []
    revenue = hist.revenue

    for i, g in enumerate(scenario.revenue_growth_rates[:n_years], start=1):
        revenue = revenue * (1 + g)
        ebitda = revenue * scenario.ebitda_margin
        da = hist.depreciation * (revenue / hist.revenue)  # scale D&A with revenue
        ebit = ebitda - da
        nopat = ebit * (1 - hist.tax_rate)
        capex = revenue * scenario.capex_pct_revenue
        nwc_change = revenue * scenario.nwc_change_pct_revenue

        fcf = nopat + da - capex - nwc_change

        discount_factor = 1 / (1 + scenario.wacc) ** i
        pv_fcf = fcf * discount_factor

        projections.append(FCFProjection(
            year=i,
            revenue=round(revenue, 1),
            ebitda=round(ebitda, 1),
            ebit=round(ebit, 1),
            nopat=round(nopat, 1),
            da=round(da, 1),
            capex=round(capex, 1),
            nwc_change=round(nwc_change, 1),
            free_cash_flow=round(fcf, 1),
            discount_factor=round(discount_factor, 4),
            pv_fcf=round(pv_fcf, 1),
        ))

    return projections


def terminal_value(
    final_fcf: float,
    wacc: float,
    terminal_growth_rate: float,
) -> float:
    """
    Gordon Growth terminal value.
    Requires WACC > terminal growth rate or the formula blows up to infinity.
    We raise explicitly rather than letting a division silently produce nonsense.
    """
    if wacc <= terminal_growth_rate:
        raise ValueError(
            f"WACC ({wacc:.1%}) must exceed terminal growth rate "
            f"({terminal_growth_rate:.1%}) for Gordon Growth to work"
        )
    return final_fcf * (1 + terminal_growth_rate) / (wacc - terminal_growth_rate)


def run_dcf(
    hist: HistoricalData,
    scenario: ScenarioAssumptions,
    n_years: int,
    current_price: float,
) -> ValuationResult:
    projections = project_fcf(hist, scenario, n_years)

    tv = terminal_value(
        projections[-1].free_cash_flow,
        scenario.wacc,
        scenario.terminal_growth_rate,
    )

    # discount terminal value back to today
    pv_tv = tv / (1 + scenario.wacc) ** n_years

    pv_fcfs = sum(p.pv_fcf for p in projections)
    enterprise_val = pv_fcfs + pv_tv

    # equity value = EV - net debt (negative net debt = net cash, correctly adds)
    equity_val = enterprise_val - hist.net_debt
    iv_per_share = equity_val / hist.shares_outstanding
    upside = (iv_per_share - current_price) / current_price * 100

    return ValuationResult(
        scenario_name=scenario.name,
        fcf_projections=projections,
        terminal_value=round(tv, 1),
        pv_terminal_value=round(pv_tv, 1),
        enterprise_value=round(enterprise_val, 1),
        equity_value=round(equity_val, 1),
        intrinsic_value_per_share=round(iv_per_share, 2),
        upside_pct=round(upside, 1),
    )


def sensitivity_table(
    hist: HistoricalData,
    base_scenario: ScenarioAssumptions,
    n_years: int,
    current_price: float,
    wacc_range: list[float] = None,
    growth_range: list[float] = None,
) -> dict:
    """
    2D sensitivity: equity value per share across a grid of WACC and
    terminal growth rate assumptions. The most-referenced output in
    any IB valuation because it shows how much the answer depends on
    the most uncertain inputs.
    """
    if wacc_range is None:
        wacc_range = [base_scenario.wacc - 0.02, base_scenario.wacc - 0.01,
                      base_scenario.wacc,
                      base_scenario.wacc + 0.01, base_scenario.wacc + 0.02]
    if growth_range is None:
        g = base_scenario.terminal_growth_rate
        growth_range = [g - 0.01, g - 0.005, g, g + 0.005, g + 0.01]

    table = {}
    for wacc in wacc_range:
        row = {}
        for tgr in growth_range:
            sc = ScenarioAssumptions(
                name="sensitivity",
                revenue_growth_rates=base_scenario.revenue_growth_rates,
                ebitda_margin=base_scenario.ebitda_margin,
                capex_pct_revenue=base_scenario.capex_pct_revenue,
                nwc_change_pct_revenue=base_scenario.nwc_change_pct_revenue,
                wacc=wacc,
                terminal_growth_rate=tgr,
            )
            try:
                result = run_dcf(hist, sc, n_years, current_price)
                row[tgr] = result.intrinsic_value_per_share
            except ValueError:
                row[tgr] = None
        table[wacc] = row

    return table
