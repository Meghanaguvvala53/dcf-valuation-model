"""
Builds the Excel output. Four sheets:
  1. Valuation Summary   - headline numbers, all three scenarios
  2. FCF Schedule        - year-by-year projections for the base case
  3. Sensitivity Table   - WACC x terminal growth heatmap
  4. Scenario Comparison - bull / base / bear side by side

Formatting follows standard IB conventions: blue headers, alternating rows,
red for negative values, green for positive upside.
"""

from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import (
    PatternFill, Font, Alignment, Border, Side, numbers
)
from openpyxl.utils import get_column_letter
from openpyxl.formatting.rule import ColorScaleRule

from assumptions import HistoricalData, ModelConfig, ScenarioAssumptions
from dcf import run_dcf, sensitivity_table, ValuationResult

OUTPUT_DIR = Path(__file__).parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

# IB blue palette
IB_BLUE     = PatternFill("solid", fgColor="1F4E79")
IB_BLUE_MID = PatternFill("solid", fgColor="2E75B6")
ALT_ROW     = PatternFill("solid", fgColor="EFF3F8")
POS_FILL    = PatternFill("solid", fgColor="C6EFCE")
NEG_FILL    = PatternFill("solid", fgColor="FFC7CE")
NEUTRAL     = PatternFill("solid", fgColor="F2F2F2")

HEADER_FONT = Font(bold=True, color="FFFFFF", name="Calibri", size=10)
BOLD_FONT   = Font(bold=True, name="Calibri", size=10)
BODY_FONT   = Font(name="Calibri", size=10)
THIN        = Border(
    bottom=Side(style="thin", color="D9D9D9"),
    right=Side(style="thin", color="D9D9D9"),
)

NUM_FMT = "#,##0.0"
PCT_FMT = '0.0"%"'
DLR_FMT = '"$"#,##0.00'


def col_width(ws):
    for col in ws.columns:
        max_l = max((len(str(c.value or "")) for c in col), default=8)
        ws.column_dimensions[get_column_letter(col[0].column)].width = min(max_l + 4, 28)


def hdr(ws, row, col, val):
    c = ws.cell(row=row, column=col, value=val)
    c.fill = IB_BLUE; c.font = HEADER_FONT
    c.alignment = Alignment(horizontal="center", vertical="center")
    c.border = THIN
    return c


def body(ws, row, col, val, fmt=None, alt=False, pos_neg=False):
    c = ws.cell(row=row, column=col, value=val)
    c.font = BODY_FONT
    c.border = THIN
    if fmt:
        c.number_format = fmt
    if alt:
        c.fill = ALT_ROW
    if pos_neg and isinstance(val, (int, float)):
        c.fill = POS_FILL if val >= 0 else NEG_FILL
    return c


# ── Sheet 1: Valuation Summary ────────────────────────────────────────────
def write_summary(wb: Workbook, results: list[ValuationResult],
                  current_price: float, company_name: str):
    ws = wb.active
    ws.title = "Valuation Summary"
    ws.row_dimensions[1].height = 28

    ws["A1"] = f"{company_name} — DCF Valuation Summary"
    ws["A1"].font = Font(bold=True, size=13, color="1F4E79", name="Calibri")
    ws.merge_cells("A1:E1")

    ws["A2"] = f"Current Price: ${current_price:.2f}"
    ws["A2"].font = Font(italic=True, size=10, color="595959", name="Calibri")

    headers = ["Metric", "Bear", "Base", "Bull", ""]
    for col, h in enumerate(headers, 1):
        hdr(ws, 4, col, h)

    metrics = [
        ("Enterprise Value ($M)",
         [r.enterprise_value for r in results], NUM_FMT, False),
        ("Equity Value ($M)",
         [r.equity_value for r in results], NUM_FMT, False),
        ("Intrinsic Value / Share",
         [r.intrinsic_value_per_share for r in results], DLR_FMT, False),
        ("Upside / (Downside) %",
         [r.upside_pct for r in results], PCT_FMT, True),
        ("PV of FCFs ($M)",
         [sum(p.pv_fcf for p in r.fcf_projections) for r in results], NUM_FMT, False),
        ("PV of Terminal Value ($M)",
         [r.pv_terminal_value for r in results], NUM_FMT, False),
    ]

    for i, (label, vals, fmt, pn) in enumerate(metrics, start=5):
        alt = i % 2 == 0
        body(ws, i, 1, label, alt=alt)
        ws.cell(i, 1).font = BOLD_FONT
        for col, v in enumerate(vals, start=2):
            body(ws, i, col, v, fmt=fmt, alt=alt, pos_neg=pn)

    col_width(ws)


# ── Sheet 2: FCF Schedule ─────────────────────────────────────────────────
def write_fcf_schedule(wb: Workbook, result: ValuationResult):
    ws = wb.create_sheet("FCF Schedule (Base)")

    ws["A1"] = "Projected Free Cash Flow Schedule — Base Case ($M)"
    ws["A1"].font = Font(bold=True, size=12, color="1F4E79", name="Calibri")
    ws.merge_cells(f"A1:{get_column_letter(len(result.fcf_projections) + 1)}1")

    row_labels = [
        "Revenue", "EBITDA", "EBIT", "NOPAT",
        "D&A", "Capex", "NWC Change",
        "Free Cash Flow", "Discount Factor", "PV of FCF",
    ]
    field_map = [
        "revenue", "ebitda", "ebit", "nopat",
        "da", "capex", "nwc_change",
        "free_cash_flow", "discount_factor", "pv_fcf",
    ]

    # header row
    hdr(ws, 3, 1, "($M)")
    for i, p in enumerate(result.fcf_projections, start=2):
        hdr(ws, 3, i, f"Year {p.year}")

    for r_idx, (label, field) in enumerate(zip(row_labels, field_map), start=4):
        alt = r_idx % 2 == 0
        body(ws, r_idx, 1, label, alt=alt)
        ws.cell(r_idx, 1).font = BOLD_FONT
        for c_idx, p in enumerate(result.fcf_projections, start=2):
            val = getattr(p, field)
            fmt = "0.0000" if field == "discount_factor" else NUM_FMT
            body(ws, r_idx, c_idx, val, fmt=fmt, alt=alt)

    col_width(ws)


# ── Sheet 3: Sensitivity Table ────────────────────────────────────────────
def write_sensitivity(wb: Workbook, sens: dict):
    ws = wb.create_sheet("Sensitivity Analysis")

    ws["A1"] = "Sensitivity: Intrinsic Value per Share vs WACC and Terminal Growth Rate"
    ws["A1"].font = Font(bold=True, size=12, color="1F4E79", name="Calibri")
    ws.merge_cells("A1:G1")

    wacc_list = sorted(sens.keys())
    growth_list = sorted(next(iter(sens.values())).keys())

    hdr(ws, 3, 1, "WACC \\ TGR")
    for col, g in enumerate(growth_list, start=2):
        hdr(ws, 3, col, f"{g:.1%}")

    for r_idx, wacc in enumerate(wacc_list, start=4):
        body(ws, r_idx, 1, f"{wacc:.1%}")
        ws.cell(r_idx, 1).font = BOLD_FONT
        for c_idx, g in enumerate(growth_list, start=2):
            val = sens[wacc].get(g)
            c = body(ws, r_idx, c_idx, val, fmt=DLR_FMT)
            if val is None:
                c.value = "N/A"

    # color scale from red (low) to green (high)
    last_col = get_column_letter(len(growth_list) + 1)
    last_row = 3 + len(wacc_list)
    ws.conditional_formatting.add(
        f"B4:{last_col}{last_row}",
        ColorScaleRule(start_type="min", start_color="FFC7CE",
                       mid_type="percentile", mid_value=50, mid_color="FFEB9C",
                       end_type="max", end_color="C6EFCE"),
    )
    col_width(ws)


# ── Sheet 4: Scenario Comparison ─────────────────────────────────────────
def write_scenarios(wb: Workbook, results: list[ValuationResult]):
    ws = wb.create_sheet("Scenario Comparison")

    ws["A1"] = "Scenario Comparison — Key Assumptions and Outputs"
    ws["A1"].font = Font(bold=True, size=12, color="1F4E79", name="Calibri")
    ws.merge_cells("A1:D1")

    headers = ["Metric", "Bear", "Base", "Bull"]
    for col, h in enumerate(headers, 1):
        hdr(ws, 3, col, h)

    rows = [
        ("--- Assumptions ---", ["", "", ""], None, False),
        ("Revenue Growth (Yr1)",
         [f"{r.fcf_projections[0].revenue / 2400 - 1:.1%}" for r in results],
         None, False),
        ("EBITDA Margin",
         ["18.0%", "21.0%", "24.0%"], None, False),
        ("WACC", ["12.0%", "10.0%", "9.0%"], None, False),
        ("Terminal Growth Rate", ["2.0%", "2.5%", "3.0%"], None, False),
        ("--- Outputs ---", ["", "", ""], None, False),
        ("Intrinsic Value / Share",
         [r.intrinsic_value_per_share for r in results], DLR_FMT, False),
        ("Upside / (Downside) %",
         [r.upside_pct for r in results], PCT_FMT, True),
        ("Enterprise Value ($M)",
         [r.enterprise_value for r in results], NUM_FMT, False),
    ]

    for i, (label, vals, fmt, pn) in enumerate(rows, start=4):
        alt = i % 2 == 0
        body(ws, i, 1, label, alt=alt)
        ws.cell(i, 1).font = BOLD_FONT if "---" not in label else Font(
            bold=True, italic=True, name="Calibri", color="1F4E79", size=10)
        for col, v in enumerate(vals, start=2):
            body(ws, i, col, v, fmt=fmt if isinstance(v, float) else None,
                 alt=alt, pos_neg=pn)

    col_width(ws)


def build_excel(hist: HistoricalData, config: ModelConfig):
    results = []
    # bear first so column order is bear/base/bull
    scenario_order = ["Bear", "Base", "Bull"]
    scenario_map = {s.name: s for s in config.scenarios}
    for name in scenario_order:
        if name in scenario_map:
            results.append(run_dcf(
                hist, scenario_map[name],
                config.projection_years, config.current_price,
            ))

    base = scenario_map.get("Base", config.scenarios[0])
    sens = sensitivity_table(hist, base, config.projection_years, config.current_price)

    wb = Workbook()
    write_summary(wb, results, config.current_price, config.company_name)
    base_result = next(r for r in results if r.scenario_name == "Base")
    write_fcf_schedule(wb, base_result)
    write_sensitivity(wb, sens)
    write_scenarios(wb, results)

    out = OUTPUT_DIR / f"{config.ticker}_DCF_Valuation.xlsx"
    wb.save(str(out))
    print(f"valuation written to {out}")
    return results, sens
