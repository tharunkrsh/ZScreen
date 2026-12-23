"""Practice cases: ten made-up companies, each a different credit story, timed like an interview case test.

Each case is generated from seeded drivers, written as SEC-style facts and run through the same
pipeline as a real company, so the reveal shows the full analysis. Which risks count as key is
worked out from the generated figures, not declared, so the grading always matches the numbers.
Some cases turn on what the ratios can't show (a regulated income, a dying market, a deal that
hasn't happened yet), so the call can differ from the credit profile; the answer then says why.
No AI. Money in the texts is written as {m:VALUE} tokens and formatted in the browser, in
whichever currency the reader picks; each case carries a profile in pounds and one in dollars.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Callable

from .case_text import m, nice
from .demo import FactsBuilder
from .edgar import EdgarError
from .extract import PRETAX_TAGS
from .model_answers import Facts, model_answer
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
    ("cyclical_peak", "Recent profits were well above what the company normally earns"),
    ("payouts", "Borrowing has funded a payout to the owners"),
    ("slow_cash", "Customers are taking longer to pay, or stock is piling up"),
    ("one_off", "A one-off gain makes the latest profit look better than it is"),
]
CALLS: list[tuple[str, str]] = [("lend", "Lend"), ("conditions", "Lend, with conditions"), ("decline", "Decline")]


# -- accounts ---------------------------------------------------------------------------------
@dataclass
class Opening:
    """The first year's balance sheet, as shares of total assets."""

    turnover: float  # sales / total assets
    cash_pct: float
    equity_pct: float
    re_pct: float  # retained earnings


@dataclass
class Year:
    sales: float
    ebit_margin: float
    debt: float
    rate: float  # interest / debt
    da_pct: float = 0.04
    capex_pct: float = 0.04
    inv_pct: float = 0.10
    rec_pct: float = 0.10
    pay_pct: float = 0.08
    cur_share: float = 0.05  # share of debt due within a year
    payout: float = 0.0  # dividends / profit
    special: float = 0.0  # one-off dividend
    raised: float = 0.0  # new shares sold
    gain: float = 0.0  # one-off gain on property sold, inside operating profit
    sold: float = 0.0  # book value of that property


def _accounts(o: Opening, years: list[Year]) -> list[dict[str, float]]:
    """Linked accounts, so a reader can check them: each year's cash is last year's plus free cash
    flow, new borrowing, shares and property sold, less dividends; equity moves by profit, shares
    and dividends; fixed assets by capital spending less depreciation and property sold. First
    year: `o`, no dividend."""
    ta0 = years[0].sales / o.turnover
    other_ca, other_cl = ta0 * 0.03, ta0 * 0.04
    out: list[dict[str, float]] = []
    fixed = other_ltl = 0.0
    for y in years:
        s = y.sales
        ebit, da, capex, interest = s * y.ebit_margin + y.gain, s * y.da_pct, s * y.capex_pct, y.debt * y.rate
        pretax = ebit - interest
        ni = pretax * 0.75 if pretax > 0 else pretax
        rec, inv, pay, debt_cur = s * y.rec_pct, s * y.inv_pct, s * y.pay_pct, y.debt * y.cur_share
        if not out:
            cash, equity, re, dividends, raised = ta0 * o.cash_pct, ta0 * o.equity_pct, ta0 * o.re_pct, 0.0, 0.0
            ocf = ni + da
            fixed = ta0 - cash - rec - inv - other_ca
            other_ltl = ta0 - equity - y.debt - pay - other_cl
        else:
            p = out[-1]
            dividends, raised = max(ni, 0.0) * y.payout + y.special, y.raised
            # The gain is in profit, but the money arrives as the price of the property.
            ocf = ni + da - y.gain - ((rec + inv - pay) - (p["rec"] + p["inv"] - p["pay"]))
            cash = p["cash"] + ocf - capex + (y.debt - p["debt"]) + raised + y.sold + y.gain - dividends
            equity, re = p["equity"] + ni + raised - dividends, p["re"] + ni - dividends
            fixed += capex - da - y.sold
        ca, cl = cash + rec + inv + other_ca, debt_cur + pay + other_cl
        out.append(dict(sales=s, ebit=ebit, da=da, ta=ca + fixed, tl=ca + fixed - equity, equity=equity, re=re,
                        ca=ca, cl=cl, cash=cash, rec=rec, inv=inv, pay=pay, debt=y.debt, debt_cur=debt_cur,
                        interest=interest, pretax=pretax, ni=ni, ocf=ocf, capex=capex, gross=s * 0.35,
                        dividends=dividends, raised=raised, gain=y.gain, proceeds=y.sold + y.gain))
        assert min(fixed, other_ltl, cash, equity) > 0, f"year {len(out)}: inconsistent drivers"
    return out


def _doc(cik: int, name: str, fs: list[dict[str, float]], unit: str, maturity: tuple[float, ...]) -> dict[str, Any]:
    """SEC-style company facts for the generated years. `maturity`: shares of the non-current debt
    due in years two to five and after, for the latest year's debt note."""
    b = FactsBuilder(cik=cik, name=name)
    first = LAST_YEAR - len(fs) + 1
    for i, v in enumerate(fs):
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
                         ("GrossProfit", v["gross"]), ("NetIncomeLoss", v["ni"]), (PRETAX_TAGS[0], v["pretax"]),
                         ("NetCashProvidedByUsedInOperatingActivities", v["ocf"]),
                         ("PaymentsToAcquirePropertyPlantAndEquipment", v["capex"])):
            b.add(tag, round(val), e, start=s, **kw)
        if v["gain"]:
            b.add("GainLossOnSaleOfProperties", round(v["gain"]), e, start=s, **kw)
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
class After:
    """The company once the deal it asks to fund is done."""

    debt: float
    ebit: float
    ebitda: float
    interest: float


@dataclass
class Draft:
    """What a pattern produces, before the accounts are run through the pipeline."""

    name: str
    sic: int
    sic_description: str
    sector: str
    accounts: list[dict[str, float]]
    maturity: tuple[float, ...]
    description: str
    ask: str
    call: str
    acceptable: list[str]
    why: str
    twist: str
    expected_risks: set[str]
    after: After | None = None  # when the loan buys another business: leverage and cover are judged after it
    facts: dict[str, float] = field(default_factory=dict)  # for the model answer: the loan asked for, and so on


def _grow(n: int, sales0: float, growth: list[float]) -> list[float]:
    out = [sales0]
    for g in growth[: n - 1]:
        out.append(out[-1] * (1 + g))
    return out


def _lin(n: int, a: float, b: float) -> list[float]:
    return [a + (b - a) * i / (n - 1) for i in range(n)]


def _buyout_retailer(rng: random.Random, v: dict[str, Any]) -> Draft:
    n, lbo = 7, 2  # 2019-2025; the owner loads debt in 2021
    sales = _grow(n, v["sales0"] * rng.uniform(0.9, 1.1), [0.03, 0.02, 0.01, 0.0, -0.01, -0.025])
    margin = _lin(n, 0.075, 0.048)
    before, loaded = sales[0] * 0.12, sales[lbo] * 0.46
    years = []
    for i, s in enumerate(sales):
        after = i >= lbo
        years.append(Year(
            sales=s, ebit_margin=margin[i], debt=loaded if after else before,
            rate=0.075 + 0.003 * (i - lbo) if after else 0.05, da_pct=0.03, capex_pct=0.028,
            inv_pct=0.17, rec_pct=0.02, pay_pct=0.10, payout=0.0 if i == lbo else 1.0,
            special=(loaded - before) * 1.08 if i == lbo else 0.0,
        ))
    f = _accounts(Opening(turnover=1.35, cash_pct=0.05, equity_pct=0.52, re_pct=0.42), years)
    last = f[-1]
    cover = last["ebit"] / last["interest"]
    lev = last["debt"] / (last["ebit"] + last["da"])
    yr = LAST_YEAR - n + 1
    return Draft(
        name=v["name"], sic=v["sic"], sic_description=v["sic_description"], sector="Consumer Discretionary",
        accounts=f, maturity=(0.03, 0.03, 0.04, 0.75, 0.15),
        description=(f"{v['name']} runs {v['stores']} across the country. A private-equity firm bought the "
                     f"business in {yr + lbo - 1} and refinanced it in {yr + lbo}. Sales have been flat to falling "
                     "since, and the company competes on price with online sellers. Its existing lenders have "
                     "first claim on its property and stock."),
        ask=(f"The company asks for a {m(nice(last['sales'] * 0.04))} revolving credit facility to buy stock "
             f"ahead of {v['season']}."),
        call="decline", acceptable=["conditions"],
        why=(f"Debt is {lev:.1f}× EBITDA and operating profit covers interest only {cover:.1f}×, while sales and "
             "margins slip. The existing lenders already have first claim on the stock, so a new lender would be "
             "repaid after them. The owner should fund the gap. The one loan you could defend is a seasonal one: "
             "first claim on the new stock, agreed by the existing lenders, and repaid in full once it's sold."),
        twist=(f"The {m(f[lbo]['debt'] - f[lbo - 1]['debt'])} of new borrowing in {yr + lbo} didn't buy stores or "
               f"stock. The private-equity owner took {m(f[lbo]['dividends'])} as a dividend that year, more than "
               "all the new borrowing (a dividend recapitalisation). Lenders are carrying the owner's return."),
        expected_risks={"high_leverage", "thin_cover", "shrinking", "payouts"},
        facts=dict(ask=nice(last["sales"] * 0.04), dividend=f[lbo]["dividends"], dividend_year=yr + lbo),
    )


NEW_LOAN_RATE = 0.07  # the cyclical case's term loan, stated in the request


def _cyclical(rng: random.Random, v: dict[str, Any]) -> Draft:
    n = 8  # 2018-2025: a downturn in 2020, a boom, and 2025's turn
    growth = [0.04, -0.13, 0.15, 0.14, 0.10, 0.06, -0.10]
    sales = _grow(n, v["sales0"] * rng.uniform(0.9, 1.1), growth)
    margin = [0.080, 0.085, 0.048, 0.10, 0.13, 0.15, 0.155, 0.115]
    debt0 = sales[0] * 0.35
    years = [Year(sales=s, ebit_margin=margin[i], debt=debt0 * (1 + 0.03 * i), rate=0.05, da_pct=0.04,
                  capex_pct=0.055, inv_pct=0.16, rec_pct=0.15, pay_pct=0.10, payout=0.68) for i, s in enumerate(sales)]
    f = _accounts(Opening(turnover=0.95, cash_pct=0.07, equity_pct=0.40, re_pct=0.32), years)
    fall = 1 - f[2]["ebit"] / f[1]["ebit"]  # 2020's fall in operating profit
    last = f[-1]
    loan = nice(last["sales"] * 0.08)
    debt, interest = last["debt"] + loan, last["interest"] + loan * NEW_LOAN_RATE
    ebit_down = last["ebit"] * (1 - fall)
    lev_now = last["debt"] / (last["ebit"] + last["da"])
    lev_loan = debt / (last["ebit"] + last["da"])
    lev_down = debt / (ebit_down + last["da"])
    avg = sum(margin[:-2]) / (n - 2)
    return Draft(
        name=v["name"], sic=v["sic"], sic_description=v["sic_description"], sector="Industrials",
        accounts=f, maturity=(0.15, 0.15, 0.15, 0.15, 0.40),
        description=(f"{v['name']} makes {v['product']} for {v['customers']}. Orders follow the economic cycle. "
                     f"After a strong run since {LAST_YEAR - 5}, the order book shrank through {LAST_YEAR}."),
        ask=(f"The company asks for a {m(loan)} five-year term loan, at about {NEW_LOAN_RATE:.0%} interest, to fund "
             "a new production line."),
        call="conditions", acceptable=["lend"],
        why=(f"Today's figures look comfortable: debt is {lev_now:.1f}× EBITDA, or {lev_loan:.1f}× with the new loan. "
             f"But the cycle has turned. The operating margin fell from {margin[-2]:.1%} to {margin[-1]:.1%} in "
             f"{LAST_YEAR}, and averaged {avg:.1%} in the six years before the peak. Lend, but size the loan and "
             "the leverage covenant for a downturn, with regular repayments and security over the new line."),
        twist=(f"In {LAST_YEAR - 5} operating profit fell {fall:.0%} in a single year. The same fall from "
               f"{LAST_YEAR}'s level, with the new loan included, would take debt to {lev_down:.1f}× EBITDA and "
               f"interest cover to {ebit_down / interest:.1f}×. Leave the new loan out and the downturn looks "
               "milder than it is."),
        expected_risks={"cyclical_peak", "shrinking"},
        facts=dict(ask=loan, rate=NEW_LOAN_RATE, fall=fall, fall_year=LAST_YEAR - 5),
    )


OLD_RATE, TODAY_RATE = 0.032, 0.08  # the refinancing case's bonds, then and now


def _refinancing_wall(rng: random.Random, v: dict[str, Any]) -> Draft:
    n = 6  # 2020-2025
    sales = _grow(n, v["sales0"] * rng.uniform(0.9, 1.1), [0.03] * 5)
    debt = sales[-1] * 0.74  # the same bonds throughout
    years = [Year(sales=s, ebit_margin=v["margin"], debt=debt, rate=OLD_RATE, da_pct=0.05, capex_pct=0.045,
                  inv_pct=v["inv"], rec_pct=0.10, pay_pct=0.08, cur_share=0.42 if i == n - 1 else 0.0,
                  payout=0.97) for i, s in enumerate(sales)]
    f = _accounts(Opening(turnover=v["turnover"], cash_pct=0.035, equity_pct=v["equity"], re_pct=0.05), years)
    last = f[-1]
    due_later = (last["debt"] - last["debt_cur"]) * 0.48
    due_2y = last["debt_cur"] + due_later
    new_interest = due_2y * TODAY_RATE + (last["debt"] - due_2y) * OLD_RATE
    paid, earned = sum(x["dividends"] for x in f[1:]), sum(x["ni"] for x in f[1:])
    return Draft(
        name=v["name"], sic=v["sic"], sic_description=v["sic_description"], sector=v["sector"],
        accounts=f, maturity=(0.48, 0.10, 0.07, 0.05, 0.30),
        description=(f"{v['name']} {v['business']}. Demand is steady and prices rise with inflation. Its debt is "
                     f"bonds issued in {LAST_YEAR - 7}, when interest rates were low. New borrowing would cost it "
                     f"about {TODAY_RATE:.0%} today."),
        ask=f"The company asks for a {m(nice(last['debt_cur']))} loan to repay the bonds that fall due in {LAST_YEAR + 1}.",
        call="conditions", acceptable=["decline"],
        why=(f"The business is sound, but {m(due_2y)} of debt falls due by {LAST_YEAR + 2} against {m(last['cash'])} "
             f"of cash, and debt is already above 4× EBITDA. This loan only covers {LAST_YEAR + 1}: another "
             f"{m(due_later)} falls due in {LAST_YEAR + 2}. Lend only with security, a leverage covenant, a funded "
             f"plan for {LAST_YEAR + 2}, and no dividends until both years are refinanced. It paid out "
             f"{paid / earned:.0%} of its profit over the last five years ({m(paid)}) and saved little for the bonds."),
        twist=(f"The bonds cost about {OLD_RATE:.0%}. Refinancing the {m(due_2y)} due by {LAST_YEAR + 2} at about "
               f"{TODAY_RATE:.0%} takes the interest bill from {m(last['interest'])} to {m(new_interest)} a year, and "
               f"interest cover from {last['ebit'] / last['interest']:.1f}× to {last['ebit'] / new_interest:.1f}×. "
               "The later bonds keep their old rate until they fall due."),
        expected_risks={"refinancing", "tight_liquidity", "high_leverage"},
        facts=dict(ask=nice(last["debt_cur"]), old_rate=OLD_RATE, new_rate=TODAY_RATE, payout=paid / earned),
    )


def _cash_burn(rng: random.Random, v: dict[str, Any]) -> Draft:
    n = 5  # 2021-2025
    sales = _grow(n, v["sales0"] * rng.uniform(0.9, 1.1), [0.80, 0.60, 0.45, 0.35])
    margin, capex = _lin(n, -0.45, -0.17), _lin(n, 0.18, 0.10)
    years = [Year(sales=s, ebit_margin=margin[i], debt=s * (0.5 if i else 0.6), rate=0.06, da_pct=0.08,
                  capex_pct=capex[i], inv_pct=v["inv"], rec_pct=0.04, pay_pct=0.08) for i, s in enumerate(sales)]
    # Funding rounds in 2022 and 2024.
    years[1].raised, years[3].raised = nice(sales[1] * 0.8), nice(sales[3] * 0.33)
    f = _accounts(Opening(turnover=0.45, cash_pct=0.55, equity_pct=0.62, re_pct=-0.40), years)
    last = f[-1]
    burn = last["capex"] - last["ocf"]
    months = last["cash"] / burn * 12
    return Draft(
        name=v["name"], sic=v["sic"], sic_description=v["sic_description"], sector=v["sector"],
        accounts=f, maturity=(0.10, 0.60, 0.10, 0.10, 0.10),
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
        facts=dict(ask=nice(last["sales"] * 0.15)),
    )


def _steady(rng: random.Random, v: dict[str, Any]) -> Draft:
    n, dip = 8, 4  # 2018-2025; a one-off dip in 2022
    growth = [0.04, 0.04, 0.05, -0.07, 0.13, 0.04, 0.04]
    sales = _grow(n, v["sales0"] * rng.uniform(0.9, 1.1), growth)
    margin = [v["margin"]] * n
    margin[dip] = v["margin"] * 0.4
    debt0 = sales[0] * 0.13
    years = [Year(sales=s, ebit_margin=margin[i], debt=debt0 * (1 + 0.02 * i), rate=0.045, inv_pct=v["inv"],
                  rec_pct=0.12, payout=0.9) for i, s in enumerate(sales)]
    f = _accounts(Opening(turnover=1.0, cash_pct=0.07, equity_pct=0.60, re_pct=0.50), years)
    worst = min(x["ebit"] / x["interest"] for x in f)
    last, bad = f[-1], LAST_YEAR - n + 1 + dip
    return Draft(
        name=v["name"], sic=v["sic"], sic_description=v["sic_description"], sector="Materials",
        accounts=f, maturity=(0.10, 0.10, 0.10, 0.10, 0.60),
        description=(f"{v['name']} {v['business']}, with long-standing customers on multi-year contracts. In "
                     f"{bad} a fire closed one of its plants for four months. It bought in product from rivals, "
                     "at a cost, to keep its customers supplied."),
        ask=f"The company asks for a {m(nice(last['sales'] * 0.06))} five-year loan to build a warehouse.",
        call="lend", acceptable=["conditions"],
        why=(f"Debt is a fraction of earnings, cash flow is steady, and profit covered interest at least {worst:.0f}× "
             "in every year, the fire year included. A standard loan is well covered."),
        twist=(f"There isn't one. The {bad} dip was the fire, and the business recovered in a year. "
               "The trap is reading one bad year as a trend and declining a sound borrower."),
        expected_risks=set(),
        facts=dict(ask=nice(last["sales"] * 0.06), bad_index=dip, bad_year=bad),
    )


def _outgrowing_cash(rng: random.Random, v: dict[str, Any]) -> Draft:
    n = 6  # 2020-2025
    sales = _grow(n, v["sales0"] * rng.uniform(0.9, 1.1), [0.12, 0.16, 0.19, 0.21, 0.22])
    rec, inv = _lin(n, 0.125, 0.235), _lin(n, 0.12, 0.145)
    debt = [0.09, 0.085, 0.09, 0.095, 0.105, 0.125]
    years = [Year(sales=s, ebit_margin=0.062, debt=s * debt[i], rate=0.065, da_pct=0.008, capex_pct=0.010,
                  inv_pct=inv[i], rec_pct=rec[i], pay_pct=0.10, cur_share=0.25) for i, s in enumerate(sales)]
    f = _accounts(Opening(turnover=2.4, cash_pct=0.12, equity_pct=0.42, re_pct=0.34), years)
    first, last, yr = f[0], f[-1], LAST_YEAR - n + 1
    days = [x["rec"] / x["sales"] * 365 for x in f]
    ask = nice(last["sales"] * 0.06)
    freed = last["rec"] - last["sales"] * first["rec"] / first["sales"]
    used = last["capex"] - last["ocf"]
    return Draft(
        name=v["name"], sic=v["sic"], sic_description=v["sic_description"], sector="Industrials",
        accounts=f, maturity=(0.20, 0.20, 0.30, 0.20, 0.10),
        description=(f"{v['name']} sells cable, lighting and switchgear to building contractors, on credit. It has "
                     "grown quickly by winning larger contractors. Profit has risen every year, and it pays no dividend."),
        ask=f"The company asks for a {m(ask)} increase in its bank facility to support further growth.",
        call="conditions", acceptable=["decline"],
        why=(f"The business is profitable, but the growth eats cash. Profit for {LAST_YEAR} was {m(last['ni'])}, yet "
             f"the business used {m(used)} of cash, because the money is tied up in unpaid invoices and stock. "
             "Lend against the invoices themselves: up to about 80% of those less than 90 days old, so the "
             f"facility shrinks if customers stop paying. Debt would be {m(last['debt'] + ask)} with the increase, and 80% of "
             f"every invoice is {m(last['rec'] * 0.8)}, before leaving out the old ones. So the limit may come out below what "
             "it asks for. Ask for monthly lists of who owes what, a limit on any "
             "one customer, and a plan to collect faster."),
        twist=(f"Customers took about {days[0]:.0f} days to pay in {yr} and take about {days[-1]:.0f} now. If they "
               f"still paid in {days[0]:.0f}, the company would have {m(freed)} more cash, "
               f"{'more than' if freed > ask else 'close to'} the {m(ask)} it wants to borrow. Slow payment can also "
               "mean some invoices will never be paid, and then the profit isn't real either."),
        expected_risks={"cash_burn", "slow_cash"},
        facts=dict(ask=ask),
    )


def _one_off_gain(rng: random.Random, v: dict[str, Any]) -> Draft:
    n = 6  # 2020-2025; property sold in 2025
    sales = _grow(n, v["sales0"] * rng.uniform(0.9, 1.1), [0.03, 0.03, 0.04, 0.04, 0.03])
    margin = [0.108, 0.105, 0.098, 0.088, 0.078, 0.066]
    gain, sold = nice(sales[-1] * 0.075), nice(sales[-1] * 0.10)
    before, after = sales[0] * 0.80, sales[0] * 0.80 - nice(sales[-1] * 0.16)
    # Sold in December, so 2025 still bears a full year's interest on the old debt.
    rate = 0.062
    years = [Year(sales=s, ebit_margin=margin[i], debt=after if i == n - 1 else before,
                  rate=rate * before / after if i == n - 1 else rate, da_pct=0.045,
                  capex_pct=0.040, inv_pct=0.004, rec_pct=0.07, pay_pct=0.07, payout=0.0 if i == n - 1 else 1.0,
                  gain=gain if i == n - 1 else 0.0, sold=sold if i == n - 1 else 0.0) for i, s in enumerate(sales)]
    f = _accounts(Opening(turnover=0.72, cash_pct=0.025, equity_pct=0.32, re_pct=0.12), years)
    last = f[-1]
    rent = nice(last["proceeds"] * 0.075)
    own = last["ebit"] - gain
    next_interest = after * rate
    return Draft(
        name=v["name"], sic=v["sic"], sic_description=v["sic_description"], sector="Health Care",
        accounts=f, maturity=(0.05, 0.10, 0.60, 0.15, 0.10),
        description=(f"{v['name']} runs 58 care homes, paid by local councils and families. Staff wages have risen "
                     f"faster than its fees. In December {LAST_YEAR} it sold 11 of its homes to a property investor for "
                     f"{m(last['proceeds'])} and repaid some debt. It still runs those homes, and from January "
                     f"{LAST_YEAR + 1} pays {m(rent)} a year in rent for them. The chief executive calls {LAST_YEAR} "
                     "\"a record year for profit\"."),
        ask=f"The company asks for a {m(nice(last['sales'] * 0.08))} loan to refurbish its older homes.",
        call="decline", acceptable=["conditions"],
        why=(f"The record profit comes from selling property. Take out the {m(gain)} gain and operating profit is "
             f"{m(own)}, down from {m(f[-2]['ebit'])} the year before. That covers interest {own / last['interest']:.1f}×, "
             f"not the {last['ebit'] / last['interest']:.1f}× the accounts suggest, and debt is "
             f"{last['debt'] / (own + last['da']):.1f}× EBITDA. Margins have fallen every year. The company needs "
             "higher fees or lower costs before it takes on more debt. You could defend a smaller loan, secured on "
             "homes it still owns, once a year without the gain shows that profit has stopped falling."),
        twist=(f"The sale doesn't fix the problem. Repaying debt saves about {m(last['interest'] - next_interest)} of "
               f"interest a year, but the new rent costs {m(rent)}. Count the rent as a cost and operating profit is "
               f"about {m(own - rent)}, against {m(next_interest)} of interest: still only "
               f"{(own - rent) / next_interest:.1f}× cover, before the new loan. Always strip "
               "out one-offs before you judge the ratios."),
        expected_risks={"one_off", "high_leverage", "thin_cover", "shrinking"},
        facts=dict(ask=nice(last["sales"] * 0.08), rent=rent, next_interest=next_interest, sold_homes=11,
                   peak_year=LAST_YEAR - n + 1 + max(range(n - 1), key=lambda i: f[i]["ebit"])),
    )


def _regulated(rng: random.Random, v: dict[str, Any]) -> Draft:
    n = 8  # 2018-2025
    sales = _grow(n, v["sales0"] * rng.uniform(0.9, 1.1), [0.03, 0.025, 0.03, 0.03, 0.035, 0.03, 0.03])
    margin = [0.335, 0.33, 0.33, 0.335, 0.33, 0.325, 0.33, 0.33]
    debt = [sales[-1] * 2.55 * (0.97 + 0.03 * i / (n - 1)) for i in range(n)]
    years = [Year(sales=s, ebit_margin=margin[i], debt=debt[i], rate=0.040, da_pct=0.18, capex_pct=0.30, inv_pct=0.01,
                  rec_pct=0.12, pay_pct=0.09, cur_share=0.03, payout=0.25) for i, s in enumerate(sales)]
    f = _accounts(Opening(turnover=0.195, cash_pct=0.015, equity_pct=0.31, re_pct=0.20), years)
    last = f[-1]
    ask = nice(last["sales"] * 0.30)
    rab = nice(last["debt"] / 0.60)  # the regulator's value of the network
    lev = last["debt"] / (last["ebit"] + last["da"])
    lev_loan = (last["debt"] + ask) / (last["ebit"] + last["da"])
    cover_loan = last["ebit"] / (last["interest"] + ask * 0.055)
    low, high = min(margin), max(margin)
    return Draft(
        name=v["name"], sic=v["sic"], sic_description=v["sic_description"], sector="Utilities",
        accounts=f, maturity=(0.04, 0.05, 0.05, 0.06, 0.80),
        description=(f"{v['name']} is the only water supplier to 700,000 homes. A regulator sets its prices every five "
                     "years, at a level meant to cover an efficient company's running costs, investment and interest. "
                     f"Prices are set until {LAST_YEAR + 5}. The regulator values its pipes and plants at {m(rab)}, and "
                     "its loan agreements cap debt at 70% of that value. Almost all its debt is at fixed rates."),
        ask=f"The company asks for a {m(ask)} fifteen-year loan, at about 5.5% interest, to replace old water mains.",
        call="lend", acceptable=["conditions"],
        why=(f"Debt of {lev:.1f}× EBITDA would worry you at a shop or a factory. Here customers can't switch, "
             f"demand barely moves, and prices are set to cover costs. The operating margin stayed between {low:.1%} "
             f"and {high:.1%} for eight years. With the new loan, debt is {lev_loan:.1f}× EBITDA, interest cover "
             f"is still {cover_loan:.1f}×, and debt is {(last['debt'] + ask) / rab:.0%} of the network's value, under "
             "the 70% cap. The loan pays for pipes that the regulator should count when it next sets prices, if "
             "the work is in the agreed plan and done at a fair cost."),
        twist=("ZScreen's own credit profile says Weak, because it measures every company on the same scale. Rating "
               "agencies allow more debt for a regulated monopoly than for an ordinary company. Name the high "
               f"debt, then the risks the accounts can't show: a harsh price review in {LAST_YEAR + 5}, "
               "fines for poor service, or owners who borrow "
               "up to the cap to pay themselves dividends."),
        expected_risks={"high_leverage"},
        facts=dict(ask=ask, rate=0.055, network=rab, review=LAST_YEAR + 5),
    )


def _shrinking_market(rng: random.Random, v: dict[str, Any]) -> Draft:
    n, term = 8, 7  # 2018-2025; the loan asked for runs seven years
    growth = [-0.03, -0.05, -0.05, -0.06, -0.07, -0.08, -0.09]
    sales = _grow(n, v["sales0"] * rng.uniform(0.9, 1.1), growth)
    margin = [0.175, 0.175, 0.17, 0.17, 0.165, 0.165, 0.16, 0.155]
    years = [Year(sales=s, ebit_margin=margin[i], debt=sales[0] * (0.16 - 0.005 * i), rate=0.055, da_pct=0.035,
                  capex_pct=0.02, inv_pct=0.02, rec_pct=0.11, pay_pct=0.08, payout=1.12) for i, s in enumerate(sales)]
    f = _accounts(Opening(turnover=1.1, cash_pct=0.07, equity_pct=0.55, re_pct=0.45), years)
    last = f[-1]
    loan = nice(last["sales"] * 0.20)
    ebitda, debt = last["ebit"] + last["da"], last["debt"] + loan
    fall = -growth[-1]
    then_sales = last["sales"] * (1 - fall) ** term
    then_margin = margin[-1] - 0.005 * term  # half a point a year, as in the last two years
    then = then_sales * (then_margin + 0.035)
    return Draft(
        name=v["name"], sic=v["sic"], sic_description=v["sic_description"], sector="Communication Services",
        accounts=f, maturity=(0.05, 0.10, 0.30, 0.45, 0.10),
        description=(f"{v['name']} publishes 34 local newspapers. Most of its income is print sales and print "
                     "advertising. It has little debt, makes good margins and pays nearly all its spare cash to its "
                     "family owners. It says a new subscription website will replace lost print sales by "
                     f"{LAST_YEAR + 5}."),
        ask=(f"The company asks for a {m(loan)} loan to build the website. It wants seven years, with the whole amount "
             "repaid at the end."),
        call="conditions", acceptable=["decline"],
        why=(f"Today's ratios are excellent: with the new loan, debt is only {debt / ebitda:.1f}× EBITDA. The problem is "
             f"time. Sales are falling faster: {-growth[0]:.0%} in {LAST_YEAR - n + 2}, {fall:.0%} in {LAST_YEAR}. The website "
             "is a hope, not a track record. So get "
             f"repaid while the cash is there. Free cash flow was {m(last['ocf'] - last['capex'])} "
             f"in {LAST_YEAR}, enough to repay the loan in about two years if dividends stop. Lend for three years, with "
             "equal repayments and no dividends until the loan is repaid. Seven years with nothing repaid until "
             "the end should be refused."),
        twist=(f"Roll the figures forward. If sales keep falling {fall:.0%} a year and the margin keeps slipping half a "
               f"percentage point a year, EBITDA is about {m(then)} when the loan falls due in {LAST_YEAR + term}, down from "
               f"{m(ebitda)}. If it still pays its spare cash to the owners and renews its old loans "
               f"instead of repaying them, debt would be {debt / then:.1f}× EBITDA, and few lenders would "
               "refinance that. ZScreen's "
               "credit profile looks healthy because it measures the past."),
        expected_risks={"shrinking"},
        facts=dict(ask=loan, fall=fall),
    )


def _acquisition(rng: random.Random, v: dict[str, Any]) -> Draft:
    n = 6  # 2020-2025
    sales = _grow(n, v["sales0"] * rng.uniform(0.9, 1.1), [0.04, 0.05, 0.05, 0.04, 0.05])
    years = [Year(sales=s, ebit_margin=0.112, debt=sales[0] * 0.21, rate=0.05, da_pct=0.038, capex_pct=0.040,
                  inv_pct=0.08, rec_pct=0.11, pay_pct=0.09, payout=0.88) for i, s in enumerate(sales)]
    f = _accounts(Opening(turnover=1.15, cash_pct=0.06, equity_pct=0.55, re_pct=0.45), years)
    last = f[-1]
    t_sales = nice(last["sales"] * 0.42)
    t_ebit, t_da = nice(t_sales * 0.09), nice(t_sales * 0.042)
    t_ebitda = t_ebit + t_da
    price, rate = nice(t_ebitda * 12), 0.08
    saving = nice(t_sales * 0.07)
    own = last["ebit"] + last["da"]
    after = After(debt=last["debt"] + price, ebit=last["ebit"] + t_ebit, ebitda=own + t_ebitda,
                  interest=last["interest"] + price * rate)
    lev, lev_plan = after.debt / after.ebitda, after.debt / (after.ebitda + saving)
    limit = 3.0
    room = nice(limit * after.ebitda - last["debt"])
    t = v["target"]
    return Draft(
        name=v["name"], sic=v["sic"], sic_description=v["sic_description"], sector="Consumer Staples",
        accounts=f, maturity=(0.10, 0.10, 0.10, 0.60, 0.10),
        description=(f"{v['name']} bakes biscuits and cakes for supermarkets. It wants to buy {t}, which makes crisps and "
                     f"nuts. Last year {t} had sales of {m(t_sales)}, operating profit of {m(t_ebit)} and depreciation of "
                     f"{m(t_da)}, and it has no debt. Management expects to save {m(saving)} a year within two years by "
                     f"closing one factory. It says debt after the deal will be {lev_plan:.1f}× EBITDA."),
        ask=(f"The company asks for a {m(price)} loan, at about {rate:.0%} interest, to buy another business, {t}. The "
             "loan would pay the whole price."),
        call="conditions", acceptable=["decline"],
        why=(f"Judge the company after the deal, not before it. Today debt is {last['debt'] / own:.1f}× EBITDA. With the "
             f"loan and the snack maker's profit added, it is {lev:.1f}×, and interest cover falls from "
             f"{last['ebit'] / last['interest']:.0f}× to {after.ebit / after.interest:.1f}×. {v['name']} is sound, so "
             f"lend, but not the whole price, and only after seeing several years of the snack maker's accounts: one "
             f"year proves little. At {limit:.0f}× EBITDA you would lend about {m(room)}, and the owners would "
             f"put in the other {m(price - room)}. Add a covenant (a promise in the loan contract) that debt / EBITDA "
             "will fall each year, and no dividends until debt is back under 2.5×."),
        twist=(f"Management's {lev_plan:.1f}× counts savings that haven't happened yet. Without them it is {lev:.1f}×. "
               f"The snack maker's operating profit of {m(t_ebit)} doesn't even cover the {m(price * rate)} of yearly interest on the "
               f"loan that buys it: the price is {price / t_ebitda:.0f}× its EBITDA. ZScreen's credit profile "
               "looks healthy because it reads today's accounts, before the deal."),
        expected_risks={"high_leverage", "thin_cover"},
        after=after,
        facts=dict(ask=price, room=room, rate=rate, t_ebit=t_ebit, t_da=t_da, saving=saving, lev_full=lev,
                   cover_full=after.ebit / after.interest),
    )


PATTERNS: dict[str, tuple[str, Callable[[random.Random, dict[str, Any]], Draft]]] = {
    "buyout_retailer": ("Buyout-loaded retailer", _buyout_retailer),
    "cyclical": ("Cyclical manufacturer entering a downturn", _cyclical),
    "refinancing": ("Refinancing wall", _refinancing_wall),
    "cash_burn": ("Cash-burning growth company", _cash_burn),
    "steady": ("Steady, low-debt business", _steady),
    "outgrowing_cash": ("Growing faster than its cash", _outgrowing_cash),
    "one_off_gain": ("Profit flattered by a one-off gain", _one_off_gain),
    "regulated": ("Regulated monopoly with high debt", _regulated),
    "shrinking_market": ("Good ratios, shrinking market", _shrinking_market),
    "acquisition": ("Takeover paid for with debt", _acquisition),
}

# One made-up company per story. Ids are neutral, so the address gives nothing away. c6 to c10 were
# second companies on the first five stories; their ids aren't reused, because a reader's saved
# answer is kept in the browser under the id.
CASES: list[tuple[str, str, dict[str, Any]]] = [
    ("c1", "buyout_retailer", dict(name="Harrow & Finch Stores", industry="Department stores", sic=5311, sic_description="Retail-department stores",
                                   sales0=1.6e9, stores="62 department stores", season="Christmas")),
    ("c2", "steady", dict(name="Whitcombe Speciality Chemicals", industry="Speciality chemicals", sic=2860, sic_description="Industrial organic chemicals",
                          sales0=420e6, margin=0.14, inv=0.12,
                          business="makes coatings and adhesives for packaging makers")),
    ("c3", "refinancing", dict(name="Ashdown Packaging", industry="Packaging", sic=2650, sic_description="Converted paper & paperboard prods",
                               sales0=900e6, margin=0.125, turnover=0.80, inv=0.10, equity=0.15, sector="Materials",
                               business="makes cardboard boxes and food trays for supermarkets")),
    ("c11", "outgrowing_cash", dict(name="Tarnbrook Electrical Supplies", industry="Electrical wholesale", sic=5063,
                                    sic_description="Wholesale-electrical apparatus & equipment, wiring supplies",
                                    sales0=190e6)),
    ("c4", "cash_burn", dict(name="Voltway Charging", industry="Electric-vehicle charging", sic=7389, sic_description="Services-business services, NEC",
                             sales0=60e6, inv=0.03, sector="Industrials",
                             business="installs and runs electric-vehicle chargers in car parks",
                             use="2,000 new chargers")),
    ("c13", "regulated", dict(name="Lowmoor Water", industry="Water supply", sic=4941, sic_description="Water supply", sales0=210e6)),
    ("c5", "cyclical", dict(name="Calder Machine Tools", industry="Machine tools", sic=3541, sic_description="Machine tools, metal cutting types",
                            sales0=700e6, product="cutting and milling machines", customers="car and aerospace suppliers")),
    ("c12", "one_off_gain", dict(name="Ellerdine Care", industry="Care homes", sic=8051, sic_description="Services-skilled nursing care facilities",
                                 sales0=280e6)),
    ("c15", "acquisition", dict(name="Penhallow Biscuits", industry="Biscuits and cakes", sic=2050, sic_description="Bakery products",
                                sales0=330e6, target="Orchard Row Snacks")),
    ("c14", "shrinking_market", dict(name="Eastvale Newspapers", industry="Local newspapers", sic=2711,
                                     sic_description="Newspapers: publishing or publishing & printing", sales0=230e6)),
]


# -- risks from the figures --------------------------------------------------------------------
def _metric(profile: dict[str, Any], key: str) -> float | None:
    return next((x["value"] for x in profile["metrics"] if x["key"] == key), None)


def risk_findings(profile: dict[str, Any], after: After | None = None) -> dict[str, tuple[bool, str]]:
    """For each risk on the checklist: whether the figures show it, and the figures that say so.
    Debt and interest cover are judged without a one-off gain, and after the deal when there is one."""
    ys = [y["values"] for y in profile["years"]]
    yrs = [y["fiscal_year"] for y in profile["years"]]
    v, prev = ys[-1], ys[-2]
    gain = v.get("one_off_gain", 0.0)
    ebit = v["ebit"] - gain
    ebitda = ebit + v.get("d_and_a", 0.0)
    lev = v["total_debt"] / ebitda if ebitda > 0 else None
    cover = ebit / v["interest_expense"] if v.get("interest_expense") else None
    wall = profile.get("maturities") or {}
    share = wall.get("share_2y")
    cr = v["current_assets"] / v["current_liabilities"]
    fcf = v["operating_cash_flow"] - v.get("capex", 0.0)
    margins = [(y["ebit"] - y.get("one_off_gain", 0.0)) / y["sales"] for y in ys]
    m3 = margins[-4] if len(margins) >= 4 else margins[0]
    shrinking = v["sales"] < prev["sales"] or margins[-1] < m3 - 0.02
    earlier = margins[:-2]
    avg = sum(earlier) / len(earlier)
    recent = max(margins[-3:])
    peak = avg > 0 and recent > 1.4 * avg
    payout = next((i for i in range(1, len(ys))
                   if ys[i]["total_debt"] > 1.5 * ys[i - 1]["total_debt"]
                   and ys[i]["book_equity"] < 0.7 * ys[i - 1]["book_equity"]
                   and ys[i]["dividends"] > max(ys[i]["fcf"], 0)), None)
    year = yrs[-1]
    paid = sum(y["dividends"] for y in ys[1:])
    earned = sum(y["fcf"] for y in ys[1:])
    top = margins.index(recent)
    if payout is not None:
        payout_text = (f"In {yrs[payout]} debt rose {ys[payout]['total_debt'] / ys[payout - 1]['total_debt']:.1f}× and "
                       f"{m(ys[payout]['dividends'])} was paid to the owners.")
    elif not paid:
        payout_text = "No dividends were paid."
    else:
        payout_text = (f"Dividends since {yrs[1]} came to {m(paid)}, "
                       + ("within" if paid <= earned else "above") + f" free cash flow of {m(earned)}.")
    lev_text = (f"Debt is {lev:.1f}× EBITDA in {year}." if lev is not None
                else f"EBITDA was negative in {year}, so debt can't be paid from earnings.")
    cover_text = (f"Operating profit covers interest {cover:.1f}× in {year}." if cover is not None and cover > 0
                  else f"An operating loss in {year}: interest isn't covered at all.")
    if after:
        lev_text = f"Debt is {lev:.1f}× EBITDA in {year}, but {after.debt / after.ebitda:.1f}× after the deal."
        cover_text = (f"Operating profit covers interest {cover:.1f}× in {year}, but "
                      f"{after.ebit / after.interest:.1f}× after the deal.")
        lev, cover = after.debt / after.ebitda, after.ebit / after.interest
    elif gain:
        lev_text = (f"Debt is {v['total_debt'] / (ebitda + gain):.1f}× EBITDA in {year} as reported, but {lev:.1f}× "
                    "without the gain.")
        cover_text = (f"Operating profit covers interest {v['ebit'] / v['interest_expense']:.1f}× in {year} as reported, "
                      f"but {cover:.1f}× without the gain.")
    without = " without the gain" if gain else ""

    def days(y: dict[str, float], key: str) -> float:
        return y.get(key, 0.0) / y["sales"] * 365

    then = ys[-4]
    owed, owed_then, stock, stock_then = (days(v, "receivables"), days(then, "receivables"),
                                          days(v, "inventory"), days(then, "inventory"))
    slow = owed + stock > 1.2 * (owed_then + stock_then)
    slow_text = f"Customers owe {owed:.0f} days of sales in {year}, against {owed_then:.0f} in {yrs[-4]}"
    slow_text += f"; stock is {stock:.0f} days of sales, against {stock_then:.0f}." if stock else "."
    return {
        "high_leverage": (lev is None or lev > 4.0, lev_text),
        "thin_cover": (cover is None or cover < 2.5, cover_text),
        "refinancing": (share is not None and share >= 0.5,
                        f"{share:.0%} of scheduled debt falls due by {year + 2}." if share is not None
                        else "No debt maturity table."),
        "tight_liquidity": (cr < 1.0, f"Short-term assets cover short-term obligations {cr:.1f}× in {year}."),
        "cash_burn": (fcf < 0, f"Free cash flow was {m(fcf)} in {year}."),
        "shrinking": (shrinking, f"Sales {'fell' if v['sales'] < prev['sales'] else 'rose'} "
                                 f"{abs(v['sales'] / prev['sales'] - 1):.0%} in {year}; the operating margin{without} is "
                                 f"{margins[-1]:.1%}, against {m3:.1%} three years earlier."),
        "cyclical_peak": (peak, f"The operating margin reached {recent:.1%} in {yrs[top]}, against {avg:.1%} on "
                                f"average over {yrs[0]} to {yrs[-3]}." if avg > 0
                          else "No profitable years to compare against: margins have always been negative."),
        "payouts": (payout is not None, payout_text),
        "slow_cash": (slow, slow_text),
        "one_off": (gain > 0.2 * v["ebit"] > 0,
                    f"{m(gain)} of {year}'s {m(v['ebit'])} operating profit is a gain on property sold." if gain
                    else "No one-off gain in the accounts."),
    }


# -- build ---------------------------------------------------------------------------------------
def build_case(case_id: str, pattern: str, variant: dict[str, Any]) -> dict[str, Any]:
    label, make = PATTERNS[pattern]
    draft = make(random.Random(f"{case_id}:{pattern}"), variant)
    cik = 9_800_000 + int(case_id[1:])
    profiles = {}
    for cur in CURRENCIES:
        doc = _doc(cik, draft.name, draft.accounts, cur, draft.maturity)
        client = _CaseClient(cik, doc, draft.sic, draft.sic_description, draft.name)
        profiles[cur] = build_profile(client, case_id.upper(), cik, no_prices, as_of=AS_OF, name=draft.name,
                                      sector=draft.sector, demo=True)
        # These aren't read from real filings; the cases show them so that cash can be followed from
        # one year to the next.
        for y, a in zip(profiles[cur]["years"], draft.accounts):
            y["values"].update(dividends=round(a["dividends"]), equity_raised=round(a["raised"]),
                               one_off_gain=round(a["gain"]), asset_sales=round(a["proceeds"]))
    findings = risk_findings(profiles["GBP"], draft.after)
    key = sorted(r for r, (hit, _) in findings.items() if hit)
    last = draft.accounts[-1]
    due = [last["debt_cur"], *((last["debt"] - last["debt_cur"]) * share for share in draft.maturity)]
    return {
        "id": case_id,
        "name": draft.name,
        "industry": variant["industry"],
        "years": len(draft.accounts),
        "first_year": LAST_YEAR - len(draft.accounts) + 1,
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
            "model": model_answer(pattern, Facts(draft.accounts, due, LAST_YEAR, draft.facts)),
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
