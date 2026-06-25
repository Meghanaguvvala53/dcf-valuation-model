"""
Run the DCF model. Prints a clean summary to the terminal and
writes the Excel valuation workbook to output/.

Usage:
    python run.py
"""

from assumptions import SAMPLE_HISTORICAL, SAMPLE_CONFIG
from dcf import run_dcf, sensitivity_table
from excel_output import build_excel


def print_summary(results, current_price):
    print(f"\n{'='*60}")
    print(f"  {SAMPLE_CONFIG.company_name} ({SAMPLE_CONFIG.ticker}) — DCF Valuation")
    print(f"  Current Price: ${current_price:.2f}")
    print(f"{'='*60}")
    print(f"  {'Scenario':<10} {'EV ($M)':>10} {'IV/Share':>10} {'Upside':>10}")
    print(f"  {'-'*46}")
    for r in results:
        sign = "+" if r.upside_pct >= 0 else ""
        print(
            f"  {r.scenario_name:<10} "
            f"{r.enterprise_value:>10,.0f} "
            f"{r.intrinsic_value_per_share:>10.2f} "
            f"{sign}{r.upside_pct:>9.1f}%"
        )
    print(f"{'='*60}\n")


def main():
    results, _ = build_excel(SAMPLE_HISTORICAL, SAMPLE_CONFIG)
    print_summary(results, SAMPLE_CONFIG.current_price)
    print("open output/ACME_DCF_Valuation.xlsx to see the full model")


if __name__ == "__main__":
    main()
