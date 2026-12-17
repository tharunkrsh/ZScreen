"""Pull the Altman inputs out of an EDGAR companyfacts document.

Two problems this module solves:

1. Companies tag the same line item differently, so each field has an ordered
   list of XBRL tags to try, plus a calculated fallback where one makes sense.
   The tag actually used is recorded for every field.
2. A 10-K contains comparatives for earlier years, and figures get restated in
   later filings. We pick one fiscal year end (the latest 10-K filed on or
   before the as-of date) and, for each field, the latest value filed for that
   period on or before the as-of date. Flow items (EBIT, sales) must cover a
   full year; quarterly durations inside a 10-K are ignored.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

ANNUAL_FORMS = {"10-K", "10-K/A", "10-KT", "10-KT/A"}
FULL_YEAR_DAYS = range(350, 381)

# Ordered tag preferences per field (us-gaap taxonomy).
INSTANT_TAGS: dict[str, list[str]] = {
    "current_assets": ["AssetsCurrent"],
    "current_liabilities": ["LiabilitiesCurrent"],
    "total_assets": ["Assets"],
    "total_liabilities": ["Liabilities"],
    "retained_earnings": ["RetainedEarningsAccumulatedDeficit"],
    "book_equity": [
        "StockholdersEquity",
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    ],
}
DURATION_TAGS: dict[str, list[str]] = {
    "ebit": ["OperatingIncomeLoss"],
    "sales": [
        "Revenues",
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "SalesRevenueNet",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
    ],
}
# Used only by fallbacks.
TOTAL_EQUITY_TAGS = [
    "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    "StockholdersEquity",
]
PRETAX_TAGS = [
    "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
    "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
]
INTEREST_TAGS = ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt"]

REQUIRED = [
    "current_assets",
    "current_liabilities",
    "total_assets",
    "total_liabilities",
    "retained_earnings",
    "ebit",
    "sales",
    "book_equity",
]


@dataclass
class Extraction:
    cik: int
    name: str
    period_end: date | None = None
    accession: str | None = None
    filed: date | None = None
    values: dict[str, float] = field(default_factory=dict)
    sources: dict[str, str] = field(default_factory=dict)  # field -> tag or formula
    shares_outstanding: float | None = None
    public_float: float | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def missing(self) -> list[str]:
        return [f for f in REQUIRED if f not in self.values]


def _d(s: str) -> date:
    return date.fromisoformat(s)


def _facts(doc: dict[str, Any], taxonomy: str, tag: str, unit: str) -> list[dict[str, Any]]:
    try:
        return doc["facts"][taxonomy][tag]["units"][unit]
    except KeyError:
        return []


def _annual_known_by(facts: list[dict[str, Any]], as_of: date) -> list[dict[str, Any]]:
    return [f for f in facts if f.get("form") in ANNUAL_FORMS and _d(f["filed"]) <= as_of]


def _pick(facts: list[dict[str, Any]], period_end: date, duration: bool, as_of: date) -> float | None:
    """Latest-filed annual value for exactly this period, known by as_of."""
    hits = []
    for f in _annual_known_by(facts, as_of):
        if _d(f["end"]) != period_end:
            continue
        if duration:
            if "start" not in f:
                continue
            if (_d(f["end"]) - _d(f["start"])).days not in FULL_YEAR_DAYS:
                continue
        elif "start" in f:
            continue
        hits.append(f)
    if not hits:
        return None
    return float(max(hits, key=lambda f: f["filed"])["val"])


def find_period(doc: dict[str, Any], as_of: date) -> tuple[date, str, date] | None:
    """Fiscal year end of the latest 10-K filed on or before as_of.

    Returns (period_end, accession, filed). Uses Assets because every balance
    sheet has it; within one filing, the latest 'end' is the current year (the
    others are comparatives).
    """
    assets = _annual_known_by(_facts(doc, "us-gaap", "Assets", "USD"), as_of)
    originals = [f for f in assets if f["form"] in ("10-K", "10-KT")] or assets
    if not originals:
        return None
    latest_filed = max(f["filed"] for f in originals)
    in_filing = [f for f in originals if f["filed"] == latest_filed]
    best = max(in_filing, key=lambda f: f["end"])
    return _d(best["end"]), best.get("accn", ""), _d(latest_filed)


def extract(doc: dict[str, Any], as_of: date | None = None) -> Extraction:
    as_of = as_of or date.today()
    ex = Extraction(cik=int(doc.get("cik", 0)), name=doc.get("entityName", ""))
    period = find_period(doc, as_of)
    if period is None:
        ex.notes.append(f"no 10-K balance sheet filed on or before {as_of}")
        return ex
    ex.period_end, ex.accession, ex.filed = period
    pe = ex.period_end

    def first(tags: list[str], duration: bool) -> tuple[float, str] | None:
        for tag in tags:
            v = _pick(_facts(doc, "us-gaap", tag, "USD"), pe, duration, as_of)
            if v is not None:
                return v, tag
        return None

    for name, tags in INSTANT_TAGS.items():
        hit = first(tags, duration=False)
        if hit:
            ex.values[name], ex.sources[name] = hit
    for name, tags in DURATION_TAGS.items():
        hit = first(tags, duration=True)
        if hit:
            ex.values[name], ex.sources[name] = hit

    # Fallback: total liabilities = (liabilities + equity) - total equity.
    if "total_liabilities" not in ex.values:
        le = first(["LiabilitiesAndStockholdersEquity"], duration=False)
        eq = first(TOTAL_EQUITY_TAGS, duration=False)
        if le and eq:
            ex.values["total_liabilities"] = le[0] - eq[0]
            ex.sources["total_liabilities"] = f"LiabilitiesAndStockholdersEquity - {eq[1]}"

    # Fallback: EBIT = pre-tax income + interest expense.
    if "ebit" not in ex.values:
        pt = first(PRETAX_TAGS, duration=True)
        if pt:
            ie = first(INTEREST_TAGS, duration=True)
            ex.values["ebit"] = pt[0] + (ie[0] if ie else 0.0)
            ex.sources["ebit"] = f"{pt[1]} + {ie[1] if ie else '0 (no interest tag)'}"
            if not ie:
                ex.notes.append("EBIT from pre-tax income with no interest expense found")

    ex.shares_outstanding = _shares(doc, ex, as_of)
    ex.public_float = _public_float(doc, ex, as_of)
    for f in ex.missing:
        ex.notes.append(f"missing {f}")
    return ex


def _cover_value(doc: dict[str, Any], tag: str, unit: str, ex: Extraction, as_of: date) -> float | None:
    """dei cover-page items are dated near the filing date, not the period end,
    so match on the accession number, falling back to the nearest annual filing."""
    facts = _annual_known_by(_facts(doc, "dei", tag, unit), as_of)
    same = [f for f in facts if f.get("accn") == ex.accession]
    if same:
        last_end = max(f["end"] for f in same)
        vals = {float(f["val"]) for f in same if f["end"] == last_end}
        if len(vals) > 1 and tag == "EntityCommonStockSharesOutstanding":
            # Multi-class companies report one count per class on the cover.
            ex.notes.append(f"{len(vals)} share classes summed; check against the 10-K cover")
            return sum(vals)
        return max(vals)
    after = [f for f in facts if ex.period_end and _d(f["end"]) >= ex.period_end]
    if after:
        return float(min(after, key=lambda f: f["end"])["val"])
    return None


def _shares(doc: dict[str, Any], ex: Extraction, as_of: date) -> float | None:
    v = _cover_value(doc, "EntityCommonStockSharesOutstanding", "shares", ex, as_of)
    if v is not None:
        return v
    v = _pick(_facts(doc, "us-gaap", "CommonStockSharesOutstanding", "shares"), ex.period_end, False, as_of)
    if v is not None:
        ex.notes.append("shares from balance sheet (CommonStockSharesOutstanding)")
    return v


def _public_float(doc: dict[str, Any], ex: Extraction, as_of: date) -> float | None:
    return _cover_value(doc, "EntityPublicFloat", "USD", ex, as_of)
