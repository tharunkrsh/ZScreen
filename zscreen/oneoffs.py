"""Large one-off items inside operating profit: write-downs, and gains or losses on sales.

A $9.7bn gain from selling a business makes a year's operating profit, and every ratio built on
it, look better than the business is; a write-down does the opposite. This finds the big ones and
shows the two main ratios without them. Ratings stay on the reported figures.

read()  - which items sit inside one year's operating profit (called while extracting).
build() - the card for the latest year.

An item is used only when the figures show it is inside operating profit. Pre-tax profit less
operating profit, with interest added back, is what the company reports below the operating line:
an item that isn't in there must be above it. US accounting rules put write-downs inside operating
profit, so for US GAAP filers a write-down needs only not to match what is below the line. Items
that may partly belong to discontinued operations are left out: their results aren't in operating
profit, but cash flow statements often mix the two. (Checked against 60 income statements,
December 2026.) Plain restructuring charges aren't covered: many companies have them every year.
"""

from __future__ import annotations

from typing import Any, Callable

from .metrics import BY_KEY
from .verdicts import NA, fmt, rate

MATERIAL = 0.20  # share of operating profit (either sign) that makes an item worth showing
MAX_DISCONTINUED = 0.10  # discontinued results above this share of an item: can't tell them apart
REPEAT_YEARS = 4  # earlier years searched for items of the same kind

First = Callable[[list[str], bool], "tuple[float, str] | None"]

GOODWILL = "GoodwillImpairmentLoss"
WRITE_DOWN_TAGS = {
    "us-gaap": ["AssetImpairmentCharges", GOODWILL, "GoodwillAndIntangibleAssetImpairment",
                "ImpairmentOfIntangibleAssetsExcludingGoodwill",
                "ImpairmentOfIntangibleAssetsIndefinitelivedExcludingGoodwill",
                "ImpairmentOfIntangibleAssetsFinitelived", "ImpairmentOfLongLivedAssetsHeldForUse",
                "ImpairmentOfLongLivedAssetsToBeDisposedOf", "TangibleAssetImpairmentCharges",
                "OtherAssetImpairmentCharges", "ImpairmentOfOilAndGasProperties", "ImpairmentOfRealEstate"],
    "ifrs-full": ["ImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss",
                  "ImpairmentLossRecognisedInProfitOrLoss", "ImpairmentLoss",
                  "AdjustmentsForImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss",
                  "ImpairmentLossRecognisedInProfitOrLossPropertyPlantAndEquipment",
                  "ImpairmentLossRecognisedInProfitOrLossIntangibleAssetsAndGoodwill",
                  "ImpairmentLossRecognisedInProfitOrLossGoodwill"],
}
# One line covering both restructuring and write-downs.
COMBINED_TAGS = {"us-gaap": ["RestructuringCostsAndAssetImpairmentCharges",
                             "RestructuringSettlementAndImpairmentProvisions"], "ifrs-full": []}
BUSINESS_SALE_TAGS = {"us-gaap": ["GainLossOnSaleOfBusiness", "DisposalGroupNotDiscontinuedOperationGainLossOnDisposal"],
                      "ifrs-full": []}
# Gains only: some companies file an ordinary gain under these with a minus sign.
ASSET_SALE_TAGS = {"us-gaap": ["GainLossOnDispositionOfAssets1", "GainLossOnDispositionOfAssets",
                               "GainLossOnSaleOfPropertyPlantEquipment", "GainLossOnSaleOfProperties",
                               "GainLossOnSaleOfOtherAssets"], "ifrs-full": []}
DISCONTINUED_TAGS = {"us-gaap": ["IncomeLossFromDiscontinuedOperationsNetOfTax",
                                 "IncomeLossFromDiscontinuedOperationsNetOfTaxAttributableToReportingEntity",
                                 "DiscontinuedOperationIncomeLossFromDiscontinuedOperationBeforeIncomeTax"],
                     "ifrs-full": ["ProfitLossFromDiscontinuedOperations"]}


def read(values: dict[str, float], ebit_source: str, taxonomy: str, pretax: float | None,
         first: First) -> list[dict[str, Any]]:
    """The large items inside this year's operating profit. `effect` is what the item did to
    profit: negative for a write-down or loss, positive for a gain."""
    ebit = values.get("ebit")
    if not ebit or pretax is None:
        return []

    def tagged(tags: list[str]) -> list[tuple[float, str]]:
        return [hit for t in tags if (hit := first([t], True))]

    discontinued = max((abs(v) for v, _ in tagged(DISCONTINUED_TAGS[taxonomy])), default=0.0)
    # Operating profit worked out from pre-tax profit has everything in it.
    worked_out = " + " in ebit_source
    below = pretax - ebit + (values.get("interest_expense") or 0.0)

    def inside(effect: float, assumed: bool) -> bool:
        size = abs(effect)
        if size < MATERIAL * abs(ebit) or discontinued > MAX_DISCONTINUED * size:
            return False
        if worked_out or abs(below) < 0.5 * size:
            return True
        return assumed and abs(below - effect) >= 0.5 * size

    out: list[dict[str, Any]] = []
    downs = [(v, t, "goodwill" if t == GOODWILL else "write_down") for v, t in tagged(WRITE_DOWN_TAGS[taxonomy])]
    downs += [(v, t, "restructuring") for v, t in tagged(COMBINED_TAGS[taxonomy])]
    down = max(downs, key=lambda d: d[0], default=None)  # tags overlap, so the largest, never a sum
    if down and down[0] > 0 and inside(-down[0], assumed=taxonomy == "us-gaap"):
        out.append({"kind": down[2], "effect": -down[0], "source": down[1]})

    sales = [(v, t, "business") for v, t in tagged(BUSINESS_SALE_TAGS[taxonomy])]
    sales += [(v, t, "assets") for v, t in tagged(ASSET_SALE_TAGS[taxonomy]) if v > 0]
    sale = max(sales, key=lambda s: abs(s[0]), default=None)
    if sale and inside(sale[0], assumed=False):
        item = {"kind": f"{'gain' if sale[0] > 0 else 'loss'}_{sale[2]}", "effect": sale[0], "source": sale[1]}
        if item["effect"] < 0 and out:
            # The loss on a sale is often a write-down of what is being sold: keep the larger.
            out = [min(out[0], item, key=lambda i: i["effect"])]
        else:
            out.append(item)
    return out


_WHAT = {
    "goodwill": "{a} goodwill write-down",
    "write_down": "{} of asset write-downs",
    "restructuring": "{} of restructuring costs and write-downs",
    "gain_business": "{a} gain from selling a business",
    "gain_assets": "{a} gain from selling assets",
    "loss_business": "{a} loss on a business sold or up for sale",
}
_MEANING = {
    "goodwill": "Goodwill is what a company paid for a business above the value of its assets. Writing it down "
                "cuts profit, but no cash leaves.",
    "write_down": "A write-down means assets are worth less than the accounts said. It cuts profit, but no cash leaves.",
    "restructuring": "The write-downs take no cash; closures and job cuts do.",
    "gain_business": "A sale happens once: the gain won't be there to pay next year's interest.",
    "gain_assets": "A sale happens once: the gain won't be there to pay next year's interest.",
    "loss_business": "The loss comes from the sale, not from running the business.",
}


def _an(amount: str) -> str:
    """"an $8m", "an $11bn", "a $9.7bn", "a CNY 16bn"."""
    code = amount[:3]
    if code.isalpha():  # an ISO currency code, read letter by letter
        return ("an " if code[0] in "AEFHILMNORSX" else "a ") + amount
    whole = amount.lstrip("$£€¥").split(".")[0].rstrip("tbmn")
    return ("an " if whole.startswith("8") or whole in ("11", "18") else "a ") + amount


def _what(item: dict[str, Any], money: str) -> str:
    return _WHAT[item["kind"]].format(money, a=_an(money))


def _shown(key: str, values: dict[str, float]) -> dict[str, Any]:
    m = BY_KEY[key]
    mv = m.fn(values, None)
    if mv.value is not None and not (key == "ebit_interest" and mv.value < 0):
        text = fmt(m, mv.value)
    elif key == "ebit_interest" and mv.value is not None:
        text = "Not covered"
    elif key == "debt_to_ebitda" and "negative" in (mv.note or ""):
        text = "Negative EBITDA"
    else:
        text = "n/a"
    return {"display": text, "rating": rate(m, mv)}


def build(profile: dict[str, Any]) -> dict[str, Any] | None:
    """The latest year's one-off items and what profit and the ratios look like without them."""
    from .summary import money

    years = profile.get("years") or []
    items = years[-1].get("one_offs") if years else None
    if profile.get("financial_company") or not items:
        return None
    cur = profile.get("currency") or "USD"
    values = {k: v for k, v in years[-1]["values"].items() if v is not None}
    year, ebit = years[-1]["fiscal_year"], values["ebit"]
    effect = sum(i["effect"] for i in items)
    without = {**values, "ebit": ebit - effect}
    adjusted = without["ebit"]

    what = " and ".join(_what(i, money(abs(i["effect"]), cur)) for i in items)
    it = "it" if len(items) == 1 and what.startswith(("a ", "an ")) else "them"
    # Profit is what's left after a write-down; a loss, or a gain, has the item in it.
    has = "is after" if ebit > 0 and all(i["effect"] < 0 for i in items) else "includes"
    profit, was = ("operating profit", "a profit") if ebit > 0 else ("operating loss", "a loss")
    if (ebit > 0) == (adjusted > 0):
        then = f"the {profit} would have been {money(abs(adjusted), cur)}, not {money(abs(ebit), cur)}"
    else:
        now = "an operating profit" if adjusted > 0 else "an operating loss"
        then = f"there would have been {now} of {money(abs(adjusted), cur)}, not {was} of {money(abs(ebit), cur)}"

    rows = [{"key": "ebit", "label": "Operating profit",
             "reported": {"display": money(ebit, cur), "rating": NA},
             "without": {"display": money(adjusted, cur), "rating": NA}}]
    for key, label in (("ebit_interest", "Interest cover"), ("debt_to_ebitda", "Debt / EBITDA")):
        a, b = _shown(key, values), _shown(key, without)
        if a["display"] != "n/a" and b["display"] != "n/a":
            rows.append({"key": key, "label": label, "reported": a, "without": b})

    repeats = []
    for i in items:
        up = i["effect"] > 0
        past = [str(y["fiscal_year"]) for y in years[-1 - REPEAT_YEARS:-1]
                if any((o["effect"] > 0) == up for o in y.get("one_offs") or [])]
        if len(past) >= 2:
            repeats.append(f"Large {'sale gains' if up else 'charges like this'} also appeared in "
                           f"{', '.join(past[:-1])} and {past[-1]}, so a lender may not treat this as a one-off.")
    return {
        "year": year,
        "effect": effect,
        "helped": effect > 0,
        "ebit": ebit,
        "ebit_without": adjusted,
        "what": what,
        "has": has,
        "headline": f"The {year} {profit} {has} {what}. Without {it}, {then}.",
        "meaning": list(dict.fromkeys(_MEANING[i["kind"]] for i in items)),
        "repeats": repeats,
        "rows": rows,
        "sources": [i["source"] for i in items],
    }


def points(card: dict[str, Any] | None) -> tuple[list[str], list[str], list[str]]:
    """(for, against, questions) for the talking points."""
    if not card:
        return [], [], []
    if card["helped"]:
        return [], [card["headline"]], ["What was sold, and what does the business earn without it?"]
    return [card["headline"]], [], ["What went wrong behind the write-down or loss, and could there be more?"]
