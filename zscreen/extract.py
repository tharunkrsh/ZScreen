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

# Optional credit-analysis fields. Missing ones never block the Altman score;
# the metrics that need them are shown as n/a with the reason.
OPTIONAL_INSTANT_TAGS: dict[str, list[str]] = {
    "cash": [
        "CashAndCashEquivalentsAtCarryingValue",
        "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
        "Cash",
    ],
    "short_term_investments": [
        "ShortTermInvestments",
        "MarketableSecuritiesCurrent",
        "AvailableForSaleSecuritiesDebtSecuritiesCurrent",
    ],
    "receivables": ["AccountsReceivableNetCurrent", "ReceivablesNetCurrent"],
    "inventory": ["InventoryNet"],
}
OPTIONAL_DURATION_TAGS: dict[str, list[str]] = {
    "interest_expense": INTEREST_TAGS,
    "d_and_a": [
        "DepreciationDepletionAndAmortization",
        "DepreciationAndAmortization",
        "DepreciationAmortizationAndAccretionNet",
    ],
    "net_income": ["NetIncomeLoss", "ProfitLoss"],
    "operating_cash_flow": [
        "NetCashProvidedByUsedInOperatingActivities",
        "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
    ],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"],
    "gross_profit": ["GrossProfit"],
}
# Debt is assembled from parts; see _debt().
DEBT_CURRENT_TOTAL_TAGS = ["DebtCurrent"]
CURRENT_LTD_TAGS = ["LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent"]
SHORT_BORROWING_TAGS = ["ShortTermBorrowings", "CommercialPaper"]
NONCURRENT_DEBT_TAGS = ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations"]
TOTAL_LTD_TAGS = ["LongTermDebt"]  # includes the current portion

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


def find_periods(doc: dict[str, Any], as_of: date) -> list[tuple[date, str, date]]:
    """Every fiscal year end with its own 10-K filed on or before as_of, newest first.

    Returns (period_end, accession, filed) tuples. Uses Assets because every
    balance sheet has it; within one filing, the latest 'end' is the current
    year (the others are comparatives). If a year was covered by more than one
    original 10-K (rare), the later filing wins.
    """
    assets = _annual_known_by(_facts(doc, "us-gaap", "Assets", "USD"), as_of)
    originals = [f for f in assets if f["form"] in ("10-K", "10-KT")] or assets
    by_filing: dict[tuple[str, str], dict[str, Any]] = {}
    for f in originals:
        key = (f.get("accn", ""), f["filed"])
        if key not in by_filing or f["end"] > by_filing[key]["end"]:
            by_filing[key] = f
    by_end: dict[str, tuple[date, str, date]] = {}
    for (accn, filed), f in by_filing.items():
        cur = by_end.get(f["end"])
        if cur is None or _d(filed) > cur[2]:
            by_end[f["end"]] = (_d(f["end"]), accn, _d(filed))
    return sorted(by_end.values(), key=lambda p: p[0], reverse=True)


def find_period(doc: dict[str, Any], as_of: date) -> tuple[date, str, date] | None:
    """Fiscal year end of the latest 10-K filed on or before as_of."""
    assets = _annual_known_by(_facts(doc, "us-gaap", "Assets", "USD"), as_of)
    originals = [f for f in assets if f["form"] in ("10-K", "10-KT")] or assets
    if not originals:
        return None
    latest_filed = max(f["filed"] for f in originals)
    in_filing = [f for f in originals if f["filed"] == latest_filed]
    best = max(in_filing, key=lambda f: f["end"])
    return _d(best["end"]), best.get("accn", ""), _d(latest_filed)


def extract(doc: dict[str, Any], as_of: date | None = None) -> Extraction:
    """Altman inputs (plus optional credit fields) for the latest 10-K known by as_of."""
    as_of = as_of or date.today()
    period = find_period(doc, as_of)
    if period is None:
        ex = Extraction(cik=int(doc.get("cik", 0)), name=doc.get("entityName", ""))
        ex.notes.append(f"no 10-K balance sheet filed on or before {as_of}")
        return ex
    return extract_period(doc, period, as_of)


def extract_history(doc: dict[str, Any], as_of: date | None = None, years: int = 10) -> list[Extraction]:
    """One Extraction per fiscal year (up to `years`), oldest first.

    Each year uses the latest value filed for that period by as_of, so
    restatements in later 10-Ks replace the originally reported figures.
    """
    as_of = as_of or date.today()
    periods = find_periods(doc, as_of)[:years]
    return [extract_period(doc, p, as_of) for p in reversed(periods)]


def extract_period(doc: dict[str, Any], period: tuple[date, str, date], as_of: date) -> Extraction:
    ex = Extraction(cik=int(doc.get("cik", 0)), name=doc.get("entityName", ""))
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
    for name, tags in OPTIONAL_INSTANT_TAGS.items():
        hit = first(tags, duration=False)
        if hit:
            ex.values[name], ex.sources[name] = hit
    for name, tags in OPTIONAL_DURATION_TAGS.items():
        hit = first(tags, duration=True)
        if hit:
            ex.values[name], ex.sources[name] = hit
    _debt(ex, first)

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


def _debt(ex: Extraction, first) -> None:
    """Total debt and its current part, assembled from whichever tags were filed.

    Companies split debt across several tags, and some tag only a total, so:
    - current debt: DebtCurrent, else current portion of long-term debt plus
      short-term borrowings / commercial paper;
    - non-current debt: LongTermDebtNoncurrent (or the capital-lease variant);
    - if no non-current tag, LongTermDebt (which includes the current portion)
      plus short-term borrowings.
    Operating lease liabilities are not counted as debt.
    No debt tag at all leaves total_debt missing (the company may have none).
    """
    cur_total = first(DEBT_CURRENT_TOTAL_TAGS, duration=False)
    cur_ltd = first(CURRENT_LTD_TAGS, duration=False)
    short = first(SHORT_BORROWING_TAGS, duration=False)
    if cur_total:
        cur, cur_src = cur_total
    elif cur_ltd or short:
        parts = [p for p in (cur_ltd, short) if p]
        cur, cur_src = sum(p[0] for p in parts), " + ".join(p[1] for p in parts)
    else:
        cur, cur_src = None, ""

    noncur = first(NONCURRENT_DEBT_TAGS, duration=False)
    total_ltd = first(TOTAL_LTD_TAGS, duration=False)
    if noncur:
        total = noncur[0] + (cur or 0.0)
        total_src = noncur[1] + (f" + ({cur_src})" if cur is not None else "")
    elif total_ltd:
        total = total_ltd[0] + (short[0] if short else 0.0)
        total_src = total_ltd[1] + (f" + {short[1]}" if short else "")
        if cur is None and short:
            cur, cur_src = short
    elif cur is not None:
        total, total_src = cur, cur_src
    else:
        ex.notes.append("no debt tags found (the company may have no borrowings)")
        return
    ex.values["total_debt"], ex.sources["total_debt"] = total, total_src
    if cur is not None:
        ex.values["debt_current"], ex.sources["debt_current"] = cur, cur_src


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
