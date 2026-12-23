"""A one-page model answer for each practice case: the credit memo a strong candidate could write.

Every memo has the same six headings, so a reader can compare their own notes with it. Figures are
worked out here from the case's accounts, never typed in. Where a memo needs something the case
doesn't give (an interest rate, a covenant level), it says it is an assumption or a proposal.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from .case_text import m, nice

TITLES = ("Recommendation", "The business", "The figures", "Main risks", "Terms", "How the loan gets repaid")
NO_TITLES = (*TITLES[:4], "What would change the answer", TITLES[5])  # when the answer is no
TAX = 0.25


@dataclass
class Facts:
    """What a memo can draw on."""

    accounts: list[dict[str, float]]
    due: list[float]  # debt due in each of the next five years, then after
    year: int  # the latest accounts
    x: dict[str, float]  # figures stated in the case, such as the loan asked for

    @property
    def last(self) -> dict[str, float]:
        return self.accounts[-1]

    @property
    def ebitda(self) -> float:
        return self.last["ebit"] + self.last["da"]

    @property
    def fcf(self) -> float:
        return self.last["ocf"] - self.last["capex"]


Memo = tuple[tuple[str, ...], list[list[str]]]


def _buyout_retailer(c: Facts) -> Memo:
    v, ask = c.last, c.x["ask"]
    room = 1 - v["interest"] / v["ebit"]
    return NO_TITLES, [
        [f"Decline the {m(ask)} facility. The company already owes more than its profit can support, and we would be "
         "repaid after its existing lenders."],
        ["A chain of 62 department stores, owned by a private-equity firm. Sales are flat to falling and online sellers "
         "compete on price, so it can't easily raise prices to rebuild its margin."],
        [f"Debt is {m(v['debt'])}, or {v['debt'] / c.ebitda:.1f}× EBITDA. With our facility fully used it would be "
         f"{(v['debt'] + ask) / c.ebitda:.1f}×. Operating profit covers interest {v['ebit'] / v['interest']:.1f}×. Free cash "
         f"flow was {m(c.fcf)}, so the company could repay only {c.fcf / v['debt']:.0%} of its debt in a year. It held {m(v['cash'])} of cash, but "
         "that was just after Christmas, when a shop has the most."],
        [f"Profit: a {room:.0%} fall in operating profit would leave interest uncovered, and the operating margin has "
         "fallen every year.",
         "Our place in the queue: existing lenders have first claim on the property and the stock.",
         f"The owner: it took {m(c.x['dividend'])} out in {c.x['dividend_year']:.0f}, paid for with new debt. It could do so again.",
         f"Refinancing: {m(c.due[4])} falls due in {c.year + 5}, which this company couldn't refinance on today's figures."],
        [f"The owner puts in the {m(ask)} itself.",
         "Or a smaller loan for this season only: we get first claim on the new stock, the existing lenders agree to that in "
         "writing, we lend no more than half of what the stock cost, it is repaid by the end of January, and no dividends "
         "are paid while we are owed money."],
        ["First: Christmas sales. One poor season would be enough to stop that.",
         "Second: selling the stock ourselves. The existing lenders would be paid from it first, so we have no real second "
         "way out. That settles it."],
    ]


def _steady(c: Facts) -> Memo:
    v, loan, bad = c.last, c.x["ask"], c.accounts[int(c.x["bad_index"])]
    rate = 0.06
    debt, interest, repay = v["debt"] + loan, v["interest"] + loan * rate, loan / 5
    bad_ebitda = bad["ebit"] + bad["da"]
    both = repay + c.due[1]  # our repayment and the old debt due, from the second year
    free = c.fcf - loan * rate * (1 - TAX) - both  # what is left for dividends
    return TITLES, [
        [f"Lend the full {m(loan)} over five years, on standard terms."],
        ["A maker of coatings and adhesives for packaging companies. Customers are long-standing and on multi-year "
         "contracts, so sales are easier to predict than for most manufacturers."],
        [f"With the loan, debt is {m(debt)}, only {debt / c.ebitda:.1f}× EBITDA. At an assumed {rate:.0%} rate, operating profit "
         f"covers interest {v['ebit'] / interest:.0f}×. Free cash flow was {m(c.fcf)}, against yearly repayments of {m(repay)}."],
        [f"Another shutdown like {c.x['bad_year']:.0f}: if that year's profit came again with the new loan in place, debt would "
         f"be {debt / bad_ebitda:.1f}× EBITDA and interest cover {bad['ebit'] / interest:.0f}×. We would still be paid.",
         f"Dividends: they took {m(v['dividends'])} of the {m(c.fcf)} free cash flow. From {c.year + 2}, old and new debt together "
         f"need {m(both)} a year, so dividends must fall by about {1 - free / v['dividends']:.0%} unless old loans are renewed.",
         "Customers: we don't know how much depends on the largest few. Ask for the top five and when their contracts end."],
        [f"{m(loan)} over five years, repaid in equal yearly amounts.",
         "Covenants (promises in the loan contract): debt below 2.5× EBITDA and interest cover above 4×. Even the fire year "
         "would have passed both.",
         "Dividends only after that year's repayment has been made. Proof of fire and lost-profit insurance before we lend."],
        [f"First: free cash flow. Before dividends, it is about {c.fcf / both:.0f} times the repayments on old and new debt.",
         "Second: with so little debt, another bank would probably refinance the loan. We could also take first claim on the "
         "new warehouse."],
    ]


def _refinancing_wall(c: Facts) -> Memo:
    v, ask, old, new = c.last, c.x["ask"], c.x["old_rate"], c.x["new_rate"]
    due2 = c.due[0] + c.due[1]
    interest = due2 * new + (v["debt"] - due2) * old
    after = c.fcf - (interest - v["interest"]) * (1 - TAX)  # free cash flow once both years are at the new rate
    limit = 5.0
    return TITLES, [
        [f"Lend the {m(ask)}, but only with funding for the {c.year + 2} bonds agreed at the same time, first claim on assets, "
         "and no dividends."],
        ["A maker of cardboard boxes and food trays for supermarkets. Demand is steady and prices rise with inflation. The "
         "business isn't the problem: the timing of its debt is."],
        [f"Debt is {m(v['debt'])}, or {v['debt'] / c.ebitda:.1f}× EBITDA. {m(due2)} falls due within two years, against "
         f"{m(v['cash'])} of cash. Interest cover is {v['ebit'] / v['interest']:.1f}× today, and {v['ebit'] / interest:.1f}× once "
         f"those bonds are replaced at {new:.0%}."],
        [f"The second wall: we repay {c.year + 1}'s bonds, then the company can't replace {m(c.due[1])} in {c.year + 2}. We "
         "would then be owed money by a company that has run out of it.",
         f"Dividends: it paid out {c.x['payout']:.0%} of its profit and saved almost nothing for bonds it knew were coming.",
         f"Higher interest: free cash flow drops from {m(c.fcf)} to about {m(after)} a year, before any dividend."],
        [f"{m(ask)} over five years, paid out only when the {c.year + 2} funding is signed.",
         f"No dividends until both years are refinanced. That keeps about {m(2 * after)} over two years, "
         f"{2 * after / c.due[1]:.0%} of what is due in {c.year + 2}. After that, spare cash repays our loan.",
         f"Covenant: debt below {limit:.0f}× EBITDA now, falling to 4× by {c.year + 3}. EBITDA could fall "
         f"{1 - v['debt'] / limit / c.ebitda:.0%} before it breaks the first limit.",
         "First claim on the factories, after checking that the remaining bonds allow it."],
        [f"First: refinancing again in five years. Cash flow of about {m(after)} a year can't repay {m(ask)} and the other bonds "
         "by itself, so what matters is that debt is much lower by then.",
         "Second: our claim on the factories. Get them valued before lending."],
    ]


def _cash_burn(c: Facts) -> Memo:
    v, ask = c.last, c.x["ask"]
    burn = -c.fcf
    return NO_TITLES, [
        [f"Decline the {m(ask)} loan. The company makes no profit to repay it from, so we would be relying on investors to "
         "put in more money."],
        ["It installs and runs electric-vehicle chargers in car parks. Sales have grown fast every year, but it is still "
         "paying to build its network and expects to break even in two to three years."],
        [f"It lost {m(-v['ebit'])} at the operating level on sales of {m(v['sales'])}, and used {m(burn)} of cash. It holds "
         f"{m(v['cash'])}, about {v['cash'] / burn * 12:.0f} months at that pace. Debt is already {m(v['debt'])}, and there is no "
         "EBITDA to compare it with."],
        [f"Running out of cash before it breaks even: {v['cash'] / burn * 12:.0f} months of cash, against two to three years needed.",
         f"Debt due in {c.year + 3}: {m(c.due[2])}, much of it likely to be the convertible notes (loans that can turn into "
         "shares). If the shares do badly, the holders will want cash instead.",
         "Our loan doesn't buy time: it pays for new chargers, so the cash runs out just as fast."],
        ["Investors commit enough new money, in writing, to reach break-even and to repay or convert the "
         f"{m(sum(c.due[:3]))} of debt due by {c.year + 3}.",
         "Or we lend against chargers already open: only on sites with long contracts and a year of profits, with the "
         "income from those sites paid to us first.",
         "In its favour, the operating loss has shrunk from "
         f"{-c.accounts[0]['ebit'] / c.accounts[0]['sales']:.0%} of sales to {-v['ebit'] / v['sales']:.0%}. Ask us again once EBITDA is positive."],
        ["First: nothing today. Repayment depends on investors who haven't agreed to pay.",
         "Second: taking the chargers. Used chargers fixed in other people's car parks would sell for little.",
         "An investor takes this risk for a share of the gains. A lender only gets interest."],
    ]


def _cyclical(c: Facts) -> Memo:
    v, ask, rate, fall = c.last, c.x["ask"], c.x["rate"], c.x["fall"]
    loan = nice(ask * 0.65)
    down = v["ebit"] * (1 - fall)
    lev = lambda extra, ebit: (v["debt"] + extra) / (ebit + v["da"])  # noqa: E731
    interest = v["interest"] + loan * rate
    fcfs = [x["ocf"] - x["capex"] for x in c.accounts[-5:]]
    repay = c.due[1] + loan / 5
    average = sum(fcfs) / 5 - loan * rate * (1 - TAX)
    limit = 3.5
    return TITLES, [
        [f"Lend {m(loan)} of the {m(ask)}, and have the company pay the other {m(ask - loan)} from its {m(v['cash'])} of cash. "
         "Set the terms for a downturn, because one has started."],
        ["A maker of cutting and milling machines for car and aerospace suppliers. Customers stop buying machines when "
         f"the economy slows, and its order book shrank through {c.year}."],
        [f"With our loan, debt is {lev(loan, v['ebit']):.1f}× EBITDA. If operating profit falls {fall:.0%}, as it did in "
         f"{c.x['fall_year']:.0f}, that becomes {lev(loan, down):.1f}×, against {lev(ask, down):.1f}× if we lent the full amount. "
         f"Interest cover would fall from {v['ebit'] / interest:.1f}× to {down / interest:.1f}×."],
        ["Lending at the top: recent profits are well above normal, so today's ratios flatter the company.",
         f"Repayments: old and new debt together need about {m(repay)} a year from {c.year + 2}. Free cash flow averaged "
         f"{m(sum(fcfs) / 5)} over the last five years, or {m(average)} after our interest, and was only {m(min(fcfs))} in the "
         "weakest. So some old debt must be refinanced even in a normal year.",
         f"Dividends: {m(v['dividends'])} last year. The company can't keep paying that and repay its debt.",
         "The new line adds capacity just as orders fall. Ask which orders it is for."],
        [f"{m(loan)} over five years at about {rate:.0%}, repaid in equal yearly amounts.",
         f"Covenant: debt below {limit}× EBITDA. EBITDA could fall {1 - lev(loan, v['ebit']) / limit:.0%} before it breaks, so "
         "we would be at the table before a downturn does its worst.",
         "No dividends when debt is above 2.5× EBITDA. The company keeps at least "
         f"{m(nice((v['cash'] - ask + loan) / 2))} of cash until we are repaid. First claim on the new production line."],
        ["First: free cash flow, with dividends cut first and some of the old debt refinanced.",
         f"Second: the {m(v['cash'] - (ask - loan))} of cash left after its share of the project, if it isn't spent, then selling the new line. "
         "Machinery sells badly in a downturn, so don't count on its full cost."],
    ]


def _outgrowing_cash(c: Facts) -> Memo:
    v, ask, rate = c.last, c.x["ask"], 0.07
    debt, first = v["debt"] + ask, c.accounts[0]
    days = v["rec"] / v["sales"] * 365
    tied = (v["rec"] + v["inv"] - v["pay"]) / v["sales"]
    burn = -c.fcf
    return TITLES, [
        [f"Lend up to {m(ask)} more, but only against good customer invoices, and only with a plan to collect them faster."],
        ["An electrical wholesaler that sells to building contractors on credit. It has grown by winning bigger "
         "contractors, who take longer to pay. Builders fail more often than most customers, so slow payment matters here."],
        [f"Profit was {m(v['ni'])}, yet the business used {m(burn)} of cash. Every {m(100e6)} of extra sales ties up about "
         f"{m(tied * 100e6)} in invoices and stock, after what it owes its own suppliers. With the increase, debt is {m(debt)}, or {debt / c.ebitda:.1f}× EBITDA, and at an "
         f"assumed {rate:.0%} rate on the new money interest cover is {v['ebit'] / (v['interest'] + ask * rate):.1f}×. "
         "The profit looks fine, but only if customers pay."],
        [f"Unpaid invoices: customers take about {days:.0f} days to pay, up from {first['rec'] / first['sales'] * 365:.0f}. If a tenth "
         f"of what they owe were never paid, the loss would be {m(v['rec'] * 0.1)}, or {v['rec'] * 0.1 / v['ebit']:.0%} of a year's "
         "operating profit.",
         f"Growth: at last year's pace the {m(ask)} lasts under two years, and then the company asks again.",
         "Big customers: one large contractor failing could cause a serious loss. Ask what the top ten owe."],
        [f"One facility of up to {m(debt)}, replacing the {m(v['debt'])} owed today and adding up to {m(ask)}. Then one lender has "
         "first claim on all the invoices.",
         "Lend up to 80% of invoices less than 90 days old, counting no more than 20% from any one customer. If good invoices "
         "fall, so does the loan.",
         f"A target to bring the average down from {days:.0f} days to 60 within 18 months, with a list of who owes what every month.",
         "Before lending: check a sample of invoices with customers, and see what was written off lately."],
        ["First: customers paying their invoices. That happens every month, so we find out quickly if it stops.",
         f"Second: collecting the invoices ourselves. 80% of all {m(v['rec'])} is {m(v['rec'] * 0.8)}, barely more than the "
         f"{m(debt)} owed, and that includes the old ones. So the limit must follow the good invoices."],
    ]


def _one_off_gain(c: Facts) -> Memo:
    v, ask, rent, rate = c.last, c.x["ask"], c.x["rent"], 0.08
    own = v["ebit"] - v["gain"]
    ebitda, debt = own + v["da"] - rent, v["debt"] + ask
    interest = c.x["next_interest"] + ask * rate
    each = v["proceeds"] / c.x["sold_homes"]
    clean = c.fcf + v["gain"] * TAX
    spare = clean + (v["interest"] - interest - rent) * (1 - TAX)  # after the rent, the interest saved and our interest
    return NO_TITLES, [
        [f"Decline the {m(ask)} loan. Without the property sale, profit has fallen every year since {c.x['peak_year']:.0f}, "
         "and it wouldn't safely cover the extra interest."],
        ["It runs 58 care homes, paid by councils and families. Wages are its main cost, and they have risen faster than "
         "its fees. It can't fully control either: councils set much of what they pay."],
        [f"Reported operating profit was {m(v['ebit'])}, but {m(v['gain'])} of that was a gain on selling homes. The real "
         f"figure is {m(own)}. Next year it also pays {m(rent)} of rent. Allowing for that and our loan at an assumed "
         f"{rate:.0%}, debt would be {debt / ebitda:.1f}× EBITDA and interest cover {(own - rent) / interest:.1f}×."],
        [f"Falling margins: from {c.accounts[0]['ebit'] / c.accounts[0]['sales']:.1%} of sales to {own / v['sales']:.1%} in five "
         "years, with no sign yet of a turn.",
         f"No spare cash: free cash flow was {m(c.fcf)}, or about {m(c.fcf + v['gain'] * TAX)} without the tax on the sale. "
         f"After the new rent, the interest saved and our interest, about {m(spare)} would be left. {m(c.due[0])} of old debt "
         f"falls due in {c.year + 1}.",
         f"Debt due in {c.year + 4}: {m(c.due[3])}. If margins keep falling, nobody will want to refinance it.",
         "Management: calling this \"a record year\" is either careless or misleading. Ask them to explain it."],
        ["A full year in which profit, without one-offs, stops falling.",
         "Councils agree fee rises that at least match wages.",
         "Then a smaller loan, for homes where refurbishment lets it charge more, with first claim on homes worth well above "
         "the loan."],
        ["First: cash flow. There isn't enough for the debt it already has, and that is why we decline.",
         f"Second: selling homes. The {c.x['sold_homes']:.0f} it sold fetched about {m(each)} each, so its other homes may be "
         "worth more than its debt. Find out which it owns and who already has a claim on them. But property is a way out "
         "if things go wrong, not a reason to lend."],
    ]


def _regulated(c: Facts) -> Memo:
    v, ask, rate, network = c.last, c.x["ask"], c.x["rate"], c.x["network"]
    debt, interest = v["debt"] + ask, v["interest"] + ask * rate
    cut = 0.20
    low = v["ebit"] * (1 - cut)
    cap = 0.70
    left = c.fcf - ask * rate * (1 - TAX) - ask / 15
    return TITLES, [
        [f"Lend the {m(ask)} over fifteen years. Debt is high, but the income is among the safest a company can have."],
        ["The only water supplier to 700,000 homes. Customers can't switch and use about the same amount every year. A "
         "regulator sets prices to cover an efficient company's costs, including interest."],
        [f"With the loan, debt is {debt / c.ebitda:.1f}× EBITDA and interest cover {v['ebit'] / interest:.1f}×. For a water company the "
         f"better test is debt against the regulator's value of the network: {debt / network:.0%}, under the {cap:.0%} cap. That "
         f"leaves {m(cap * network - debt)} of room."],
        [f"The {c.x['review']:.0f} price review: if it cut operating profit by {cut:.0%}, interest cover would be {low / interest:.1f}× and "
         f"debt {debt / (low + v['da']):.1f}× EBITDA. Tight, but interest is still paid.",
         "Fines and overspending: fines fall on the company, not its customers, and it bears at least part of any overspending.",
         f"Thin spare cash: after our interest and repayment, about {m(left)} of free cash flow is left. Last year's dividend was "
         f"{m(v['dividends'])}, so it must be cut or paid for with more borrowing. Old loans are replaced, not paid off, but only "
         f"{(c.due[0] + c.due[1]) / sum(c.due):.0%} falls due in the next two years.",
         "The owners: they may prefer to borrow up to the cap and keep paying themselves."],
        [f"{m(ask)} over fifteen years at a fixed {rate:.1%}, repaid in equal yearly amounts of about {m(ask / 15)}.",
         f"The same {cap:.0%} cap and the same claim as the existing lenders, plus interest cover above 1.8×.",
         "No dividends when debt is above 68% of the network's value.",
         "Money paid out as the mains are laid, for work in the plan agreed with the regulator."],
        ["First: customers' water bills, which are paid in good times and bad.",
         "Second: a sale of the whole company to a new owner. We can't dig up and sell the pipes, and the water has to "
         "keep running, so this would be slow and we might not get everything back."],
    ]


def _shrinking_market(c: Facts) -> Memo:
    v, loan, fall, rate, years = c.last, c.x["ask"], c.x["fall"], 0.08, 3
    margin = v["ebit"] / v["sales"]
    da = v["da"] / v["sales"]

    def ebitda(t: int) -> float:
        return v["sales"] * (1 - fall) ** t * (margin - 0.005 * t + da)

    # Free cash flow shrinks with EBITDA; our interest is charged on the full loan each year, to be careful.
    spare = sum(c.fcf * ebitda(t) / c.ebitda - loan * rate * (1 - TAX) for t in range(1, years + 1))
    old = sum(c.due[:years])
    left = v["debt"] - old
    return TITLES, [
        [f"Lend the {m(loan)}, but over three years with equal repayments, not seven with everything repaid at the end. If the "
         "owners won't stop dividends until we are repaid, decline."],
        ["A publisher of 34 local newspapers, living on print sales and print advertising. Readers and advertisers are leaving, "
         "and the new website has no results yet."],
        [f"With the loan, debt is {(v['debt'] + loan) / c.ebitda:.1f}× EBITDA, which looks easy. But sales fell {fall:.0%} last year, and "
         f"the falls have been getting bigger. If sales keep falling {fall:.0%} a year and the margin slips half a point a "
         f"year, as it has lately, EBITDA drops from {m(c.ebitda)} to about "
         f"{m(ebitda(years))} in three years and {m(ebitda(7))} in seven."],
        ["Time: each year we wait, there is less profit to repay us from.",
         "The website: it may never replace print. We should be repaid even if it earns nothing.",
         f"The owners: dividends took {m(v['dividends'])} of the {m(c.fcf)} free cash flow last year."],
        [f"{m(loan)} over three years, repaid at about {m(loan / years)} a year.",
         "No dividends until the loan is repaid.",
         "Covenant: debt below 2.5× EBITDA.",
         "Money paid out in stages, as agreed parts of the website are finished on budget."],
        [f"First: cash from the newspapers while it lasts. On the falling figures above, about {m(spare)} over three years after "
         f"our interest, against {m(loan)} for us and {m(old)} of old debt falling due.",
         f"Second: first claim on any offices or printing works it owns. By then only about {m(left)} of other debt would be left. "
         "Don't count on the newspaper titles, because they lose value as readers leave."],
    ]


def _acquisition(c: Facts) -> Memo:
    v, price, loan, rate = c.last, c.x["ask"], c.x["room"], c.x["rate"]
    t_ebit, t_da = c.x["t_ebit"], c.x["t_da"]
    t_ebitda = t_ebit + t_da
    ebit, ebitda = v["ebit"] + t_ebit, c.ebitda + t_ebitda
    debt, interest = v["debt"] + loan, v["interest"] + loan * rate
    # The snack maker's own cash flow isn't given: assume it reinvests its depreciation and pays 25% tax.
    fcf = c.fcf + (t_ebit - loan * rate) * (1 - TAX)
    cut = 0.20
    low = ebit * (1 - cut)
    first = 3.75
    repay, old = nice(loan * 0.07), c.due[1]
    fcf_low = fcf - ebit * cut * (1 - TAX)
    return TITLES, [
        [f"Lend {m(loan)} of the {m(price)} price, if the owners put in the other {m(price - loan)} and several years of the snack "
         "maker's accounts support the deal."],
        ["A biscuit and cake maker selling to supermarkets, with steady margins and little debt. It wants to buy a crisps and "
         "nuts maker. Supermarkets bargain hard on price, so margins are difficult to raise."],
        [f"After the deal, on our terms, debt is {debt / ebitda:.1f}× EBITDA and interest cover {ebit / interest:.1f}×. If we lent the "
         f"whole price they would be {c.x['lev_full']:.1f}× and {c.x['cover_full']:.1f}×. We don't count the {m(c.x['saving'])} of "
         "promised savings, because closing a factory costs money first and often takes longer than planned."],
        [f"The price: {price / t_ebitda:.0f}× EBITDA is high. The owners' {m(price - loan)} takes the first loss if it proves too much.",
         "One year of figures: that year could be unusually good. Ask for at least three, checked by independent accountants.",
         f"Joining two companies: if operating profit came in {cut:.0%} lower, debt would be {debt / (low + v['da'] + t_da):.1f}× "
         f"EBITDA and interest cover {low / interest:.1f}×."],
        [f"{m(loan)} over six years at about {rate:.0%}, repaid at {m(repay)} a year, with the rest due at the end.",
         f"Covenant: debt below {first}× EBITDA in year one, 3.25× in year two and 2.75× after that. EBITDA could fall "
         f"{1 - debt / ebitda / first:.0%} below plan before it breaks the first limit.",
         "No dividends until debt is below 2.5×. First claim on the shares and assets of both companies."],
        [f"First: the two companies' cash flow, about {m(fcf)} a year after our interest if dividends stop, against {m(repay)} for "
         f"us and about {m(old)} of old debt. With profit {cut:.0%} lower it would be {m(fcf_low)}, which only just covers both. (We "
         "assume the snack maker spends its yearly depreciation on equipment.)",
         f"Second: selling the snack maker. We have lent {loan / t_ebitda:.1f}× its EBITDA against a price of "
         f"{price / t_ebitda:.0f}×, so it could sell for well below that price and still repay us.",
         f"Either way, some debt must be refinanced: {m(c.due[4])} of old debt in {c.year + 5}, and {m(loan - 6 * repay)} of ours a "
         "year or two later."],
    ]


MEMOS: dict[str, Callable[[Facts], Memo]] = {
    "buyout_retailer": _buyout_retailer,
    "steady": _steady,
    "refinancing": _refinancing_wall,
    "cash_burn": _cash_burn,
    "cyclical": _cyclical,
    "outgrowing_cash": _outgrowing_cash,
    "one_off_gain": _one_off_gain,
    "regulated": _regulated,
    "shrinking_market": _shrinking_market,
    "acquisition": _acquisition,
}


def model_answer(pattern: str, facts: Facts) -> list[dict[str, Any]]:
    """The memo as a list of {title, points}, in reading order."""
    titles, sections = MEMOS[pattern](facts)
    assert len(titles) == len(sections)
    return [{"title": t, "points": p} for t, p in zip(titles, sections)]
