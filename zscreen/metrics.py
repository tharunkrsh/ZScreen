"""Core credit ratios from one fiscal year's figures.

Pure functions: no I/O. Each metric returns a MetricValue with the number (or
None) and, when it is None or needs a caveat, a short note saying why. The
formula and the input fields are declared once in METRICS so the UI can show
exactly how each number was worked out.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

Values = dict[str, float]


@dataclass(frozen=True)
class MetricValue:
    value: float | None
    note: str = ""
    # Set when the number itself can't be computed but the reading is clear
    # (e.g. negative EBITDA with debt outstanding is plainly weak).
    forced_rating: str | None = None


@dataclass(frozen=True)
class Metric:
    key: str
    label: str
    group: str
    unit: str  # "x" (multiple), "%" (fraction shown as percent)
    formula: str
    inputs: tuple[str, ...]
    higher_is_better: bool
    strong: float  # at or better than this -> strong
    weak: float  # worse than this -> weak
    fn: Callable[[Values, Values | None], MetricValue] = field(repr=False, compare=False)


# A figure ZScreen can't find is never described as zero: the company may report it by segment
# (Ford's finance arm) or under its own tag.
NO_DEBT_FIGURE = "total debt figure not found"

GROUPS = ["Leverage", "Coverage", "Liquidity", "Profitability", "Cash flow"]


def ebitda(v: Values) -> float | None:
    if "ebit" in v and "d_and_a" in v:
        return v["ebit"] + v["d_and_a"]
    return None


def fcf(v: Values) -> float | None:
    if "operating_cash_flow" in v and "capex" in v:
        return v["operating_cash_flow"] - v["capex"]
    return None


def liquid_assets(v: Values) -> float | None:
    if "cash" not in v:
        return None
    return v["cash"] + v.get("short_term_investments", 0.0)


def liquid_words(v: Values) -> str:
    """What liquid_assets counts for this company, in words."""
    return "cash and short-term investments" if v.get("short_term_investments") else "cash"


def _div(a: float | None, b: float | None, note_if_missing: str) -> MetricValue:
    if a is None or b is None:
        return MetricValue(None, note_if_missing)
    if b == 0:
        return MetricValue(None, "denominator is zero")
    return MetricValue(a / b)


# -- leverage -------------------------------------------------------------
def _debt_to_ebitda(v: Values, _p: Values | None) -> MetricValue:
    debt, e = v.get("total_debt"), ebitda(v)
    if debt is None:
        return MetricValue(None, NO_DEBT_FIGURE)
    if debt == 0:
        return MetricValue(0.0, "no debt")
    if e is None:
        return MetricValue(None, "EBITDA not available (no D&A tag)")
    if e <= 0:
        return MetricValue(None, "EBITDA is negative: debt can't be serviced from operations", "weak")
    return MetricValue(debt / e)


def _net_debt_to_ebitda(v: Values, _p: Values | None) -> MetricValue:
    debt, e, liq = v.get("total_debt"), ebitda(v), liquid_assets(v)
    if debt is None:
        return MetricValue(None, NO_DEBT_FIGURE)
    if liq is None:
        return MetricValue(None, "cash not tagged")
    if e is None:
        return MetricValue(None, "EBITDA not available (no D&A tag)")
    net = debt - liq
    if e <= 0:
        if net <= 0:
            return MetricValue(None, "EBITDA negative, but cash exceeds debt")
        return MetricValue(None, "EBITDA is negative with net debt outstanding", "weak")
    return MetricValue(net / e, "net cash position" if net < 0 else "")


def _debt_to_capital(v: Values, _p: Values | None) -> MetricValue:
    debt, eq = v.get("total_debt"), v.get("book_equity")
    if debt is None or eq is None:
        return MetricValue(None, NO_DEBT_FIGURE if debt is None else "equity not tagged")
    if debt == 0:
        return MetricValue(0.0, "no debt")
    if debt + eq <= 0:
        return MetricValue(None, "book equity is negative and larger than debt", "weak")
    note = "book equity is negative (often buybacks)" if eq < 0 else ""
    return MetricValue(debt / (debt + eq), note)


# -- coverage -------------------------------------------------------------
def _coverage(numerator: float | None, v: Values, what: str) -> MetricValue:
    ie = v.get("interest_expense")
    if numerator is None:
        return MetricValue(None, f"{what} not available")
    if ie is None or ie <= 0:
        if v.get("total_debt") == 0:
            return MetricValue(None, "no debt and no interest expense")
        return MetricValue(None, "interest expense figure not found")
    if numerator <= 0:
        return MetricValue(numerator / ie, f"{what} is negative: interest is not covered", "weak")
    return MetricValue(numerator / ie)


def _ebitda_interest(v: Values, _p: Values | None) -> MetricValue:
    return _coverage(ebitda(v), v, "EBITDA")


def _ebit_interest(v: Values, _p: Values | None) -> MetricValue:
    return _coverage(v.get("ebit"), v, "EBIT")


# -- liquidity ------------------------------------------------------------
def _current_ratio(v: Values, _p: Values | None) -> MetricValue:
    return _div(v.get("current_assets"), v.get("current_liabilities"), "current items not tagged")


def _quick_ratio(v: Values, _p: Values | None) -> MetricValue:
    ca, cl = v.get("current_assets"), v.get("current_liabilities")
    if ca is None or cl is None:
        return MetricValue(None, "current items not tagged")
    if cl == 0:
        return MetricValue(None, "denominator is zero")
    inv = v.get("inventory")
    if inv is None:
        # Could be a company with no stock, or one using another inventory tag:
        # show the number but don't rate it, as it may simply equal the current ratio.
        return MetricValue(ca / cl, "no inventory figure found, so not rated", "n/a")
    return MetricValue((ca - inv) / cl)


def _cash_to_st_debt(v: Values, _p: Values | None) -> MetricValue:
    liq, st = liquid_assets(v), v.get("debt_current")
    if liq is None:
        return MetricValue(None, "cash not tagged")
    if st is None and v.get("total_debt") != 0:
        return MetricValue(None, "no figure found for debt due within a year")
    if not st:
        return MetricValue(None, "no debt due within a year")
    return MetricValue(liq / st)


# -- profitability --------------------------------------------------------
def _ebitda_margin(v: Values, _p: Values | None) -> MetricValue:
    return _div(ebitda(v), v.get("sales"), "EBITDA not available (no D&A tag)")


def _operating_margin(v: Values, _p: Values | None) -> MetricValue:
    return _div(v.get("ebit"), v.get("sales"), "EBIT or sales not tagged")


def _roa(v: Values, _p: Values | None) -> MetricValue:
    return _div(v.get("net_income"), v.get("total_assets"), "net income not tagged")


def _revenue_growth(v: Values, prior: Values | None) -> MetricValue:
    if prior is None or "sales" not in prior:
        return MetricValue(None, "no prior year")
    if "sales" not in v:
        return MetricValue(None, "sales not tagged")
    if prior["sales"] <= 0:
        return MetricValue(None, "prior-year sales not positive")
    return MetricValue(v["sales"] / prior["sales"] - 1)


# -- cash flow ------------------------------------------------------------
def _fcf_to_debt(v: Values, _p: Values | None) -> MetricValue:
    f, debt = fcf(v), v.get("total_debt")
    if f is None:
        return MetricValue(None, "operating cash flow or capex not tagged")
    if debt is None:
        return MetricValue(None, NO_DEBT_FIGURE)
    if debt == 0:
        return MetricValue(None, "no debt")
    return MetricValue(f / debt)


def _fcf_margin(v: Values, _p: Values | None) -> MetricValue:
    return _div(fcf(v), v.get("sales"), "operating cash flow or capex not tagged")


METRICS: list[Metric] = [
    Metric("debt_to_ebitda", "Debt / EBITDA", "Leverage", "x",
           "Total debt / (EBIT + D&A)", ("total_debt", "ebit", "d_and_a"),
           False, 2.0, 4.0, _debt_to_ebitda),
    Metric("net_debt_to_ebitda", "Net debt / EBITDA", "Leverage", "x",
           "(Total debt - cash - short-term investments) / EBITDA",
           ("total_debt", "cash", "short_term_investments", "ebit", "d_and_a"),
           False, 1.5, 3.5, _net_debt_to_ebitda),
    Metric("debt_to_capital", "Debt / capital", "Leverage", "%",
           "Total debt / (total debt + book equity)", ("total_debt", "book_equity"),
           False, 0.40, 0.65, _debt_to_capital),
    Metric("ebitda_interest", "EBITDA / interest", "Coverage", "x",
           "EBITDA / interest expense", ("ebit", "d_and_a", "interest_expense"),
           True, 8.0, 3.0, _ebitda_interest),
    Metric("ebit_interest", "EBIT / interest", "Coverage", "x",
           "EBIT / interest expense", ("ebit", "interest_expense"),
           True, 6.0, 2.0, _ebit_interest),
    Metric("current_ratio", "Current ratio", "Liquidity", "x",
           "Current assets / current liabilities", ("current_assets", "current_liabilities"),
           True, 1.5, 1.0, _current_ratio),
    Metric("quick_ratio", "Quick ratio", "Liquidity", "x",
           "(Current assets - inventory) / current liabilities",
           ("current_assets", "inventory", "current_liabilities"),
           True, 1.0, 0.7, _quick_ratio),
    Metric("cash_to_st_debt", "Cash / short-term debt", "Liquidity", "x",
           "(Cash + short-term investments) / debt due within a year",
           ("cash", "short_term_investments", "debt_current"),
           True, 1.5, 0.75, _cash_to_st_debt),
    Metric("ebitda_margin", "EBITDA margin", "Profitability", "%",
           "EBITDA / sales", ("ebit", "d_and_a", "sales"),
           True, 0.20, 0.08, _ebitda_margin),
    Metric("operating_margin", "Operating margin", "Profitability", "%",
           "EBIT / sales", ("ebit", "sales"),
           True, 0.12, 0.04, _operating_margin),
    Metric("roa", "Return on assets", "Profitability", "%",
           "Net income / total assets", ("net_income", "total_assets"),
           True, 0.06, 0.02, _roa),
    Metric("revenue_growth", "Revenue growth", "Profitability", "%",
           "Sales / prior-year sales - 1", ("sales",),
           True, 0.05, -0.03, _revenue_growth),
    Metric("fcf_to_debt", "FCF / debt", "Cash flow", "%",
           "(Operating cash flow - capex) / total debt",
           ("operating_cash_flow", "capex", "total_debt"),
           True, 0.25, 0.10, _fcf_to_debt),
    Metric("fcf_margin", "FCF margin", "Cash flow", "%",
           "(Operating cash flow - capex) / sales", ("operating_cash_flow", "capex", "sales"),
           True, 0.08, 0.02, _fcf_margin),
]
BY_KEY = {m.key: m for m in METRICS}


def compute(v: Values, prior: Values | None = None) -> dict[str, MetricValue]:
    return {m.key: m.fn(v, prior) for m in METRICS}


def derived(v: Values) -> dict[str, float]:
    """Intermediate figures worth showing in the financials table."""
    out: dict[str, float] = {}
    if (e := ebitda(v)) is not None:
        out["ebitda"] = e
    if (f := fcf(v)) is not None:
        out["fcf"] = f
    if v.get("total_debt") is not None and (liq := liquid_assets(v)) is not None:
        out["net_debt"] = v["total_debt"] - liq
    return out
