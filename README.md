<p align="center">
  <img src="assets/header.svg" alt="dcf-valuation-model" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11-2563EB?style=flat-square&logo=python&logoColor=white" alt="python"/>
  <img src="https://img.shields.io/badge/model-DCF%20%7C%20WACC%20%7C%20Gordon%20Growth-60a5fa?style=flat-square" alt="model"/>
  <img src="https://img.shields.io/badge/tests-13%20passing-2dd4a7?style=flat-square" alt="tests"/>
  <img src="https://img.shields.io/badge/license-MIT-94a3b8?style=flat-square" alt="license"/>
</p>

---

## Why

At Morgan Stanley and Goldman I built DCF models constantly, but always in Excel with hardcoded assumptions scattered across cells. Changing one input meant hunting down every formula that referenced it. Scenarios were copy-pasted sheets. Sensitivity tables were manual.

I wanted to rebuild the same model in Python: all assumptions in one place, scenarios as config, sensitivity analysis as a loop instead of a 25-tab spreadsheet. The output is still Excel because that's what finance teams actually use, but the source of truth is code.

---

## What it produces

| Output | Description |
|---|---|
| Valuation summary | Intrinsic value per share and upside/downside across all three scenarios |
| FCF schedule | Year-by-year projected free cash flow, discounted to PV |
| Sensitivity table | WACC x terminal growth rate grid with color-scale heatmap |
| Scenario comparison | Bull, base, and bear assumptions and outputs side by side |

All four sheets land in a single formatted Excel workbook.

---

## Quick start

```bash
pip install -r requirements.txt
python run.py
```

Output lands in `output/ACME_DCF_Valuation.xlsx`. The sample models a fictional software company at ~$2.4B revenue. To run it on a real company, edit the inputs in `assumptions.py`.

Tests:

```bash
pytest
```

---

## How it works

Three stages. First, `project_fcf()` builds a year-by-year FCF schedule from
revenue growth, EBITDA margin, capex, and NWC assumptions:

```
FCF = NOPAT + D&A - Capex - NWC change
    = (EBIT × (1 - tax rate)) + D&A - Capex - NWC change
```

Second, terminal value via Gordon Growth:

```
TV = FCF_final × (1 + g) / (WACC - g)
```

Third, equity value per share:

```
Equity Value = PV of FCFs + PV of Terminal Value - Net Debt
IV per Share = Equity Value / Shares Outstanding
```

The sensitivity table runs the full DCF across a 5x5 grid of WACC and terminal
growth rate combinations, which is the output that actually gets interrogated in
an IB review.

---

## Challenges

**The Gordon Growth denominator silently produces nonsense.** If WACC is equal to or less than the terminal growth rate, the formula produces a negative or infinite terminal value. An Excel model just shows `#DIV/0!`. The Python version raises explicitly with a meaningful message so the assumption error is obvious rather than hidden in a downstream calculation.

**Scenarios in Excel are copy-pasted sheets that drift.** The classic problem: three scenario tabs, someone updates the formula in one, forgets the others, and the bear case is now running on stale logic. Here all three scenarios run through identical functions with different inputs. The only thing that changes per scenario is the assumptions dataclass.

**Sensitivity table ordering matters for the heatmap.** OpenPyXL's color scale conditional format applies to the cell range as written, not sorted by value. Getting low WACC in the top rows and high WACC in the bottom rows (so the color gradient reads intuitively) required sorting the WACC keys explicitly before writing. A small thing that took longer than it should have.

---

## Stack

Python, NumPy, Pandas, OpenPyXL, pytest
