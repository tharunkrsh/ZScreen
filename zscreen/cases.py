"""Practice cases: made-up companies in five credit patterns, timed like an interview case test.

Each case is generated from seeded drivers, written as SEC-style facts and run through the same
pipeline as a real company, so the reveal shows the full analysis. Which risks count as key is
worked out from the generated figures, not declared, so the grading always matches the numbers.
No AI. Money in the texts is written as {m:VALUE} tokens and formatted in the browser, in
whichever currency the reader picks; each case carries a profile in pounds and one in dollars.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Callable

from .demo import FactsBuilder
from .edgar import EdgarError
from .pipeline import build_profile
from .prices import no_prices

AS_OF = date(2026, 6, 30)
LAST_YEAR = 2025
CURRENCIES = ("GBP", "USD")

# The same checklist for every case, so the list itself gives nothing away.
RISKS: list[tuple[str, str]] = [
    ("high_leverage", "Debt is high relative to earnings"),
    ("thin_cover", "Profit barely covers the interest bill"),
    ("refinancing", "Half or more of the debt falls due within two years"),
    ("tight_liquidity", "Short-term obligations exceed short-term assets"),
    ("cash_burn", "The business uses more cash than it generates"),
    ("shrinking", "Sales or margins are in decline"),
    ("cyclical_peak", "Profits look near a cyclical high"),
    ("payouts", "Borrowing has funded a payout to the owners"),
]
CALLS: list[tuple[str, str]] = [("lend", "Lend"), ("conditions", "Lend, with conditions"), ("decline", "Decline")]


def m(v: float) -> str:
    """A money token, formatted in the reader's currency by the browser."""
    return f"{{m:{round(v)}}}"


def nice(v: float) -> float:
    """A round amount for a loan request: two significant figures (71.4m -> 71m, 1.27bn -> 1.3bn)."""
    from math import floor, log10

    step = 10 ** (floor(log10(abs(v))) - 1)
    return round(v / step) * step


# -- accounts ---------------------------------------------------------------------------------
@dataclass
class Year:
    sales: float
    ebit_margin: float
    debt: float
    equity_pct: float  # book equity / total assets
    re_pct: float  # retained earnings / total assets
    rate: float  # interest / debt
    turnover: float = 1.0  # sales / total assets
    cash_pct: float = 0.06  # cash / total assets
    da_pct: float = 0.04
    capex_pct: float = 0.04
    inv_pct: float = 0.10
    rec_pct: float = 0.10
    pay_pct: float = 0.08
    cur_share: float = 0.05  # share of debt due within a year
    wc_drag: float = 0.0  # cash tied up in working capital, as a share of sales


def _figures(y: Year) -> dict[str, float]:
    s = y.sales
    ta = s / y.turnover
    ebit, da = s * y.ebit_margin, s * y.da_pct
    cash, rec, inv = ta * y.cash_pct, s * y.rec_pct, s * y.inv_pct
    debt_cur = y.debt * y.cur_share
    ca = cash + rec + inv + ta * 0.03
    cl = debt_cur + s * y.pay_pct + ta * 0.04
    equity = ta * y.equity_pct
    interest = y.debt * y.rate
    pretax = ebit - interest
    ni = pretax * 0.75 if pretax > 0 else pretax
    return dict(sales=s, ebit=ebit, da=da, ta=ta, tl=ta - equity, equity=equity, re=ta * y.re_pct, ca=ca,
                cl=cl, cash=cash, rec=rec, inv=inv, debt=y.debt, debt_cur=debt_cur, interest=interest,
                pretax=pretax, ni=ni, ocf=ni + da - s * y.wc_drag, capex=s * y.capex_pct, gross=s * 0.35)


def _doc(cik: int, name: str, years: list[Year], unit: str, maturity: tuple[float, ...]) -> dict[str, Any]:
    """SEC-style company facts for the generated years. `maturity`: shares of the non-current debt
    due in years two to five and after, for the latest year's debt note."""
    b = FactsBuilder(cik=cik, name=name)
    first = LAST_YEAR - len(years) + 1
    fs = [_figures(y) for y in years]
    for i, v in enumerate(fs):
        other = v["cl"] - v["debt_cur"]  # payables and other short-term liabilities
        assert v["tl"] > v["debt"] + other and v["ca"] < v["ta"], f"{name} {first + i}: inconsistent drivers"
        end = date(first + i, 12, 31)
        filed = end + timedelta(days=60)
        kw = dict(filed=filed.isoformat(), accn=f"{cik:010d}-{filed.year % 100:02d}-{100 + i:06d}", unit=unit)
        e, s = end.isoformat(), date(first + i, 1, 1).isoformat()
        for tag, val in (("Assets", v["ta"]), ("AssetsCurrent", v["ca"]), ("LiabilitiesCurrent", v["cl"]),
                         ("Liabilities", v["tl"]), ("StockholdersEquity", v["equity"]),
                         ("RetainedEarningsAccumulatedDeficit", v["re"]),
                         ("CashAndCashEquivalentsAtCarryingValue", v["cash"]),
                         ("AccountsReceivableNetCurrent", v["rec"]), ("InventoryNet", v["inv"]),
                         ("LongTermDebtNoncurrent", v["debt"] - v["debt_cur"]), ("LongTermDebtCurrent", v["debt_cur"])):
            if val:
                b.add(tag, round(val), e, **kw)
        for tag, val in (("Revenues", v["sales"]), ("OperatingIncomeLoss", v["ebit"]),
                         ("InterestExpense", v["interest"]), ("DepreciationDepletionAndAmortization", v["da"]),
                         ("GrossProfit", v["gross"]), ("NetIncomeLoss", v["ni"]),
                         ("NetCashProvidedByUsedInOperatingActivities", v["ocf"]),
                         ("PaymentsToAcquirePropertyPlantAndEquipment", v["capex"])):
            b.add(tag, round(val), e, start=s, **kw)
        if i == len(fs) - 1:
            mat = "LongTermDebtMaturitiesRepaymentsOfPrincipal"
            rest = v["debt"] - v["debt_cur"]
            b.add(f"{mat}InNextTwelveMonths", round(v["debt_cur"]), e, **kw)
            for tag, share in zip(("InYearTwo", "InYearThree", "InYearFour", "InYearFive", "AfterYearFive"), maturity):
                b.add(mat + tag, round(rest * share), e, **kw)
    return b.doc


class _CaseClient:
    """Stands in for the SEC client, serving one generated company."""

    def __init__(self, cik: int, doc: dict[str, Any], sic: int, sic_description: str, name: str) -> None:
        self.cik, self.doc, self._sic, self.desc, self.name = cik, doc, sic, sic_description, name

    def company_facts(self, cik: int) -> dict[str, Any]:
        if cik != self.cik:
            raise EdgarError(f"not a practice company: CIK {cik}")
        return self.doc

    def sic(self, cik: int) -> int | None:
        return self._sic

    def submissions(self, cik: int) -> dict[str, Any]:
        return {"name": self.name, "sic": str(self._sic), "sicDescription": self.desc, "exchanges": ["Practice"]}


# -- patterns -----------------------------------------------------------------------------------
@dataclass
class Draft:
    """What a pattern produces, before the accounts are run through the pipeline."""

    name: str
    sic: int
    sic_description: str
    sector: str
    years: list[Year]
    maturity: tuple[float, ...]
    description: str
    ask: str
    call: str
    acceptable: list[str]
    why: str
    twist: str
    expected_risks: set[str]


def _grow(n: int, sales0: float, growth: list[float]) -> list[float]:
    out = [sales0]
    for g in growth[: n - 1]:
        out.append(out[-1] * (1 + g))
    return out


def _lin(n: int, a: float, b: float) -> list[float]:
    return [a + (b - a) * i / (n - 1) for i in range(n)]


def _buyout_retailer(rng: random.Random, v: dict[str, Any]) -> Draft:
    n, lbo = 7, 2  # 2019-2025; the buyout loads debt in 2021
    sales = _grow(n, v["sales0"] * rng.uniform(0.9, 1.1), [0.03, 0.02, 0.01, 0.0, -0.01, -0.025])
    margin = _lin(n, 0.075, 0.048)
    years = []
    for i, s in enumerate(sales):
        after = i >= lbo
        years.append(Year(
            sales=s, ebit_margin=margin[i], debt=s * (0.46 + 0.01 * (i - lbo) if after else 0.12),
            equity_pct=0.07 if after else 0.42, re_pct=-0.02 if after else 0.36,
            rate=0.075 + 0.003 * (i - lbo) if after else 0.05, turnover=1.35, cash_pct=0.04,
            da_pct=0.03, capex_pct=0.025 if not after else 0.017, inv_pct=0.17, rec_pct=0.02, pay_pct=0.10,
        ))
    f = [_figures(y) for y in years]
    recap = f[lbo]["debt"] - f[lbo - 1]["debt"]
    eq_drop = f[lbo - 1]["equity"] - f[lbo]["equity"]
    last = f[-1]
    cover = last["ebit"] / last["interest"]
    lev = last["debt"] / (last["ebit"] + last["da"])
    yr = LAST_YEAR - n + 1
    return Draft(
        name=v["name"], sic=v["sic"], sic_description=v["sic_description"], sector="Consumer Discretionary",
        years=years, maturity=(0.03, 0.03, 0.04, 0.75, 0.15),
        description=(f"{v['name']} runs {v['stores']} across the country. A private-equity firm bought the "
                     f"business in {yr + lbo - 1} and refinanced it in {yr + lbo}. Sales have been flat since, and "
                     "the company competes on price with online sellers."),
        ask=f"The company asks for a {m(nice(last['sales'] * 0.04))} revolving credit facility to buy stock ahead of the Christmas season.",
        call="decline", acceptable=["conditions"],
        why=(f"Debt is {lev:.1f}× EBITDA and operating profit covers interest only {cover:.1f}×, while sales and "
             "margins slip. New money would rank alongside a loan that already strains the business; the "
             "owner, not a new lender, should fund the gap."),
        twist=(f"The {m(recap)} of new borrowing in {yr + lbo} didn't buy stores or stock: equity fell by "
               f"{m(eq_drop)} the same year, because most of it was paid out to the private-equity owner as a "
               "dividend (a dividend recapitalisation). Lenders are carrying the owner's return."),
        expected_risks={"high_leverage", "thin_cover", "shrinking", "payouts"},
    )


def _cyclical(rng: random.Random, v: dict[str, Any]) -> Draft:
    n = 8  # 2018-2025: a downturn in 2020, a boom, and 2025's turn
    growth = [0.04, -0.13, 0.15, 0.14, 0.10, 0.06, -0.10]
    sales = _grow(n, v["sales0"] * rng.uniform(0.9, 1.1), growth)
    margin = [0.080, 0.085, 0.048, 0.10, 0.13, 0.15, 0.155, 0.115]
    debt0 = sales[0] * 0.30
    years = [Year(sales=s, ebit_margin=margin[i], debt=debt0 * (1 + 0.03 * i), equity_pct=0.40, re_pct=0.32,
                  rate=0.05, turnover=0.95, cash_pct=0.07, da_pct=0.04, capex_pct=0.05, inv_pct=0.16,
                  rec_pct=0.15, pay_pct=0.10) for i, s in enumerate(sales)]
    f = [_figures(y) for y in years]
    fall = 1 - f[2]["ebit"] / f[1]["ebit"]  # 2020's fall in operating profit
    last = f[-1]
    ebit_down = last["ebit"] * (1 - fall)
    lev_now = last["debt"] / (last["ebit"] + last["da"])
    lev_down = last["debt"] / (ebit_down + last["da"])
    peak = max(margin)
    avg = sum(margin[:-2]) / (n - 2)
    return Draft(
        name=v["name"], sic=v["sic"], sic_description=v["sic_description"], sector="Industrials",
        years=years, maturity=(0.15, 0.15, 0.15, 0.15, 0.40),
        description=(f"{v['name']} makes {v['product']} for {v['customers']}. Orders follow the economic cycle. "
                     f"After a strong run since {LAST_YEAR - 5}, the order book shrank through {LAST_YEAR}."),
        ask=f"The company asks for a {m(nice(last['sales'] * 0.08))} five-year term loan to fund a new production line.",
        call="conditions", acceptable=["lend"],
        why=(f"Today's figures look comfortable (debt {lev_now:.1f}× EBITDA), but they rest on margins near the top "
             f"of the cycle: {peak:.1%} at the peak against {avg:.1%} on average before it. Lend, but size the loan "
             "and the leverage covenant for a downturn, with amortisation and security over the new line."),
        twist=(f"In {LAST_YEAR - 5} operating profit fell {fall:.0%} in a single year. The same fall from {LAST_YEAR}'s "
               f"level would take debt to {lev_down:.1f}× EBITDA and interest cover to "
               f"{ebit_down / last['interest']:.1f}×. The {LAST_YEAR} drop in sales is the start of that pattern."),
        expected_risks={"cyclical_peak", "shrinking"},
    )


def _refinancing_wall(rng: random.Random, v: dict[str, Any]) -> Draft:
    n = 6  # 2020-2025
    sales = _grow(n, v["sales0"] * rng.uniform(0.9, 1.1), [0.03] * 5)
    years = []
    for i, s in enumerate(sales):
        last = i == n - 1
        years.append(Year(sales=s, ebit_margin=v["margin"], debt=s * 0.74, equity_pct=v["equity"], re_pct=0.05,
                          rate=0.032, turnover=v["turnover"], cash_pct=0.035, da_pct=0.05, capex_pct=0.045,
                          inv_pct=v["inv"], rec_pct=0.10, pay_pct=0.08, cur_share=0.42 if last else 0.04))
    f = [_figures(y) for y in years]
    last = f[-1]
    rest = last["debt"] - last["debt_cur"]
    due_2y = last["debt_cur"] + rest * 0.48
    new_interest = last["debt"] * 0.08
    return Draft(
        name=v["name"], sic=v["sic"], sic_description=v["sic_description"], sector=v["sector"],
        years=years, maturity=(0.48, 0.10, 0.07, 0.05, 0.30),
        description=(f"{v['name']} {v['business']}. Demand is steady and prices rise with inflation. Most of its "
                     f"debt is bonds issued in {LAST_YEAR - 7}, when interest rates were low."),
        ask=f"The company asks for a {m(nice(last['debt_cur']))} loan to repay the bonds that fall due in {LAST_YEAR + 1}.",
        call="conditions", acceptable=["decline"],
        why=(f"The business is sound, but {m(due_2y)} of debt falls due by {LAST_YEAR + 2} against {m(last['cash'])} "
             "of cash, and leverage is already above 4×. Lend only secured, with amortisation and a leverage "
             "covenant, sized for interest at today's rates."),
        twist=(f"The bonds were issued at about 3%. Refinanced at about 8%, the interest bill rises from "
               f"{m(last['interest'])} to {m(new_interest)} a year, and operating profit would cover it "
               f"{last['ebit'] / new_interest:.1f}× instead of {last['ebit'] / last['interest']:.1f}×."),
        expected_risks={"refinancing", "tight_liquidity", "high_leverage"},
    )


def _cash_burn(rng: random.Random, v: dict[str, Any]) -> Draft:
    n = 5  # 2021-2025
    sales = _grow(n, v["sales0"] * rng.uniform(0.9, 1.1), [0.80, 0.60, 0.45, 0.35])
    margin = _lin(n, -0.45, -0.17)
    cash = _lin(n, 0.62, 0.20)
    years = [Year(sales=s, ebit_margin=margin[i], debt=s * (0.5 if i else 0.6), equity_pct=_lin(n, 0.62, 0.32)[i],
                  re_pct=_lin(n, -0.40, -0.90)[i], rate=0.06, turnover=_lin(n, 0.45, 0.75)[i],
                  cash_pct=cash[i], da_pct=0.08, capex_pct=_lin(n, 0.18, 0.10)[i], inv_pct=v["inv"],
                  rec_pct=0.04, pay_pct=0.08, wc_drag=0.02) for i, s in enumerate(sales)]
    f = [_figures(y) for y in years]
    last = f[-1]
    burn = last["capex"] - last["ocf"]
    months = last["cash"] / burn * 12
    return Draft(
        name=v["name"], sic=v["sic"], sic_description=v["sic_description"], sector=v["sector"],
        years=years, maturity=(0.10, 0.60, 0.10, 0.10, 0.10),
        description=(f"{v['name']} {v['business']}. Sales have grown fast every year, funded by venture "
                     "investors and convertible notes. It expects to break even in two to three years."),
        ask=f"The company asks for a {m(nice(last['sales'] * 0.15))} loan to fund {v['use']}.",
        call="decline", acceptable=["conditions"],
        why=(f"The business lost {m(-last['ebit'])} at the operating level in {LAST_YEAR} and used {m(burn)} of cash: "
             "there are no earnings to pay interest from, so repayment depends on investors, not the business. "
             "That's equity risk, not lending risk."),
        twist=(f"Cash at the end of {LAST_YEAR} covers about {months:.0f} months of {LAST_YEAR}'s cash burn. Unless "
               "investors put in more money before then, the loan would be repaid from a fundraising that "
               "hasn't happened."),
        expected_risks={"cash_burn", "thin_cover", "high_leverage"},
    )


def _steady(rng: random.Random, v: dict[str, Any]) -> Draft:
    n, dip = 8, 4  # 2018-2025; a one-off dip in 2022
    growth = [0.04, 0.04, 0.05, -0.07, 0.13, 0.04, 0.04]
    sales = _grow(n, v["sales0"] * rng.uniform(0.9, 1.1), growth)
    margin = [v["margin"]] * n
    margin[dip] = v["margin"] * 0.4
    years = [Year(sales=s, ebit_margin=margin[i], debt=s * 0.12, equity_pct=0.60, re_pct=0.50, rate=0.045,
                  turnover=1.0, cash_pct=0.12, da_pct=0.04, capex_pct=0.04, inv_pct=v["inv"], rec_pct=0.12,
                  pay_pct=0.08) for i, s in enumerate(sales)]
    f = [_figures(y) for y in years]
    worst = min(x["ebit"] / x["interest"] for x in f)
    last = f[-1]
    return Draft(
        name=v["name"], sic=v["sic"], sic_description=v["sic_description"], sector="Consumer Staples" if v["staples"] else "Materials",
        years=years, maturity=(0.10, 0.10, 0.10, 0.10, 0.50),
        description=(f"{v['name']} {v['business']}, with long-standing customers on multi-year contracts. In "
                     f"{LAST_YEAR - n + 1 + dip} a fire closed its main plant for four months; insurance paid out "
                     "the following year."),
        ask=f"The company asks for a {m(nice(last['sales'] * 0.06))} five-year loan to build a warehouse.",
        call="lend", acceptable=["conditions"],
        why=(f"Debt is a fraction of earnings, cash flow is steady, and profit covered interest at least {worst:.0f}× "
             "in every year, the fire year included. A standard loan is well covered."),
        twist=(f"There isn't one. The {LAST_YEAR - n + 1 + dip} dip was the fire, and the business recovered in a year. "
               "The trap is reading one bad year as a trend and declining a sound borrower."),
        expected_risks=set(),
    )


PATTERNS: dict[str, tuple[str, Callable[[random.Random, dict[str, Any]], Draft]]] = {
    "buyout_retailer": ("Buyout-loaded retailer", _buyout_retailer),
    "cyclical": ("Cyclical manufacturer entering a downturn", _cyclical),
    "refinancing": ("Refinancing wall", _refinancing_wall),
    "cash_burn": ("Cash-burning growth company", _cash_burn),
    "steady": ("Steady, low-debt business", _steady),
}

# Two made-up companies per pattern. Ids are neutral, so the address gives nothing away.
CASES: list[tuple[str, str, dict[str, Any]]] = [
    ("c1", "buyout_retailer", dict(name="Harrow & Finch Stores", industry="Department stores", sic=5311, sic_description="Retail-department stores",
                                   sales0=1.6e9, stores="62 department stores")),
    ("c2", "steady", dict(name="Whitcombe Speciality Chemicals", industry="Speciality chemicals", sic=2860, sic_description="Industrial organic chemicals",
                          sales0=420e6, margin=0.14, inv=0.12, staples=False,
                          business="makes coatings and adhesives for packaging makers")),
    ("c3", "refinancing", dict(name="Ashdown Packaging", industry="Packaging", sic=2650, sic_description="Converted paper & paperboard prods",
                               sales0=900e6, margin=0.125, turnover=0.95, inv=0.10, equity=0.12, sector="Materials",
                               business="makes cardboard boxes and food trays for supermarkets")),
    ("c4", "cash_burn", dict(name="Voltway Charging", industry="Electric-vehicle charging", sic=7389, sic_description="Services-business services, NEC",
                             sales0=60e6, inv=0.03, sector="Industrials",
                             business="installs and runs electric-vehicle chargers in car parks",
                             use="2,000 new chargers")),
    ("c5", "cyclical", dict(name="Calder Machine Tools", industry="Machine tools", sic=3541, sic_description="Machine tools, metal cutting types",
                            sales0=700e6, product="cutting and milling machines", customers="car and aerospace suppliers")),
    ("c6", "refinancing", dict(name="Fernlea Care Homes", industry="Care homes", sic=8051, sic_description="Services-skilled nursing care facilities",
                               sales0=520e6, margin=0.13, turnover=0.80, inv=0.0, equity=0.22, sector="Health Care",
                               business="runs 85 care homes for older people, paid by local councils and families")),
    ("c7", "cyclical", dict(name="Penrith Axle & Drive", industry="Vehicle parts", sic=3714, sic_description="Motor vehicle parts & accessories",
                            sales0=1.1e9, product="axles and drive shafts", customers="truck and bus makers")),
    ("c8", "steady", dict(name="Mill Lane Bakeries", industry="Bakeries", sic=2050, sic_description="Bakery products",
                          sales0=310e6, margin=0.11, inv=0.05, staples=True,
                          business="bakes bread and rolls for supermarkets and sandwich makers")),
    ("c9", "cash_burn", dict(name="Pantry Run", industry="Meal-kit delivery", sic=5961, sic_description="Retail-catalog & mail-order houses",
                             sales0=80e6, inv=0.06, sector="Consumer Discretionary",
                             business="delivers meal kits to homes by subscription", use="a second packing centre")),
    ("c10", "buyout_retailer", dict(name="Brockwell Home & Garden", industry="DIY and garden retail", sic=5211,
                                    sic_description="Retail-lumber & other building materials dealers",
                                    sales0=1.1e9, stores="140 DIY and garden stores")),
]


# -- risks from the figures --------------------------------------------------------------------
def _metric(profile: dict[str, Any], key: str) -> float | None:
    return next((x["value"] for x in profile["metrics"] if x["key"] == key), None)


def risk_findings(profile: dict[str, Any]) -> dict[str, tuple[bool, str]]:
    """For each risk on the checklist: whether the figures show it, and the figures that say so."""
    ys = [y["values"] for y in profile["years"]]
    yrs = [y["fiscal_year"] for y in profile["years"]]
    v, prev = ys[-1], ys[-2]
    ebitda = v["ebit"] + v.get("d_and_a", 0.0)
    lev = v["total_debt"] / ebitda if ebitda > 0 else None
    cover = v["ebit"] / v["interest_expense"] if v.get("interest_expense") else None
    wall = profile.get("maturities") or {}
    share = wall.get("share_2y")
    cr = v["current_assets"] / v["current_liabilities"]
    fcf = v["operating_cash_flow"] - v.get("capex", 0.0)
    margins = [y["ebit"] / y["sales"] for y in ys]
    m3 = margins[-4] if len(margins) >= 4 else margins[0]
    shrinking = v["sales"] < prev["sales"] or margins[-1] < m3 - 0.02
    earlier = margins[:-2]
    avg = sum(earlier) / len(earlier)
    recent = max(margins[-3:])
    peak = avg > 0 and recent > 1.4 * avg
    payout = next((i for i in range(1, len(ys))
                   if ys[i]["total_debt"] > 1.5 * ys[i - 1]["total_debt"]
                   and ys[i]["book_equity"] < 0.7 * ys[i - 1]["book_equity"]), None)
    year = yrs[-1]
    return {
        "high_leverage": (lev is None or lev > 4.0,
                          f"Debt is {lev:.1f}× EBITDA in {year}." if lev is not None
                          else f"EBITDA was negative in {year}, so debt can't be paid from earnings."),
        "thin_cover": (cover is None or cover < 2.5,
                       f"Operating profit covers interest {cover:.1f}× in {year}." if cover is not None and cover > 0
                       else f"An operating loss in {year}: interest isn't covered at all."),
        "refinancing": (share is not None and share >= 0.5,
                        f"{share:.0%} of scheduled debt falls due by {year + 2}." if share is not None
                        else "No debt maturity table."),
        "tight_liquidity": (cr < 1.0, f"Short-term assets cover short-term obligations {cr:.1f}× in {year}."),
        "cash_burn": (fcf < 0, f"Free cash flow was {m(fcf)} in {year}."),
        "shrinking": (shrinking, f"Sales {'fell' if v['sales'] < prev['sales'] else 'rose'} "
                                 f"{abs(v['sales'] / prev['sales'] - 1):.0%} in {year}; the operating margin is "
                                 f"{margins[-1]:.1%} against {m3:.1%} three years earlier."),
        "cyclical_peak": (peak, f"Recent margins reached {recent:.1%}, against {avg:.1%} on average before."
                          if avg > 0 else "No profitable years to compare against: margins have always been negative."),
        "payouts": (payout is not None,
                    f"In {yrs[payout]} debt rose {ys[payout]['total_debt'] / ys[payout - 1]['total_debt']:.1f}× while "
                    f"equity fell {1 - ys[payout]['book_equity'] / ys[payout - 1]['book_equity']:.0%}."
                    if payout is not None else "No year where debt jumped while equity fell."),
    }


# -- build ---------------------------------------------------------------------------------------
def build_case(case_id: str, pattern: str, variant: dict[str, Any]) -> dict[str, Any]:
    label, make = PATTERNS[pattern]
    draft = make(random.Random(f"{case_id}:{pattern}"), variant)
    cik = 9_800_000 + int(case_id[1:])
    profiles = {}
    for cur in CURRENCIES:
        doc = _doc(cik, draft.name, draft.years, cur, draft.maturity)
        client = _CaseClient(cik, doc, draft.sic, draft.sic_description, draft.name)
        profiles[cur] = build_profile(client, case_id.upper(), cik, no_prices, as_of=AS_OF, name=draft.name,
                                      sector=draft.sector, demo=True)
    findings = risk_findings(profiles["GBP"])
    key = sorted(r for r, (hit, _) in findings.items() if hit)
    return {
        "id": case_id,
        "name": draft.name,
        "industry": variant["industry"],
        "years": len(draft.years),
        "first_year": LAST_YEAR - len(draft.years) + 1,
        "last_year": LAST_YEAR,
        "description": draft.description,
        "ask": draft.ask,
        "answer": {
            "pattern": label,
            "call": draft.call,
            "acceptable": draft.acceptable,
            "why": draft.why,
            "twist": draft.twist,
            "key_risks": key,
            "expected_risks": sorted(draft.expected_risks),
            "findings": {r: text for r, (_, text) in findings.items()},
        },
        "profiles": profiles,
    }


def build_cases() -> list[dict[str, Any]]:
    return [build_case(cid, pattern, variant) for cid, pattern, variant in CASES]


def case_index(cases: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "cases": [{k: c[k] for k in ("id", "name", "industry", "years", "first_year", "last_year")} for c in cases],
        "risks": [{"id": r, "text": t} for r, t in RISKS],
        "calls": [{"id": c, "text": t} for c, t in CALLS],
    }
