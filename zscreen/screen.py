"""The company list behind the results page: one short row per company, to sort and filter on.

Rows keep the order they arrive in. The SEC's ticker list runs from the largest company to the
smallest by market value, so a row's position stands for size without converting any currency.
A figure that would mislead in a ranking is left out rather than ranked: a bank's EBITDA and
ratios, and anything from accounts that are out of date.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from .peers import STALE_AFTER

# Column order of each row in the file: rows are plain lists, to keep it small.
FIELDS = ["tickers", "name", "cik", "industry", "verdict", "level", "year", "currency", "revenue",
          "ebitda", "ebitda_margin", "debt_to_ebitda", "interest_cover", "current_ratio", "note"]

# Results-page column -> metric key in the profile.
_RATIOS = {"ebitda_margin": "ebitda_margin", "debt_to_ebitda": "debt_to_ebitda",
           "interest_cover": "ebit_interest", "current_ratio": "current_ratio"}

REIT_INDUSTRY = "Real estate investment trusts"
FINANCIAL_INDUSTRY = "Banks, insurers and other financials"
OTHER_INDUSTRY = "Other"


def _industry(p: dict[str, Any]) -> str:
    if p.get("financial_company"):
        return FINANCIAL_INDUSTRY
    if p.get("reit"):
        return REIT_INDUSTRY
    groups = {g["level"]: g["label"] for g in p.get("peer_groups") or []}
    return groups.get("major group") or groups.get("division") or OTHER_INDUSTRY


def _short(v: float | None) -> float | int | None:
    """Five significant figures: plenty to rank and display, and a smaller file."""
    if v is None:
        return None
    r = float(f"{v:.5g}")
    return int(r) if r.is_integer() else r


def screen_row(p: dict[str, Any], tickers: list[str], name: str, as_of: date) -> dict[str, Any]:
    """One company's row. `note` says why figures are missing: not_covered, financial or old."""
    row: dict[str, Any] = dict.fromkeys(FIELDS)
    row.update(tickers=tickers, name=name, cik=p["cik"], industry=_industry(p), note="")
    if p.get("status") == "not_covered" or not p.get("years"):
        row.update(industry=OTHER_INDUSTRY, note="not_covered")
        return row
    latest = p["years"][-1]
    row.update(year=latest["fiscal_year"], currency=p.get("currency") or "USD")
    # Demo companies are made up, so their accounts never go out of date.
    if not p.get("demo") and latest["period_end"] < (as_of - STALE_AFTER).isoformat():
        row["note"] = "old"
        return row
    values = latest.get("values") or {}
    row["revenue"] = _short(values.get("sales"))
    if p.get("financial_company"):
        row["note"] = "financial"
        return row
    row["ebitda"] = _short(values.get("ebitda"))
    by_key = {m["key"]: m["value"] for m in p.get("metrics", [])}
    row.update({column: _short(by_key.get(key)) for column, key in _RATIOS.items()})
    summary, risk = p.get("summary") or {}, (p.get("snapshot") or {}).get("risk_profile") or {}
    row.update(verdict=(summary.get("rating") if summary.get("verdict") else None), level=risk.get("level"))
    return row


def to_json(rows: list[dict[str, Any]], as_of: date) -> dict[str, Any]:
    """The file: column names once, industries as an index into a sorted list."""
    industries = sorted({r["industry"] for r in rows})
    at = {name: i for i, name in enumerate(industries)}
    return {"as_of": as_of.isoformat(), "fields": FIELDS, "industries": industries,
            "rows": [[at[r[f]] if f == "industry" else r[f] for f in FIELDS] for r in rows]}
