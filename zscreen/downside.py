"""The downside case: debt and interest cover if operating profit falls.

Interviewers test the downside: "what happens to this credit if profit drops?". This recalculates
the two ratios that answer it, from the latest year's figures only, for operating profit (EBIT)
falling 10%, 20% and 30%. Debt, interest and depreciation stay as they are. No interest-rate
scenario: filings don't reliably say how much debt is floating-rate.

The ratios and ratings come from the same rules as the rest of the profile (metrics + verdicts),
so a scenario is rated exactly as a real year with those figures would be.
"""

from __future__ import annotations

from typing import Any

from .metrics import METRICS
from .verdicts import NA, WEAK, fmt, rate

FALLS = (0.0, 0.10, 0.20, 0.30)
ROWS = (("debt_to_ebitda", "Debt / EBITDA"), ("ebit_interest", "Interest cover"))
_BY_KEY = {m.key: m for m in METRICS}


def _scenario(values: dict[str, float], pct: int) -> dict[str, float]:
    """Values with operating profit down pct% (whole percents keep the boundaries exact)."""
    return {**values, "ebit": values["ebit"] * (100 - pct) / 100}


def _cell(key: str, values: dict[str, float]) -> dict[str, Any]:
    m = _BY_KEY[key]
    mv = m.fn(values, None)
    return {"value": mv.value, "display": fmt(m, mv.value) if mv.value is not None else "n/a",
            "rating": rate(m, mv), "note": mv.note}


def _first_fall(values: dict[str, float], test) -> int | None:
    """The smallest whole-percent fall (1-100) at which test(scenario values) holds, or None."""
    for pct in range(1, 101):
        if test(_scenario(values, pct)):
            return pct
    return None


def build(profile: dict[str, Any]) -> dict[str, Any] | None:
    """The downside table for the latest year, or None when it can't be worked out (financial
    companies, no operating profit figure, neither ratio measurable)."""
    if profile.get("financial_company") or not profile.get("years"):
        return None
    latest = profile["years"][-1]
    values = {k: v for k, v in (latest.get("values") or {}).items() if v is not None}
    ebit, interest = values.get("ebit"), values.get("interest_expense")
    if ebit is None:
        return None
    year = latest["fiscal_year"]
    base = {"year": year, "period_end": latest["period_end"], "ebit": ebit, "falls": list(FALLS)}
    if ebit <= 0:
        return {**base, "rows": [], "lines": [f"{year} was already an operating loss: there is no profit to cut."]}

    rows = []
    for key, label in ROWS:
        cells = [_cell(key, _scenario(values, round(f * 100))) for f in FALLS]
        if all(c["rating"] == NA for c in cells):
            continue
        rows.append({"key": key, "label": label, "cells": cells,
                     "thresholds": {"strong": _BY_KEY[key].strong, "weak": _BY_KEY[key].weak}})
    if not rows:
        return None

    lines = []
    if interest:
        uncovered = _first_fall(values, lambda v: v["ebit"] < interest)
        if ebit < interest:
            lines.append(f"Operating profit already falls short of the {year} interest bill.")
        elif uncovered == 1:
            lines.append(f"Operating profit only just covers the {year} interest bill: a 1% fall would leave it short.")
        elif uncovered is not None:
            lines.append(f"Operating profit could fall {uncovered - 1}% before it stops covering the "
                         f"{year} interest bill.")
    # The first ratio to turn weak, if any does before profit is wiped out.
    turns = []
    for key, label in ROWS:
        m = _BY_KEY[key]
        if _cell(key, values)["rating"] in (WEAK, NA):
            continue
        weak_at = _first_fall(values, lambda v, m=m: rate(m, m.fn(v, None)) == WEAK)
        if weak_at is not None and weak_at < 100:
            turns.append((weak_at, label))
    if turns:
        pct, label = min(turns)
        lines.append(f"{label} turns weak once operating profit falls {pct}%.")
    if one_off := profile.get("one_offs"):
        lines.append(f"The {year} profit used here {one_off['has']} {one_off['what']}.")
    return {**base, "rows": rows, "lines": lines}
