from datetime import date

import pytest

from conftest import FactsBuilder
from zscreen.extract import _facts, _pick, extract, find_period


def test_picks_latest_10k_period(acme_doc):
    assert find_period(acme_doc, date(2024, 6, 1)) == (date(2023, 12, 31), "A2", date(2024, 2, 20))


def test_as_of_before_latest_filing_uses_prior_year(acme_doc):
    ex = extract(acme_doc, date(2023, 12, 31))
    assert ex.period_end == date(2022, 12, 31)
    assert ex.values["total_assets"] == 880  # restated 900 not known yet
    assert ex.sources["total_liabilities"] == "Liabilities"
    assert ex.shares_outstanding == 98


def test_restated_value_used_once_filed(acme_doc):
    facts = _facts(acme_doc, "us-gaap", "Assets", "USD")
    assert _pick(facts, date(2022, 12, 31), False, date(2024, 6, 1)) == 900


def test_ignores_10q_even_if_newest(acme_doc):
    # The 10-Q (filed May 2023) is newer than the FY2022 10-K but must not be used.
    assert find_period(acme_doc, date(2023, 6, 1))[0] == date(2022, 12, 31)


def test_full_extraction_fy2023(acme_doc):
    ex = extract(acme_doc, date(2024, 6, 1))
    assert ex.missing == []
    assert ex.values == {
        "current_assets": 500,
        "current_liabilities": 300,
        "total_assets": 1000,
        "total_liabilities": 400,
        "retained_earnings": 400,
        "ebit": 150,
        "sales": 1200,  # not the 330 Q4 figure
        "book_equity": 600,
    }
    assert ex.sources["total_liabilities"] == "LiabilitiesAndStockholdersEquity - StockholdersEquity"
    assert ex.sources["sales"] == "RevenueFromContractWithCustomerExcludingAssessedTax"
    assert ex.shares_outstanding == 100
    assert ex.public_float == 1400


def test_ebit_fallback_from_pretax_plus_interest():
    b = FactsBuilder()
    kw = dict(filed="2024-02-01", accn="X")
    b.add("Assets", 100, "2023-12-31", **kw)
    pretax = "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest"
    b.add(pretax, 40, "2023-12-31", start="2023-01-01", **kw)
    b.add("InterestExpense", 5, "2023-12-31", start="2023-01-01", **kw)
    ex = extract(b.doc, date(2024, 6, 1))
    assert ex.values["ebit"] == 45
    assert ex.sources["ebit"].endswith("+ InterestExpense")


def test_missing_fields_reported():
    b = FactsBuilder()
    b.add("Assets", 100, "2023-12-31", filed="2024-02-01", accn="X")
    ex = extract(b.doc, date(2024, 6, 1))
    assert "current_assets" in ex.missing and "sales" in ex.missing
    assert any(n == "missing sales" for n in ex.notes)


def test_no_10k_at_all():
    ex = extract(FactsBuilder().doc, date(2024, 6, 1))
    assert ex.period_end is None
    assert ex.notes and "no 10-K" in ex.notes[0]


def test_multi_class_shares_summed_with_note():
    b = FactsBuilder()
    kw = dict(filed="2024-02-01", accn="X")
    b.add("Assets", 100, "2023-12-31", **kw)
    b.add("EntityCommonStockSharesOutstanding", 60, "2024-01-20", unit="shares", taxonomy="dei", **kw)
    b.add("EntityCommonStockSharesOutstanding", 40, "2024-01-20", unit="shares", taxonomy="dei", **kw)
    ex = extract(b.doc, date(2024, 6, 1))
    assert ex.shares_outstanding == 100
    assert any("share classes summed" in n for n in ex.notes)


def test_52_53_week_year_counts_as_full_year():
    b = FactsBuilder()
    kw = dict(filed="2024-11-01", accn="X")
    b.add("Assets", 100, "2024-09-28", **kw)
    b.add("Revenues", 50, "2024-09-28", start="2023-09-24", **kw)  # 370 days
    assert extract(b.doc, date(2025, 1, 1)).values["sales"] == 50
