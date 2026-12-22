"""Foreign filers (20-F, 40-F): IFRS tags and reporting currencies. Each test copies one company's
tagging pattern from the SEC data with FactsBuilder; numbers are from the filing, in millions."""

from datetime import date

from conftest import FactsBuilder
from zscreen import peers, summary
from zscreen.extract import detect_basis, extract

END, FILED, START = "2025-12-31", "2026-03-01", "2025-01-01"
AS_OF = date(2026, 6, 1)


def _ifrs(unit="GBP", form="20-F", **instant):
    b = FactsBuilder()
    for tag, val in {"Assets": 100_000, **instant}.items():
        b.add(tag, val, END, filed=FILED, form=form, unit=unit, taxonomy="ifrs-full")
    return b


def _dur(b, unit="GBP", form="20-F", **dur):
    for tag, val in dur.items():
        b.add(tag, val, END, start=START, filed=FILED, form=form, unit=unit, taxonomy="ifrs-full")
    return b


def _complete(unit="GBP", form="20-F", **extra):
    b = _ifrs(unit, form, CurrentAssets=30_000, CurrentLiabilities=25_000, Liabilities=60_000,
              RetainedEarnings=20_000, EquityAttributableToOwnersOfParent=38_000, Equity=40_000,
              **extra)
    return _dur(b, unit, form, ProfitLossFromOperatingActivities=8_000, Revenue=50_000)


def test_basis_is_the_latest_annual_balance_sheet():
    basis = detect_basis(_ifrs("EUR").doc, AS_OF)
    assert (basis.taxonomy, basis.currency) == ("ifrs-full", "EUR")
    us = FactsBuilder().add("Assets", 1, END, filed=FILED)
    assert detect_basis(us.doc, AS_OF).currency == "USD"


def test_convenience_translation_does_not_change_the_currency():
    # Chinese ADRs tag the latest year again in dollars ("convenience translation"): the
    # currency with more years is the reporting currency.
    b = FactsBuilder()
    for y in ("2023", "2024", "2025"):
        b.add("Assets", 700, f"{y}-12-31", filed=f"{int(y) + 1}-04-01", form="20-F", unit="CNY")
    b.add("Assets", 100, "2025-12-31", filed="2026-04-01", form="20-F", unit="USD")
    assert detect_basis(b.doc, AS_OF).currency == "CNY"


def test_ifrs_20f_is_read_in_its_own_currency():
    ex = extract(_complete("GBP").doc, AS_OF)
    assert (ex.taxonomy, ex.currency, ex.form) == ("ifrs-full", "GBP", "20-F")
    assert not ex.missing
    assert ex.values["book_equity"] == 38_000  # owners of the parent, not total equity
    assert ex.values["sales"] == 50_000


def test_40f_is_an_annual_report():
    ex = extract(_complete("CAD", "40-F").doc, AS_OF)
    assert ex.period_end is not None and ex.form == "40-F" and not ex.missing


def test_ifrs_debt_excludes_leases_azn():
    # AstraZeneca: Borrowings (29,622) includes 1,803 of lease liabilities; the balance-sheet
    # lines don't.
    b = _complete("USD", Borrowings=29_622, LongtermBorrowings=24_715,
                  CurrentBorrowingsAndCurrentPortionOfNoncurrentBorrowings=3_104, LeaseLiabilities=1_803)
    ex = extract(b.doc, AS_OF)
    assert ex.values["total_debt"] == 27_819
    assert ex.values["debt_current"] == 3_104


def test_ifrs_debt_ignores_a_net_debt_total_gsk():
    # GSK tags its net debt (gross borrowings less cash) as Borrowings.
    b = _complete("GBP", Borrowings=14_453, LongtermBorrowings=14_708, ShorttermBorrowings=3_012)
    assert extract(b.doc, AS_OF).values["total_debt"] == 17_720


def test_ifrs_same_current_figure_under_two_names_counts_once_nvo():
    # Novo Nordisk tags one current figure as both short-term borrowings and the current
    # portion of long-term borrowings.
    b = _complete("DKK", Borrowings=130_958, LongtermBorrowings=118_941,
                  ShorttermBorrowings=12_017, CurrentPortionOfLongtermBorrowings=12_017)
    ex = extract(b.doc, AS_OF)
    assert ex.values["total_debt"] == 130_958
    assert ex.values["debt_current"] == 12_017


def test_ifrs_borrowings_total_does_not_drop_short_term_debt_sony():
    # Sony tags long-term debt including its current portion as Borrowings; short-term
    # borrowings are separate. Total debt is all three balance-sheet lines.
    b = _complete("JPY", Borrowings=2_354_287, LongtermBorrowings=2_066_842,
                  ShorttermBorrowings=1_843_959, CurrentPortionOfLongtermBorrowings=287_445)
    ex = extract(b.doc, AS_OF)
    assert ex.values["total_debt"] == 4_198_246
    assert ex.values["debt_current"] == 2_131_404


def test_ifrs_short_term_plus_current_portion_shel():
    b = _complete("USD", LongtermBorrowings=66_515, ShorttermBorrowings=506, CurrentPortionOfLongtermBorrowings=8_622)
    assert extract(b.doc, AS_OF).values["total_debt"] == 75_643


def test_ifrs_borrowings_total_alone_is_used_with_a_note_bud():
    # AB InBev tags only the total.
    ex = extract(_complete("USD", Borrowings=73_013).doc, AS_OF)
    assert ex.values["total_debt"] == 73_013
    assert any("lease" in n for n in ex.notes)


def test_ifrs_interest_prefers_total_interest_over_finance_costs_sap():
    # SAP: finance costs (1,377) hold fair-value losses as well; interest is far smaller.
    b = _dur(_complete("EUR", LongtermBorrowings=4_550, CurrentBorrowingsAndCurrentPortionOfNoncurrentBorrowings=1_600),
             "EUR", FinanceCosts=1_377, InterestExpense=492)
    ex = extract(b.doc, AS_OF)
    assert ex.values["interest_expense"] == 492
    assert ex.values["total_debt"] == 6_150


def test_ifrs_interest_on_borrowings_is_the_last_resort_tsm():
    # TSMC: interest on borrowings (151) leaves out its bonds; finance costs are 10,495.
    b = _dur(_complete("TWD"), "TWD", FinanceCosts=10_495, InterestExpenseOnBorrowings=151)
    assert extract(b.doc, AS_OF).values["interest_expense"] == 10_495


def test_ifrs_d_and_a_from_parts_never_with_impairment_azn():
    b = _dur(_complete("USD"), "USD", DepreciationPropertyPlantAndEquipment=879, DepreciationRightofuseAssets=404,
             AmortisationIntangibleAssetsOtherThanGoodwill=4_207,
             AdjustmentsForDepreciationAndAmortisationExpenseAndImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss=5_733)
    assert extract(b.doc, AS_OF).values["d_and_a"] == 5_490


def test_ifrs_total_liabilities_fallback():
    b = _ifrs("EUR", CurrentAssets=1, CurrentLiabilities=1, RetainedEarnings=1, Equity=40_000, EquityAndLiabilities=100_000)
    ex = extract(b.doc, AS_OF)
    assert ex.values["total_liabilities"] == 60_000
    assert ex.sources["total_liabilities"] == "EquityAndLiabilities - Equity"


def test_ifrs_ebit_fallback_from_pre_tax_profit():
    b = _dur(_ifrs("EUR"), "EUR", ProfitLossBeforeTax=900, FinanceCosts=100)
    assert extract(b.doc, AS_OF).values["ebit"] == 1_000


def test_money_in_the_reporting_currency():
    assert summary.money(1.7e9, "GBP") == "£1.7bn"
    assert summary.money(-850e6, "EUR") == "-€850m"
    assert summary.money(3.2e9, "CAD") == "CAD 3.2bn"
    assert summary.money(3.2e9) == "$3.2bn"
    assert summary.money(15_829_516e6, "JPY") == "¥15.8tn"
    assert summary.money(999.7e6) == "$1.0bn"


def test_non_dollar_reporter_is_not_counted_as_a_peer():
    profile = {"ticker": "GSK", "peer_groups": [{"code": "2834", "label": "Pharma"}],
               "latest": {"period_end": END}, "metrics": [], "currency": "GBP",
               "years": [{"values": {"sales": 32_667e6}}]}
    assert peers.peer_row(profile)["revenue"] is None
    profile["currency"] = "USD"
    assert peers.peer_row(profile)["revenue"] == 32_667e6


def _gsk_like():
    """GSK's 2025 20-F figures (GBP millions): sound debt and cover, tight liquidity, and a Z'
    score in the distress zone because book equity is small after years of buybacks."""
    b = _ifrs("GBP", CurrentAssets=17_510, CurrentLiabilities=21_391, Liabilities=45_162,
              RetainedEarnings=10_209, EquityAttributableToOwnersOfParent=16_377, Equity=15_956,
              LongtermBorrowings=14_708, ShorttermBorrowings=3_012, CashAndCashEquivalents=3_397)
    b.doc["facts"]["ifrs-full"]["Assets"]["units"]["GBP"][0]["val"] = 61_118
    return _dur(b, "GBP", ProfitLossFromOperatingActivities=7_932, Revenue=32_667, FinanceCosts=701,
                DepreciationAndAmortisationExpense=2_314, CashFlowsFromUsedInOperatingActivities=7_741)


def test_z_prime_is_shown_but_does_not_move_the_verdict():
    from conftest import FakeClient
    from zscreen.pipeline import build_profile
    from zscreen.prices import no_prices

    p = build_profile(FakeClient({1131399: _gsk_like().doc}, {1131399: 2834}), "GSK", 1131399, no_prices,
                      as_of=AS_OF, name="GSK plc")
    assert (p["currency"], p["accounting"], p["form"]) == ("GBP", "IFRS", "20-F")
    a = p["altman"]
    assert a["primary_model"] == "Z'" and a["primary_zone"] == "Distress" and a["moves_verdict"] is False
    assert a["check_next"]  # still flagged: the figures to look at next
    risk = p["snapshot"]["risk_profile"]
    assert not any("Altman" in adj for adj in risk["adjustments"])
    assert "distress" not in p["summary"]["sentence"]
    assert p["years"][-1]["market_equity"] is None
