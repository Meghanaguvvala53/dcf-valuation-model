"""
All model inputs live here. Change these numbers and the whole model updates.
Structured as dataclasses so inputs are explicit and type-checked rather than
scattered magic numbers across functions.
"""

from dataclasses import dataclass, field


@dataclass
class HistoricalData:
    """Last reported fiscal year actuals (in $M)."""
    revenue: float
    ebitda: float
    depreciation: float          # D&A
    capex: float
    net_working_capital_change: float
    tax_rate: float              # effective tax rate as a decimal
    shares_outstanding: float    # millions
    net_debt: float              # debt minus cash, can be negative (net cash)


@dataclass
class ScenarioAssumptions:
    name: str
    revenue_growth_rates: list[float]    # year-by-year, e.g. [0.12, 0.10, 0.09, 0.08, 0.07]
    ebitda_margin: float                 # assumed stable margin going forward
    capex_pct_revenue: float             # capex as % of revenue
    nwc_change_pct_revenue: float        # NWC change as % of revenue
    wacc: float                          # weighted average cost of capital
    terminal_growth_rate: float          # Gordon Growth terminal value


@dataclass
class ModelConfig:
    company_name: str
    ticker: str
    current_price: float                 # current market price per share
    projection_years: int = 5
    scenarios: list[ScenarioAssumptions] = field(default_factory=list)


# ── Sample model: fictional mid-cap tech company ──────────────────────────
# Numbers are fabricated for demonstration. Size is realistic for a
# $2-3B revenue software company.

SAMPLE_HISTORICAL = HistoricalData(
    revenue=2400.0,
    ebitda=480.0,
    depreciation=96.0,
    capex=144.0,
    net_working_capital_change=48.0,
    tax_rate=0.21,
    shares_outstanding=120.0,
    net_debt=-180.0,            # net cash position
)

SAMPLE_CONFIG = ModelConfig(
    company_name="Acme Software Inc.",
    ticker="ACME",
    current_price=42.50,
    projection_years=5,
    scenarios=[
        ScenarioAssumptions(
            name="Base",
            revenue_growth_rates=[0.12, 0.10, 0.09, 0.08, 0.07],
            ebitda_margin=0.21,
            capex_pct_revenue=0.06,
            nwc_change_pct_revenue=0.02,
            wacc=0.10,
            terminal_growth_rate=0.025,
        ),
        ScenarioAssumptions(
            name="Bull",
            revenue_growth_rates=[0.16, 0.14, 0.13, 0.12, 0.10],
            ebitda_margin=0.24,
            capex_pct_revenue=0.05,
            nwc_change_pct_revenue=0.02,
            wacc=0.09,
            terminal_growth_rate=0.03,
        ),
        ScenarioAssumptions(
            name="Bear",
            revenue_growth_rates=[0.07, 0.06, 0.05, 0.04, 0.04],
            ebitda_margin=0.18,
            capex_pct_revenue=0.07,
            nwc_change_pct_revenue=0.025,
            wacc=0.12,
            terminal_growth_rate=0.02,
        ),
    ],
)
