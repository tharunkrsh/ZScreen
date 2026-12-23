"""Large one-off items inside operating profit. Figures copy real filings, in millions."""

from datetime import date

from conftest import FactsBuilder
from zscreen import downside, oneoffs, summary
from zscreen.extract import extract

END, FILED, START = "2025-12-31", "2026-02-10", "2025-01-01"
PRETAX = "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest"
IFRS_DOWN = "ImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss"


def _read(taxonomy="us-gaap", **facts):
    b = FactsBuilder()
    b.add("Assets", 100_000, END, filed=FILED, accn="A", taxonomy=taxonomy)
    for tag, val in facts.items():
        b.add(tag, val, END, start=START, filed=FILED, accn="A", taxonomy=taxonomy)
    return [(i["kind"], i["effect"]) for i in extract(b.doc, date(2026, 6, 1)).one_offs]


def test_gain_inside_operating_profit():
    # Boeing, 2025: only $1.1bn sits below the operating line, so the $9.7bn gain is above it.
    assert _read(OperatingIncomeLoss=4_281, InterestExpense=2_771, GainLossOnDispositionOfAssets=9_672,
                 **{PRETAX: 2_635}) == [("gain_assets", 9_672)]


def test_gain_below_operating_profit_is_left_out():
    # Boyd, 2025: the gain is what sits between operating and pre-tax profit.
    assert _read(OperatingIncomeLoss=748, InterestExpense=130, GainLossOnDispositionOfAssets1=1_748,
                 **{PRETAX: 2_357}) == []


def test_write_down_uses_the_largest_tag_and_never_adds_overlapping_ones():
    # Kraft Heinz, 2025: goodwill 6,734 + brands 2,572 = 9,306, which is also tagged as the total.
    assert _read(OperatingIncomeLoss=-4_669, InterestExpense=947, AssetImpairmentCharges=9_306,
                 GoodwillImpairmentLoss=6_734, ImpairmentOfIntangibleAssetsIndefinitelivedExcludingGoodwill=2_572,
                 **{PRETAX: -5_445}) == [("write_down", -9_306)]


def test_write_down_and_gain_in_the_same_year():
    # General Mills.
    assert _read(OperatingIncomeLoss=886, InterestExpense=500, GainLossOnSaleOfBusiness=1_049,
                 RestructuringSettlementAndImpairmentProvisions=2_971, **{PRETAX: 480}) == [
        ("restructuring", -2_971), ("gain_business", 1_049)]


def test_small_items_and_discontinued_operations_are_left_out():
    base = {"InterestExpense": 100, PRETAX: 900}
    assert _read(OperatingIncomeLoss=1_000, AssetImpairmentCharges=190, **base) == []
    # Sonoco: the cash flow statement's gain includes a business reported as discontinued.
    assert _read(OperatingIncomeLoss=1_000, GainLossOnSaleOfBusiness=978,
                 IncomeLossFromDiscontinuedOperationsNetOfTax=412, **base) == []


def test_unclear_placement():
    # Something else of about the same size sits below the line, so arithmetic can't settle it. US
    # rules put a write-down in operating profit; a gain, or an IFRS write-down, is left out.
    us = {"OperatingIncomeLoss": -2_214, "InterestExpense": 900, PRETAX: -1_114}
    assert _read(AssetImpairmentCharges=2_191, **us) == [("write_down", -2_191)]
    assert _read(GainLossOnSaleOfBusiness=1_000, **{**us, PRETAX: -3_914}) == []
    assert _read("ifrs-full", ProfitLossFromOperatingActivities=5_010, InterestExpense=900,
                 ProfitLossBeforeTax=6_110, **{IFRS_DOWN: 1_797}) == []


def test_ifrs_write_down_and_reversal():
    vals = {"ProfitLossFromOperatingActivities": 12_642, "InterestExpense": 900, "ProfitLossBeforeTax": 11_900}
    assert _read("ifrs-full", **vals, **{IFRS_DOWN: 6_037}) == [("write_down", -6_037)]
    assert _read("ifrs-full", **vals, **{IFRS_DOWN: -6_037}) == []  # a reversal isn't a write-down


def test_negative_asset_sale_figures_are_not_trusted():
    # Portland General files -179 under this tag; its income statement shows no such loss.
    assert _read(OperatingIncomeLoss=555, InterestExpense=232, GainLossOnSaleOfOtherAssets=-179,
                 **{PRETAX: 359}) == []


def test_loss_on_a_sale_is_not_added_to_a_write_down():
    assert _read(OperatingIncomeLoss=-349, InterestExpense=100, AssetImpairmentCharges=156,
                 GainLossOnSaleOfBusiness=-327, **{PRETAX: -480}) == [("loss_business", -327)]


def _profile(items, past=(), **values):
    years = [{"fiscal_year": 2025 - len(past) + i, "values": {}, "one_offs": o} for i, o in enumerate(past)]
    years.append({"fiscal_year": 2025, "period_end": END, "values": values, "one_offs": items})
    p = {"financial_company": False, "currency": "USD", "years": years}
    p["one_offs"] = oneoffs.build(p)
    return p


GAIN = {"kind": "gain_assets", "effect": 9.672e9, "source": "x"}
DOWN = {"kind": "write_down", "effect": -9.306e9, "source": "x"}


def test_card_for_a_gain():
    p = _profile([GAIN], ebit=4.281e9, d_and_a=1.95e9, interest_expense=2.771e9, total_debt=54.1e9)
    c = p["one_offs"]
    assert c["headline"] == ("The 2025 operating profit includes a $9.7bn gain from selling assets. Without it, there "
                             "would have been an operating loss of $5.4bn, not a profit of $4.3bn.")
    assert [(r["label"], r["reported"]["display"], r["without"]["display"]) for r in c["rows"]] == [
        ("Operating profit", "$4.3bn", "-$5.4bn"), ("Interest cover", "1.5x", "Not covered"),
        ("Debt / EBITDA", "8.7x", "Negative EBITDA")]
    assert c["repeats"] == []
    pro, against, questions = oneoffs.points(c)
    assert pro == [] and against == [c["headline"]] and len(questions) == 1
    assert downside.build(p)["lines"][-1] == "The 2025 profit used here includes a $9.7bn gain from selling assets."
    assert summary._one_off(p) == ", helped by a $9.7bn gain from selling assets"


def test_card_for_a_write_down():
    c = _profile([DOWN], ebit=-4.669e9, d_and_a=0.95e9, interest_expense=0.947e9, total_debt=21e9)["one_offs"]
    assert c["headline"] == ("The 2025 operating loss includes $9.3bn of asset write-downs. Without them, there would "
                             "have been an operating profit of $4.6bn, not a loss of $4.7bn.")
    assert oneoffs.points(c)[0] == [c["headline"]]


def test_same_sign_and_repeated_items():
    c = _profile([DOWN], past=[[DOWN], [], [GAIN], [DOWN]], ebit=20e9)["one_offs"]
    assert c["headline"] == ("The 2025 operating profit is after $9.3bn of asset write-downs. Without them, the "
                             "operating profit would have been $29.3bn, not $20.0bn.")
    assert c["repeats"] == ["Large charges like this also appeared in 2021 and 2024, so a lender may not treat this "
                            "as a one-off."]


def test_a_or_an_before_an_amount():
    assert [oneoffs._an(x) for x in ("$8m", "$800m", "$11bn", "$110m", "$1.8bn", "£18.2bn", "CNY 16.2bn", "INR 3m")] == [
        "an $8m", "an $800m", "an $11bn", "a $110m", "a $1.8bn", "an £18.2bn", "a CNY 16.2bn", "an INR 3m"]


def test_no_card_without_items_or_for_banks():
    assert _profile([], ebit=1e9)["one_offs"] is None
    p = _profile([GAIN], ebit=1e9)
    assert oneoffs.build({**p, "financial_company": True}) is None
