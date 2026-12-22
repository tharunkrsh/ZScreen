"""Synthetic EDGAR data for fictional companies, so the app runs with no network.

Every company here is invented. The figures are generated from a few simple
drivers (growth, margins, leverage...) so each one tells a clear credit story,
and they're filed the way real companies file: one 10-K per year with
prior-year comparatives, cover-page share counts, and, for some, awkward
tagging that exercises the fallbacks in extract.py.

FactsBuilder is also what the tests use to build companyfacts documents.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from .edgar import EdgarError


class FactsBuilder:
    """Builds a document shaped like data.sec.gov/api/xbrl/companyfacts/CIK##########.json:
    facts -> taxonomy -> tag -> units -> unit -> [fact, ...]"""

    def __init__(self, cik: int = 1, name: str = "Acme Corp") -> None:
        self.doc: dict[str, Any] = {"cik": cik, "entityName": name, "facts": {"us-gaap": {}, "dei": {}}}

    def add(self, tag, val, end, filed, form="10-K", accn="A", start=None, unit="USD", taxonomy="us-gaap"):
        fact = {"end": end, "val": val, "accn": accn, "form": form, "filed": filed}
        if start:
            fact["start"] = start
        units = self.doc["facts"].setdefault(taxonomy, {}).setdefault(tag, {"units": {}})["units"]
        units.setdefault(unit, []).append(fact)
        return self


# -- company drivers ------------------------------------------------------
Range = tuple[float, float]  # (first year, last year), linearly interpolated


@dataclass
class Spec:
    ticker: str
    name: str
    cik: int
    sic: int
    sic_description: str
    sector: str
    story: str
    sales0: float
    growth: Range
    ebit_margin: Range
    asset_turnover: Range
    equity_pct: Range  # book equity / total assets
    re_pct: Range  # retained earnings / total assets
    debt_pct_sales: Range
    cash_pct_assets: Range
    ps_ratio: Range  # market cap / sales
    da_pct: float = 0.04
    capex_pct: float = 0.04
    st_debt_share: float = 0.10
    rec_pct: float = 0.12
    inv_pct: float = 0.10
    pay_pct: float = 0.08
    rate: Range = (0.045, 0.05)
    wc_drag: Range = (0.0, 0.0)  # cash tied up in working capital, as a share of sales
    shares: float = 500e6
    fiscal_year_end: str = "dec31"  # or "retail" (Saturday nearest Jan 31)
    tagging: str = "standard"  # or "messy"
    restate: dict[int, float] = field(default_factory=dict)  # year index -> sales factor applied later


YEARS = list(range(2015, 2025))  # ten fiscal years

SPECS: list[Spec] = [
    Spec("ZHAL", "Halberd Industrial Corp", 9900001, 3560, "General industrial machinery & equipment",
         "Industrials", "Steady, conservatively financed machinery maker.",
         sales0=8.0e9, growth=(0.05, 0.06), ebit_margin=(0.15, 0.17), asset_turnover=(0.95, 1.0),
         equity_pct=(0.50, 0.55), re_pct=(0.45, 0.55), debt_pct_sales=(0.22, 0.18),
         cash_pct_assets=(0.08, 0.10), ps_ratio=(1.8, 2.3), shares=320e6),
    Spec("ZCIR", "Cirrus Cloudworks Inc", 9900002, 7372, "Services-prepackaged software",
         "Information Technology", "Fast-growing software company that turned profitable; net cash.",
         sales0=1.2e9, growth=(0.32, 0.16), ebit_margin=(-0.06, 0.21), asset_turnover=(0.55, 0.62),
         equity_pct=(0.45, 0.52), re_pct=(-0.45, 0.04), debt_pct_sales=(0.35, 0.12),
         cash_pct_assets=(0.40, 0.38), ps_ratio=(9.0, 10.0), da_pct=0.05, capex_pct=0.03,
         inv_pct=0.0, rec_pct=0.16, pay_pct=0.04, shares=280e6),
    Spec("ZMRL", "Marlowe Department Stores Inc", 9900003, 5311, "Retail-department stores",
         "Consumer Discretionary", "Thin-margin retailer carrying more debt as sales stall.",
         sales0=14.0e9, growth=(0.02, -0.02), ebit_margin=(0.055, 0.028), asset_turnover=(1.75, 1.6),
         equity_pct=(0.32, 0.18), re_pct=(0.30, 0.14), debt_pct_sales=(0.18, 0.30),
         cash_pct_assets=(0.07, 0.04), ps_ratio=(0.45, 0.15), da_pct=0.035, capex_pct=0.03,
         inv_pct=0.20, rec_pct=0.03, pay_pct=0.11, st_debt_share=0.12, rate=(0.05, 0.068),
         wc_drag=(0.0, 0.01), shares=150e6, fiscal_year_end="retail"),
    Spec("ZQRY", "Quarry Ridge Materials Co", 9900004, 1400, "Mining & quarrying of nonmetallic minerals",
         "Materials", "Once-strong materials business in slow decline; margins halving.",
         sales0=5.0e9, growth=(0.03, -0.04), ebit_margin=(0.19, 0.09), asset_turnover=(0.62, 0.58),
         equity_pct=(0.48, 0.36), re_pct=(0.40, 0.30), debt_pct_sales=(0.45, 0.70),
         cash_pct_assets=(0.06, 0.04), ps_ratio=(2.0, 0.9), da_pct=0.08, capex_pct=0.07,
         inv_pct=0.08, st_debt_share=0.15, rate=(0.045, 0.06), shares=210e6),
    Spec("ZOST", "Ostrander Auto Parts Inc", 9900005, 3714, "Motor vehicle parts & accessories",
         "Consumer Discretionary", "Distressed parts supplier: shrinking, loss-making, over-borrowed.",
         sales0=6.5e9, growth=(-0.01, -0.14), ebit_margin=(0.065, -0.045), asset_turnover=(1.15, 1.05),
         equity_pct=(0.28, 0.03), re_pct=(0.18, -0.22), debt_pct_sales=(0.30, 0.68),
         cash_pct_assets=(0.06, 0.02), ps_ratio=(0.55, 0.05), da_pct=0.038, capex_pct=0.035,
         inv_pct=0.11, st_debt_share=0.28, rate=(0.055, 0.105), wc_drag=(0.0, 0.015), shares=90e6),
    Spec("ZPIN", "Pinecrest Brands Inc", 9900006, 2080, "Beverages",
         "Consumer Staples", "Highly profitable brand owner whose buybacks pushed book equity negative.",
         sales0=11.0e9, growth=(0.04, 0.04), ebit_margin=(0.24, 0.26), asset_turnover=(0.62, 0.66),
         equity_pct=(0.12, -0.09), re_pct=(0.85, 0.95), debt_pct_sales=(0.85, 1.05),
         cash_pct_assets=(0.07, 0.06), ps_ratio=(4.2, 4.6), da_pct=0.035, capex_pct=0.03,
         inv_pct=0.07, st_debt_share=0.10, rate=(0.035, 0.042), shares=700e6),
    Spec("ZLRK", "Larkspur Medical Devices Inc", 9900007, 3841, "Surgical & medical instruments",
         "Health Care", "Healthy device maker with awkward XBRL tagging (fallbacks, restatement, two share classes).",
         sales0=3.4e9, growth=(0.07, 0.08), ebit_margin=(0.18, 0.20), asset_turnover=(0.55, 0.6),
         equity_pct=(0.55, 0.60), re_pct=(0.40, 0.52), debt_pct_sales=(0.55, 0.40),
         cash_pct_assets=(0.12, 0.14), ps_ratio=(4.5, 5.0), da_pct=0.06, capex_pct=0.05,
         inv_pct=0.15, shares=240e6, tagging="messy", restate={6: 0.985}),
]

BANK = dict(ticker="ZGVB", name="Granite Valley Bancorp", cik=9900008, sic=6022,
            sic_description="State commercial banks", sector="Financials",
            story="Regional bank: shown to illustrate the financial-company caveat.")


def _lerp(r: Range, t: float) -> float:
    return r[0] + (r[1] - r[0]) * t


def _retail_end(year: int) -> date:
    """Saturday nearest the end of January after `year` (52/53-week retail calendar)."""
    d = date(year + 1, 1, 31)
    back = (d.weekday() - 5) % 7
    sat = d - timedelta(days=back)
    return sat if back <= 3 else sat + timedelta(days=7)


def _ends(spec_fye: str) -> list[date]:
    return [_retail_end(y) if spec_fye == "retail" else date(y, 12, 31) for y in YEARS]


def _accn(cik: int, filed: date, seq: int) -> str:
    return f"{cik:010d}-{filed.year % 100:02d}-{seq:06d}"


def _years(spec: Spec) -> list[dict[str, float]]:
    out, sales = [], spec.sales0
    n = len(YEARS)
    for i in range(n):
        t = i / (n - 1)
        if i:
            sales *= 1 + _lerp(spec.growth, t)
        ebit = sales * _lerp(spec.ebit_margin, t)
        da = sales * spec.da_pct
        ta = sales / _lerp(spec.asset_turnover, t)
        debt = sales * _lerp(spec.debt_pct_sales, t)
        debt_cur = debt * spec.st_debt_share
        cash = ta * _lerp(spec.cash_pct_assets, t)
        rec, inv = sales * spec.rec_pct, sales * spec.inv_pct
        ca = cash + rec + inv + ta * 0.03
        cl = debt_cur + sales * spec.pay_pct + ta * 0.04
        equity = ta * _lerp(spec.equity_pct, t)
        tl = ta - equity
        assert tl > cl and ca < ta, f"{spec.ticker} {YEARS[i]}: inconsistent drivers"
        interest = debt * _lerp(spec.rate, t)
        pretax = ebit - interest
        ni = pretax * 0.79 if pretax > 0 else pretax
        ocf = ni + da - sales * _lerp(spec.wc_drag, t)
        mcap = sales * _lerp(spec.ps_ratio, t)
        out.append(dict(
            sales=sales, ebit=ebit, da=da, ta=ta, tl=tl, equity=equity, re=ta * _lerp(spec.re_pct, t),
            ca=ca, cl=cl, cash=cash, rec=rec, inv=inv, debt=debt, debt_cur=debt_cur, interest=interest,
            pretax=pretax, ni=ni, ocf=ocf, capex=sales * spec.capex_pct, gross=sales * 0.4,
            price=mcap / spec.shares, mcap=mcap,
        ))
    return out


def _build(spec: Spec) -> tuple[dict[str, Any], dict[date, float]]:
    b = FactsBuilder(cik=spec.cik, name=spec.name)
    ys = _years(spec)
    ends = _ends(spec.fiscal_year_end)
    prices: dict[date, float] = {}
    messy = spec.tagging == "messy"
    for i, (y, end) in enumerate(zip(ys, ends)):
        filed = end + timedelta(days=55)
        accn = _accn(spec.cik, filed, 100 + i)
        kw = dict(filed=filed.isoformat(), accn=accn)
        start = (ends[i - 1] + timedelta(days=1)) if i else end - timedelta(days=364)
        prices[end] = y["price"]

        # Balance sheet: this year and last year's comparative.
        periods = [(end, y)] + ([(ends[i - 1], ys[i - 1])] if i else [])
        for pe, v in periods:
            e = pe.isoformat()

            def inst(tag, val):
                b.add(tag, round(val), e, **kw)

            inst("Assets", v["ta"])
            inst("AssetsCurrent", v["ca"])
            inst("LiabilitiesCurrent", v["cl"])
            inst("StockholdersEquity", v["equity"])
            inst("RetainedEarningsAccumulatedDeficit", v["re"])
            inst("CashAndCashEquivalentsAtCarryingValue", v["cash"])
            inst("AccountsReceivableNetCurrent", v["rec"])
            if v["inv"]:
                inst("InventoryNet", v["inv"])
            if messy:  # no Liabilities tag; debt only as a total
                inst("LiabilitiesAndStockholdersEquity", v["ta"])
                inst("LongTermDebt", v["debt"] - v["debt_cur"] * 0.4)
                inst("ShortTermBorrowings", v["debt_cur"] * 0.4)
            else:
                inst("Liabilities", v["tl"])
                inst("LongTermDebtNoncurrent", v["debt"] - v["debt_cur"])
                inst("LongTermDebtCurrent", v["debt_cur"])
                if pe == end:  # maturity table in the debt note: this year's 10-K only
                    rest = v["debt"] - v["debt_cur"]
                    mat = "LongTermDebtMaturitiesRepaymentsOfPrincipal"
                    inst(f"{mat}InNextTwelveMonths", v["debt_cur"])
                    for tag, share in (("InYearTwo", 0.18), ("InYearThree", 0.14), ("InYearFour", 0.12),
                                       ("InYearFive", 0.1), ("AfterYearFive", 0.46)):
                        inst(mat + tag, rest * share)

        # Income and cash flow: this year and two comparatives.
        for k in range(i, max(-1, i - 3), -1):
            v = ys[k]
            pe = ends[k]
            ps = (ends[k - 1] + timedelta(days=1)) if k else pe - timedelta(days=364)
            sales = v["sales"]
            if k in spec.restate and i > k:  # restated in later filings
                sales *= spec.restate[k]
            se, ss = pe.isoformat(), ps.isoformat()

            def dur(tag, val):
                b.add(tag, round(val), se, start=ss, **kw)

            if messy:
                dur("SalesRevenueNet" if YEARS[k] <= 2017 else
                    "RevenueFromContractWithCustomerExcludingAssessedTax", sales)
                dur("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
                    v["pretax"])
                dur("InterestExpenseNonoperating", v["interest"])
                dur("DepreciationAndAmortization", v["da"])
            else:
                dur("Revenues", sales)
                dur("OperatingIncomeLoss", v["ebit"])
                dur("InterestExpense", v["interest"])
                dur("DepreciationDepletionAndAmortization", v["da"])
            dur("GrossProfit", v["gross"])
            dur("NetIncomeLoss", v["ni"])
            dur("NetCashProvidedByUsedInOperatingActivities", v["ocf"])
            dur("PaymentsToAcquirePropertyPlantAndEquipment", v["capex"])
            if k == i:  # a fourth-quarter figure inside the 10-K, which must be ignored
                q_start = (pe - timedelta(days=90)).isoformat()
                b.add("Revenues" if not messy else "RevenueFromContractWithCustomerExcludingAssessedTax",
                      round(sales * 0.27), se, start=q_start, **kw)

        # Cover page.
        cover = (filed - timedelta(days=10)).isoformat()
        if messy:  # two share classes
            b.add("EntityCommonStockSharesOutstanding", round(spec.shares * 0.8), cover,
                  unit="shares", taxonomy="dei", **kw)
            b.add("EntityCommonStockSharesOutstanding", round(spec.shares * 0.2), cover,
                  unit="shares", taxonomy="dei", **kw)
        else:
            b.add("EntityCommonStockSharesOutstanding", round(spec.shares), cover,
                  unit="shares", taxonomy="dei", **kw)
        mid = (start + timedelta(days=181)).isoformat()
        b.add("EntityPublicFloat", round(y["mcap"] * 0.95), mid, taxonomy="dei", **kw)

        # A 10-Q after each 10-K, to prove quarterlies are ignored.
        q_end = end + timedelta(days=91)
        b.add("Assets", round(y["ta"] * 1.02), q_end.isoformat(), form="10-Q",
              filed=(q_end + timedelta(days=40)).isoformat(), accn=_accn(spec.cik, q_end, 900 + i))
    return b.doc, prices


def _build_bank() -> dict[str, Any]:
    b = FactsBuilder(cik=BANK["cik"], name=BANK["name"])
    ta = 40e9
    for i, yr in enumerate(YEARS):
        ta *= 1.05
        end = date(yr, 12, 31)
        filed = end + timedelta(days=60)
        kw = dict(filed=filed.isoformat(), accn=_accn(BANK["cik"], filed, 100 + i))
        e, s = end.isoformat(), date(yr, 1, 1).isoformat()
        rate = 0.006 + 0.002 * i  # deposit costs rising
        equity, deposits = ta * 0.095, ta * 0.80
        borrowings = ta * 0.06
        interest = deposits * rate + borrowings * 0.04
        revenue = ta * (0.045 + 0.002 * i)
        pretax = revenue * 0.32
        for tag, val in [("Assets", ta), ("Liabilities", ta - equity), ("StockholdersEquity", equity),
                         ("RetainedEarningsAccumulatedDeficit", equity * 0.7),
                         ("CashAndCashEquivalentsAtCarryingValue", ta * 0.05),
                         ("LongTermDebt", borrowings), ("Deposits", deposits)]:
            b.add(tag, round(val), e, **kw)
        for tag, val in [("Revenues", revenue), ("InterestExpense", interest),
                         ("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
                          pretax),
                         ("NetIncomeLoss", pretax * 0.79),
                         ("NetCashProvidedByUsedInOperatingActivities", pretax * 0.9),
                         ("PaymentsToAcquirePropertyPlantAndEquipment", revenue * 0.02)]:
            b.add(tag, round(val), e, start=s, **kw)
        b.add("EntityCommonStockSharesOutstanding", 180_000_000, (filed - timedelta(days=10)).isoformat(),
              unit="shares", taxonomy="dei", **kw)
    return b.doc


# -- client ---------------------------------------------------------------
@dataclass
class DemoCompany:
    ticker: str
    name: str
    cik: int
    sic: int
    sic_description: str
    sector: str
    story: str


class DemoClient:
    """Stands in for EdgarClient, serving the fictional companies above."""

    def __init__(self) -> None:
        self.companies: list[DemoCompany] = []
        self._docs: dict[int, dict[str, Any]] = {}
        self._prices: dict[str, dict[date, float]] = {}
        for s in SPECS:
            doc, prices = _build(s)
            self._docs[s.cik] = doc
            self._prices[s.ticker] = prices
            self.companies.append(DemoCompany(s.ticker, s.name, s.cik, s.sic, s.sic_description, s.sector, s.story))
        self._docs[BANK["cik"]] = _build_bank()
        self._prices[BANK["ticker"]] = {}
        self.companies.append(DemoCompany(**BANK))
        self._by_cik = {c.cik: c for c in self.companies}

    def company_facts(self, cik: int) -> dict[str, Any]:
        if cik not in self._docs:
            raise EdgarError(f"not a demo company: CIK {cik}")
        return self._docs[cik]

    def sic(self, cik: int) -> int | None:
        c = self._by_cik.get(cik)
        return c.sic if c else None

    def submissions(self, cik: int) -> dict[str, Any]:
        c = self._by_cik.get(cik)
        if c is None:
            raise EdgarError(f"not a demo company: CIK {cik}")
        return {"name": c.name, "sic": str(c.sic), "sicDescription": c.sic_description,
                "exchanges": ["Demo"], "tickers": [c.ticker]}

    def ticker_map(self) -> dict[str, int]:
        return {c.ticker: c.cik for c in self.companies}

    def company_list(self) -> list[dict[str, Any]]:
        return [{"ticker": c.ticker, "name": c.name, "cik": c.cik} for c in self.companies]

    def price(self, ticker: str, on: date) -> float | None:
        return self._prices.get(ticker.upper(), {}).get(on)
