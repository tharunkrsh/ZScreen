from datetime import date

from conftest import FactsBuilder
from zscreen.demo import DemoClient
from zscreen.extract import extract, extract_history, find_periods


def test_history_oldest_first_with_restatements(acme_doc):
    hist = extract_history(acme_doc, date(2024, 6, 1))
    assert [h.period_end for h in hist] == [date(2022, 12, 31), date(2023, 12, 31)]
    assert hist[0].values["total_assets"] == 900  # restated in the FY2023 10-K
    assert hist[0].accession == "A1" and hist[1].accession == "A2"


def test_history_is_point_in_time(acme_doc):
    hist = extract_history(acme_doc, date(2023, 12, 31))
    assert len(hist) == 1 and hist[0].values["total_assets"] == 880


def test_history_limited_to_n_years(acme_doc):
    assert len(extract_history(acme_doc, date(2024, 6, 1), years=1)) == 1


def test_find_periods_ignores_10q(acme_doc):
    ends = [p[0] for p in find_periods(acme_doc, date(2024, 6, 1))]
    assert date(2023, 3, 31) not in ends


def _bs(b, **tags):
    for tag, val in tags.items():
        b.add(tag, val, "2023-12-31", filed="2024-02-01", accn="X")


def test_debt_from_noncurrent_plus_current_parts():
    b = FactsBuilder()
    _bs(b, Assets=100, LongTermDebtNoncurrent=40, LongTermDebtCurrent=5, CommercialPaper=3)
    ex = extract(b.doc, date(2024, 6, 1))
    assert ex.values["total_debt"] == 48 and ex.values["debt_current"] == 8
    assert ex.sources["total_debt"] == "LongTermDebtNoncurrent + (LongTermDebtCurrent + CommercialPaper)"


def test_debt_current_total_tag_preferred():
    b = FactsBuilder()
    _bs(b, Assets=100, LongTermDebtNoncurrent=40, DebtCurrent=9, LongTermDebtCurrent=5)
    ex = extract(b.doc, date(2024, 6, 1))
    assert ex.values["total_debt"] == 49 and ex.values["debt_current"] == 9


def test_debt_from_total_long_term_debt():
    b = FactsBuilder()
    _bs(b, Assets=100, LongTermDebt=50, ShortTermBorrowings=4)
    ex = extract(b.doc, date(2024, 6, 1))
    assert ex.values["total_debt"] == 54 and ex.sources["total_debt"] == "LongTermDebt + ShortTermBorrowings"


def test_no_debt_tags_noted_not_invented():
    b = FactsBuilder()
    _bs(b, Assets=100)
    ex = extract(b.doc, date(2024, 6, 1))
    assert "total_debt" not in ex.values
    assert any("total debt isn't tagged" in n for n in ex.notes)


def test_optional_fields_and_their_tags():
    b = FactsBuilder()
    _bs(b, Assets=100, CashAndCashEquivalentsAtCarryingValue=10, InventoryNet=7)
    b.add("DepreciationAndAmortization", 4, "2023-12-31", start="2023-01-01", filed="2024-02-01", accn="X")
    ex = extract(b.doc, date(2024, 6, 1))
    assert ex.values["cash"] == 10 and ex.values["inventory"] == 7 and ex.values["d_and_a"] == 4
    assert ex.sources["d_and_a"] == "DepreciationAndAmortization"


def test_demo_messy_company_uses_fallbacks():
    c = DemoClient()
    hist = extract_history(c.company_facts(9900007), date(2025, 6, 30))
    assert len(hist) == 10
    first, last = hist[0], hist[-1]
    assert first.sources["sales"] == "SalesRevenueNet"
    assert last.sources["sales"] == "RevenueFromContractWithCustomerExcludingAssessedTax"
    assert last.sources["total_liabilities"].startswith("LiabilitiesAndStockholdersEquity - ")
    assert last.sources["ebit"].endswith("+ InterestExpenseNonoperating")
    assert last.sources["total_debt"] == "LongTermDebt + ShortTermBorrowings"
    assert any("share classes summed" in n for n in last.notes)


def test_demo_restatement_is_picked_up():
    c = DemoClient()
    doc = c.company_facts(9900007)
    fy2021_then = extract_history(doc, date(2022, 6, 30))[-1]
    fy2021_now = extract_history(doc, date(2025, 6, 30))[6]
    assert fy2021_then.period_end == fy2021_now.period_end == date(2021, 12, 31)
    assert fy2021_now.values["sales"] < fy2021_then.values["sales"]


def test_demo_retailer_53_week_years_count_as_full_years():
    c = DemoClient()
    hist = extract_history(c.company_facts(9900003), date(2025, 6, 30))
    assert len(hist) == 10 and all("sales" in h.values for h in hist)
