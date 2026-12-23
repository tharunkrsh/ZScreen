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
from collections import Counter
from datetime import date, timedelta
from typing import Any

from . import oneoffs

# US annual reports, and foreign private issuers' annual reports (20-F; 40-F for Canadian filers).
ANNUAL_FORMS = {"10-K", "10-K/A", "10-KT", "10-KT/A", "20-F", "20-F/A", "40-F", "40-F/A"}
ORIGINAL_FORMS = ("10-K", "10-KT", "20-F", "40-F")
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
        "RegulatedAndUnregulatedOperatingRevenue",  # utilities' total operating revenues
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
INTEREST_TAGS = ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt", "InterestAndDebtExpense"]
# Cash interest paid, used only when no interest expense is tagged (e.g. groups with a finance arm
# whose interest sits in cost of sales). Close to, but not the same as, the expense.
INTEREST_PAID_TAGS = ["InterestPaidNet", "InterestPaid"]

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
# Next-12-month principal from the maturity table: the current portion when no balance-sheet tag has it.
LTD_NEXT_YEAR_TAGS = ["LongTermDebtMaturitiesRepaymentsOfPrincipalInNextTwelveMonths"]
# Single all-in totals some companies tag instead of the parts.
# Short-term debt reclassified as long-term because it will be refinanced.
REFINANCED_TAGS = ["ShortTermDebtRefinancedAmount"]
# Debt maturity table in the debt note: principal due in each of the next five fiscal years and
# after. Companies whose year doesn't line up with the table use the "rolling" tags instead.
_MAT = "LongTermDebtMaturitiesRepaymentsOfPrincipal"
MATURITY_TAGS: list[tuple[str, list[str]]] = [
    ("y1", [f"{_MAT}InNextTwelveMonths", f"{_MAT}InNextRollingTwelveMonths"]),
    ("y2", [f"{_MAT}InYearTwo", f"{_MAT}InRollingYearTwo"]),
    ("y3", [f"{_MAT}InYearThree", f"{_MAT}InRollingYearThree"]),
    ("y4", [f"{_MAT}InYearFour", f"{_MAT}InRollingYearFour"]),
    ("y5", [f"{_MAT}InYearFive", f"{_MAT}InRollingYearFive"]),
    ("later", [f"{_MAT}AfterYearFive", f"{_MAT}InRollingAfterYearFive"]),
]
# Debt pieced together from partial tags is dropped when interest implies a rate above this:
# the figure is clearly missing borrowings (Deere: $20.6bn found, $61.2bn on the balance sheet).
MAX_IMPLIED_RATE = 0.12
# Separate debt instruments (common at REITs), each group read once to avoid counting overlaps.
INSTRUMENT_DEBT_GROUPS = [["NotesPayable", "SeniorNotes", "UnsecuredDebt"], ["SecuredDebt"],
                          ["LongTermLineOfCredit", "LineOfCredit"]]
TOTAL_DEBT_TAGS = ["DebtAndCapitalLeaseObligations", "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities",
                   "DebtLongtermAndShorttermCombinedAmount"]

# -- IFRS (ifrs-full taxonomy), for foreign filers reporting under IFRS --------------------
# Same field names as above. Checked against the 591 IFRS filers in the SEC bulk data.
IFRS_INSTANT_TAGS: dict[str, list[str]] = {
    "current_assets": ["CurrentAssets"],
    "current_liabilities": ["CurrentLiabilities"],
    "total_assets": ["Assets"],
    "total_liabilities": ["Liabilities"],
    "retained_earnings": ["RetainedEarnings"],
    "book_equity": ["EquityAttributableToOwnersOfParent", "Equity"],
}
IFRS_DURATION_TAGS: dict[str, list[str]] = {
    "ebit": ["ProfitLossFromOperatingActivities"],
    "sales": ["Revenue", "RevenueFromContractsWithCustomers", "RevenueFromSaleOfGoods"],
}
IFRS_OPTIONAL_INSTANT_TAGS: dict[str, list[str]] = {
    "cash": ["CashAndCashEquivalents", "Cash"],
    "short_term_investments": ["CurrentInvestments", "ShorttermDepositsNotClassifiedAsCashEquivalents"],
    "receivables": ["TradeAndOtherCurrentReceivables", "CurrentTradeReceivables"],
    "inventory": ["Inventories"],
}
IFRS_OPTIONAL_DURATION_TAGS: dict[str, list[str]] = {
    # Total interest first. Finance costs next: it can also hold lease and pension interest and,
    # at a few companies, fair-value losses (SAP's is nearly three times its interest). Interest
    # on borrowings last: at some companies it leaves out bonds (TSMC's is 1% of its interest).
    "interest_expense": ["InterestExpense", "FinanceCosts", "InterestExpenseOnBorrowings",
                         "InterestExpenseForFinancialLiabilitiesNotAtFairValueThroughProfitOrLoss"],
    "d_and_a": ["DepreciationAndAmortisationExpense", "AdjustmentsForDepreciationAndAmortisationExpense"],
    "net_income": ["ProfitLossAttributableToOwnersOfParent", "ProfitLoss"],
    "operating_cash_flow": ["CashFlowsFromUsedInOperatingActivities"],
    "capex": ["PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
              "PurchaseOfPropertyPlantAndEquipmentIntangibleAssetsOtherThanGoodwillInvestmentPropertyAndOtherNoncurrentAssets"],
    "gross_profit": ["GrossProfit"],
}
# Intangibles below this share of assets have too little amortization to matter.
MAX_UNAMORTIZED = 0.01
IFRS_INTEREST_PAID_TAGS = ["InterestPaidClassifiedAsOperatingActivities", "InterestPaidClassifiedAsFinancingActivities"]
IFRS_PRETAX_TAGS = ["ProfitLossBeforeTax"]
IFRS_TOTAL_EQUITY_TAGS = ["Equity"]
# Borrowings: the balance-sheet lines (non-current, current), excluding lease liabilities as for
# US filers. "Borrowings" alone is only a fallback: some companies tag net debt or a total
# including leases under it (GSK tags its net debt; AstraZeneca includes leases).
IFRS_NONCURRENT_BORROWING_TAGS = ["LongtermBorrowings"]
IFRS_CURRENT_COMBINED_TAGS = ["CurrentBorrowingsAndCurrentPortionOfNoncurrentBorrowings"]
IFRS_SHORT_BORROWING_TAGS = ["ShorttermBorrowings"]
IFRS_CURRENT_LTD_TAGS = ["CurrentPortionOfLongtermBorrowings"]
IFRS_TOTAL_BORROWING_TAGS = ["Borrowings"]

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
    shares_date: date | None = None  # cover-page date the share count is measured at
    public_float: float | None = None
    fiscal_year: int | None = None  # the company's own label (dei fy), else inferred
    form: str = ""  # 10-K, 10-KT, 20-F, 40-F ...
    taxonomy: str = "us-gaap"  # or "ifrs-full"
    currency: str = "USD"  # the reporting currency; figures are never converted
    notes: list[str] = field(default_factory=list)
    maturities: dict[str, float] = field(default_factory=dict)  # y1..y5, later -> principal due
    one_offs: list[dict[str, Any]] = field(default_factory=list)  # large items inside EBIT; see oneoffs.py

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


@dataclass(frozen=True)
class Basis:
    """How a company reports: its accounting taxonomy and currency."""

    taxonomy: str
    currency: str


US_BASIS = Basis("us-gaap", "USD")


def detect_basis(doc: dict[str, Any], as_of: date) -> Basis:
    """The taxonomy and currency of the company's latest annual balance sheet known by as_of
    (US GAAP in dollars when there's none). A company that changed either is read on its
    current basis only."""
    best: tuple[str, int] | None = None
    basis = US_BASIS
    for taxonomy in ("us-gaap", "ifrs-full"):
        units = doc.get("facts", {}).get(taxonomy, {}).get("Assets", {}).get("units", {})
        for unit, facts in units.items():
            annual = _annual_known_by(facts, as_of)
            if not annual:
                continue
            key = (max(f["filed"] for f in annual), len(annual))
            if best is None or key > best:
                best, basis = key, Basis(taxonomy, unit)
    return basis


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
    b = detect_basis(doc, as_of)
    assets = _annual_known_by(_facts(doc, b.taxonomy, "Assets", b.currency), as_of)
    originals = [f for f in assets if f["form"] in ORIGINAL_FORMS] or assets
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
    """Fiscal year end of the latest annual report filed on or before as_of."""
    b = detect_basis(doc, as_of)
    assets = _annual_known_by(_facts(doc, b.taxonomy, "Assets", b.currency), as_of)
    originals = [f for f in assets if f["form"] in ORIGINAL_FORMS] or assets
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
    out: list[Extraction] = []
    for p in find_periods(doc, as_of):
        ex = extract_period(doc, p, as_of)
        # A transition-period report (10-KT) covering only a few months has no
        # full-year income figures; it would break growth and trend comparisons.
        if ex.form.startswith("10-KT") and "sales" not in ex.values:
            continue
        out.append(ex)
        if len(out) == years:
            break
    _fix_year_labels(out)
    return list(reversed(out))


def _fix_year_labels(history: list[Extraction]) -> None:
    """Correct year labels that break the company's own pattern. The SEC's label for a filing is
    sometimes a year out (GATX's December 2022 accounts are labelled 2021, giving two 2021s).

    A company's label is a fixed distance from the calendar year its accounts end in, so the
    distance most of its years share is right. Counted per closing month, since a company that
    moved its year end may have changed its labels too. Year ends drift a few days around a month
    end (52-week years), so the date is taken two weeks earlier."""
    def anchor(ex: Extraction) -> date:
        return ex.period_end - timedelta(days=15)

    by_month: dict[int, list[Extraction]] = {}
    for ex in history:
        by_month.setdefault(anchor(ex).month, []).append(ex)
    for group in by_month.values():
        distance, n = Counter(ex.fiscal_year - anchor(ex).year for ex in group).most_common(1)[0]
        if len(group) >= 3 and n > len(group) / 2:
            for ex in group:
                ex.fiscal_year = anchor(ex).year + distance


def infer_fiscal_year(period_end: date) -> int:
    """Fallback label: the calendar year the year ends in, except Jan-Mar year ends
    (mostly retailers), which conventionally take the prior year's label."""
    return period_end.year if period_end.month >= 4 else period_end.year - 1


def extract_period(doc: dict[str, Any], period: tuple[date, str, date], as_of: date) -> Extraction:
    ex = Extraction(cik=int(doc.get("cik", 0)), name=doc.get("entityName", ""))
    ex.period_end, ex.accession, ex.filed = period
    pe = ex.period_end
    b = detect_basis(doc, as_of)
    ex.taxonomy, ex.currency = b.taxonomy, b.currency
    ifrs = b.taxonomy == "ifrs-full"
    own = [f for f in _facts(doc, b.taxonomy, "Assets", b.currency)
           if f.get("accn") == ex.accession and f.get("end") == pe.isoformat()]
    ex.form = own[0].get("form", "") if own else ""
    fy = own[0].get("fy") if own else None
    ex.fiscal_year = int(fy) if isinstance(fy, int) or (isinstance(fy, str) and fy.isdigit()) \
        else infer_fiscal_year(pe)

    def first(tags: list[str], duration: bool) -> tuple[float, str] | None:
        for tag in tags:
            v = _pick(_facts(doc, b.taxonomy, tag, b.currency), pe, duration, as_of)
            if v is not None:
                return v, tag
        return None

    for tagmap, duration in ((IFRS_INSTANT_TAGS if ifrs else INSTANT_TAGS, False),
                             (IFRS_DURATION_TAGS if ifrs else DURATION_TAGS, True),
                             (IFRS_OPTIONAL_INSTANT_TAGS if ifrs else OPTIONAL_INSTANT_TAGS, False),
                             (IFRS_OPTIONAL_DURATION_TAGS if ifrs else OPTIONAL_DURATION_TAGS, True)):
        for name, tags in tagmap.items():
            hit = first(tags, duration=duration)
            if hit:
                ex.values[name], ex.sources[name] = hit
    if ifrs and "d_and_a" not in ex.values:
        # No total: add up the parts. Impairment-inclusive totals are never used.
        dep = (first(["DepreciationExpense"], duration=True)
               or first(["DepreciationPropertyPlantAndEquipment"], duration=True))
        rou = None if dep and dep[1] == "DepreciationExpense" else first(["DepreciationRightofuseAssets"], duration=True)
        amo = first(["AmortisationExpense", "AmortisationIntangibleAssetsOtherThanGoodwill"], duration=True)
        if dep:
            parts = [p for p in (dep, rou, amo) if p]
            ex.values["d_and_a"] = sum(p[0] for p in parts)
            ex.sources["d_and_a"] = " + ".join(p[1] for p in parts)
            if not amo:
                ex.notes.append("D&A is depreciation only: no amortisation figure is tagged")
    if not ifrs and "d_and_a" not in ex.values:
        # No total: many large companies (Microsoft, AbbVie, Intel) tag the two parts separately.
        dep = first(["Depreciation"], duration=True)
        amo = first(["AmortizationOfIntangibleAssets", "AdjustmentForAmortization"], duration=True)
        if dep and amo:
            ex.values["d_and_a"] = dep[0] + amo[0]
            ex.sources["d_and_a"] = f"{dep[1]} + {amo[1]}"
            ex.notes.append("D&A is depreciation plus amortization of intangibles, added together: no total is tagged")
        elif dep and ex.values.get("total_assets"):
            # Depreciation alone will do only when there is next to nothing to amortize (Alphabet,
            # Tesla). With real intangibles, the amortization exists but isn't tagged (ITW).
            intangibles = first(["FiniteLivedIntangibleAssetsNet", "IntangibleAssetsNetExcludingGoodwill"], duration=False)
            if (intangibles[0] if intangibles else 0) < MAX_UNAMORTIZED * ex.values["total_assets"]:
                ex.values["d_and_a"], ex.sources["d_and_a"] = dep
                ex.notes.append("D&A is depreciation only, so EBITDA may be a little low: no amortization figure is tagged")
    if "interest_expense" in ex.values:
        ex.values["interest_expense"] = abs(ex.values["interest_expense"])  # a cost, whatever sign was filed (Disney)
    if "interest_expense" not in ex.values:
        hit = first(IFRS_INTEREST_PAID_TAGS if ifrs else INTEREST_PAID_TAGS, duration=True)
        if hit:
            ex.values["interest_expense"] = abs(hit[0])
            ex.sources["interest_expense"] = f"{hit[1]} (cash interest paid)"
            ex.notes.append("interest expense isn't tagged: cash interest paid is used instead")
    (_debt_ifrs if ifrs else _debt)(ex, first)
    for bucket, tags in MATURITY_TAGS:
        hit = first(tags, duration=False)
        if hit:
            ex.maturities[bucket] = hit[0]

    # Fallback: total liabilities = (liabilities + equity) - total equity.
    if "total_liabilities" not in ex.values:
        le_tag = "EquityAndLiabilities" if ifrs else "LiabilitiesAndStockholdersEquity"
        le = first([le_tag], duration=False)
        eq = first(IFRS_TOTAL_EQUITY_TAGS if ifrs else TOTAL_EQUITY_TAGS, duration=False)
        if le and eq:
            ex.values["total_liabilities"] = le[0] - eq[0]
            ex.sources["total_liabilities"] = f"{le_tag} - {eq[1]}"

    # Fallback: EBIT = pre-tax income + interest expense.
    if "ebit" not in ex.values:
        pt = first(IFRS_PRETAX_TAGS if ifrs else PRETAX_TAGS, duration=True)
        if pt:
            # Uses the interest figure found above, which may be cash interest paid.
            ie = ex.values.get("interest_expense")
            ex.values["ebit"] = pt[0] + (ie or 0.0)
            ex.sources["ebit"] = f"{pt[1]} + {ex.sources['interest_expense'] if ie is not None else '0 (no interest tag)'}"
            if ie is None:
                ex.notes.append("EBIT from pre-tax income with no interest expense found")

    pretax = first(IFRS_PRETAX_TAGS if ifrs else PRETAX_TAGS, duration=True)
    ex.one_offs = oneoffs.read(ex.values, ex.sources.get("ebit", ""), b.taxonomy, pretax[0] if pretax else None, first)

    ex.shares_outstanding = _shares(doc, ex, as_of)
    ex.public_float = _public_float(doc, ex, as_of)
    for f in ex.missing:
        ex.notes.append(f"missing {f}")
    return ex


def _implausible(ex: Extraction, total: float) -> bool:
    """True (and noted) when partial debt tags clearly miss borrowings: interest expense implies
    a rate above MAX_IMPLIED_RATE. The debt figure is then left out rather than shown too low."""
    ie = ex.values.get("interest_expense")
    if not ie or total <= 0 or ie / total <= MAX_IMPLIED_RATE:
        return False
    ex.notes.append(f"the tagged debt figures look incomplete (interest is {ie / total:.0%} of them), "
                    "so total debt and debt ratios aren't worked out; check the balance sheet")
    return True


def _debt(ex: Extraction, first) -> None:
    """Total debt and its current part, assembled from whichever tags were filed.

    Companies split debt across several tags, and some tag only a total, so:
    - current debt: DebtCurrent, else current portion of long-term debt plus
      short-term borrowings / commercial paper;
    - non-current debt: LongTermDebtNoncurrent (or the capital-lease variant);
    - if no non-current tag, LongTermDebt (which includes the current portion)
      plus short-term borrowings.
    Operating lease liabilities are not counted as debt.
    - if the current portion of long-term debt has no balance-sheet tag but the non-current part
      does, the next-12-month principal from the maturity table stands in for it;
    - with none of these, a single all-in total (DebtAndCapitalLeaseObligations and similar).
    No debt tag at all leaves total_debt missing and says so; it is never assumed to be zero.
    """
    cur_total = first(DEBT_CURRENT_TOTAL_TAGS, duration=False)
    cur_ltd = first(CURRENT_LTD_TAGS, duration=False)
    short = first(SHORT_BORROWING_TAGS, duration=False)
    noncur = first(NONCURRENT_DEBT_TAGS, duration=False)
    total_ltd = first(TOTAL_LTD_TAGS, duration=False)
    if noncur and not cur_total and not cur_ltd:
        nxt = first(LTD_NEXT_YEAR_TAGS, duration=False)
        if nxt:
            cur_ltd = (nxt[0], f"{nxt[1]} (maturity table)")

    refinanced = first(REFINANCED_TAGS, duration=False) or first(REFINANCED_TAGS, duration=True)
    if cur_total and refinanced and 0 < refinanced[0] < cur_total[0]:
        # Short-term debt the company can refinance is moved into long-term debt on the balance
        # sheet, but DebtCurrent is tagged before the move (Chevron, 2025).
        cur_total = (cur_total[0] - refinanced[0], f"{cur_total[1]} - {refinanced[1]}")
    if cur_ltd and short and abs(cur_ltd[0] - short[0]) <= 0.005 * max(abs(cur_ltd[0]), 1.0):
        # One balance-sheet line tagged twice (IBM's "short-term debt"): count it once.
        short = None
    if cur_total:
        cur, cur_src = cur_total
    elif cur_ltd or short:
        parts = [p for p in (cur_ltd, short) if p]
        cur, cur_src = sum(p[0] for p in parts), " + ".join(p[1] for p in parts)
    elif noncur and total_ltd and total_ltd[0] > noncur[0]:
        # Current portion only implied: LongTermDebt includes it, the non-current tag doesn't.
        cur, cur_src = total_ltd[0] - noncur[0], f"{total_ltd[1]} - {noncur[1]}"
    else:
        cur, cur_src = None, ""

    if noncur and total_ltd and cur_ltd and cur_ltd[0] > 0 and not cur_total \
            and abs(total_ltd[0] - noncur[0]) <= 0.005 * max(noncur[0], 1.0):
        # LongTermDebt (which includes the current portion) equals the non-current figure, so the
        # company classifies its current maturities and commercial paper as long-term debt:
        # they're already inside it. Adding them again would double count (McDonald's, 2025).
        total, total_src = noncur[0], f"{noncur[1]} (= {total_ltd[1]}; short-term items classified as long-term)"
        cur, cur_src = None, ""
    elif noncur:
        total = noncur[0] + (cur or 0.0)
        total_src = noncur[1] + (f" + ({cur_src})" if cur is not None else "")
    elif total_ltd:
        # LongTermDebt already includes the current portion of long-term debt;
        # add only short-term borrowings on top.
        carrying = first(["DebtInstrumentCarryingAmount"], duration=False)
        if short:
            extra, extra_src = short
        elif cur_total and cur_ltd:
            extra, extra_src = cur_total[0] - cur_ltd[0], f"({cur_total[1]} - {cur_ltd[1]})"
        elif cur_total and carrying and \
                abs(total_ltd[0] + cur_total[0] - carrying[0]) < abs(total_ltd[0] - carrying[0]):
            # LongTermDebt should include the current part, but here it doesn't: the tagged total
            # of debt instruments is much closer with DebtCurrent added (Tesla, 2025).
            extra, extra_src = cur_total[0], f"{cur_total[1]} (LongTermDebt excludes it; checked against {carrying[1]})"
        else:
            extra, extra_src = 0.0, ""
            if cur_total:
                ex.notes.append("short-term borrowings can't be separated from DebtCurrent; "
                                "total debt may be understated")
        total = total_ltd[0] + max(extra, 0.0)
        total_src = total_ltd[1] + (f" + {extra_src}" if extra_src else "")
        if cur is None and short:
            cur, cur_src = short
    elif (all_in := first(TOTAL_DEBT_TAGS, duration=False)):
        total, total_src = all_in
    elif (parts := [hit for g in INSTRUMENT_DEBT_GROUPS if (hit := first(g, duration=False))]):
        # No long-term debt total: add up the separate instruments (notes, secured debt, credit
        # lines) plus short-term borrowings. Facilities under company-specific tags are missed.
        total = sum(v for v, _ in parts) + (cur or 0.0)
        total_src = " + ".join(s for _, s in parts) + (f" + ({cur_src})" if cur is not None else "")
        if _implausible(ex, total):
            return
        ex.notes.append("total debt is added up from separate debt instruments and may be understated "
                        "if some facilities use company-specific tags; check the balance sheet")
    elif cur is not None:
        total, total_src = cur, cur_src
        if _implausible(ex, total):
            return
        ex.notes.append("only short-term debt is tagged; check the balance sheet for long-term borrowings")
    else:
        ex.notes.append("total debt isn't tagged as a single figure, so debt ratios can't be worked out. "
                        "Companies with no borrowings often tag none; others report debt only by business "
                        "segment (such as a finance arm) or under their own tags. Check the balance sheet")
        return
    ex.values["total_debt"], ex.sources["total_debt"] = total, total_src
    if cur is not None:
        ex.values["debt_current"], ex.sources["debt_current"] = cur, cur_src


def _debt_ifrs(ex: Extraction, first) -> None:
    """Total borrowings and the current part for an IFRS filer, excluding lease liabilities.

    - current: the combined current line, else short-term borrowings plus the current portion
      of long-term borrowings;
    - total: non-current (LongtermBorrowings) plus current; else the company's own Borrowings
      total (which may include leases or be net of cash, so it's noted); else current only.
    """
    combined = first(IFRS_CURRENT_COMBINED_TAGS, duration=False)
    short = first(IFRS_SHORT_BORROWING_TAGS, duration=False)
    cur_ltd = first(IFRS_CURRENT_LTD_TAGS, duration=False)
    noncur = first(IFRS_NONCURRENT_BORROWING_TAGS, duration=False)
    all_in = first(IFRS_TOTAL_BORROWING_TAGS, duration=False)

    def close(a: float, b: float) -> bool:
        return abs(a - b) <= 0.005 * max(abs(a), abs(b), 1.0)

    if combined:
        cur, cur_src = combined
    elif short and cur_ltd:
        # Some companies tag one current figure under both names (Novo Nordisk): count it once.
        # The company's own Borrowings total can't settle it: at some it covers long-term
        # borrowings only (Sony).
        if close(short[0], cur_ltd[0]):
            cur, cur_src = short
        else:
            cur, cur_src = short[0] + cur_ltd[0], f"{short[1]} + {cur_ltd[1]}"
    elif short or cur_ltd:
        cur, cur_src = short or cur_ltd
    else:
        cur, cur_src = None, ""
    if noncur:
        total = noncur[0] + (cur or 0.0)
        total_src = noncur[1] + (f" + {cur_src}" if cur is not None else "")
    elif all_in:
        total, total_src = all_in
        ex.notes.append("total debt is the company's own Borrowings figure, which can include lease "
                        "liabilities; check the borrowings note")
    elif cur is not None:
        total, total_src = cur, cur_src
        if _implausible(ex, total):
            return
        ex.notes.append("only short-term borrowings are tagged; check the balance sheet for long-term borrowings")
    else:
        ex.notes.append("borrowings aren't tagged, so debt ratios can't be worked out. Check the balance sheet")
        return
    if _implausible(ex, total):
        return
    ex.values["total_debt"], ex.sources["total_debt"] = total, total_src
    if cur is not None:
        ex.values["debt_current"], ex.sources["debt_current"] = cur, cur_src


def _cover_fact(doc: dict[str, Any], tag: str, unit: str, ex: Extraction,
                as_of: date) -> tuple[float, date] | None:
    """dei cover-page items are dated near the filing date, not the period end,
    so match on the accession number, falling back to the nearest annual filing.
    Returns (value, the date the value is measured at)."""
    facts = _annual_known_by(_facts(doc, "dei", tag, unit), as_of)
    same = [f for f in facts if f.get("accn") == ex.accession]
    if same:
        last_end = max(f["end"] for f in same)
        vals = {float(f["val"]) for f in same if f["end"] == last_end}
        if len(vals) > 1 and tag == "EntityCommonStockSharesOutstanding":
            # Multi-class companies report one count per class on the cover.
            ex.notes.append(f"{len(vals)} share classes summed; check against the 10-K cover")
            return sum(vals), _d(last_end)
        return max(vals), _d(last_end)
    after = [f for f in facts if ex.period_end and _d(f["end"]) >= ex.period_end]
    if after:
        f = min(after, key=lambda f: f["end"])
        return float(f["val"]), _d(f["end"])
    return None


def _cover_value(doc: dict[str, Any], tag: str, unit: str, ex: Extraction, as_of: date) -> float | None:
    hit = _cover_fact(doc, tag, unit, ex, as_of)
    return None if hit is None else hit[0]


def _shares(doc: dict[str, Any], ex: Extraction, as_of: date) -> float | None:
    hit = _cover_fact(doc, "EntityCommonStockSharesOutstanding", "shares", ex, as_of)
    if hit is not None:
        ex.shares_date = hit[1]
        return hit[0]
    v = _pick(_facts(doc, "us-gaap", "CommonStockSharesOutstanding", "shares"), ex.period_end, False, as_of)
    if v is not None:
        ex.shares_date = ex.period_end
        ex.notes.append("shares from balance sheet (CommonStockSharesOutstanding)")
    return v


def _public_float(doc: dict[str, Any], ex: Extraction, as_of: date) -> float | None:
    return _cover_value(doc, "EntityPublicFloat", "USD", ex, as_of)
