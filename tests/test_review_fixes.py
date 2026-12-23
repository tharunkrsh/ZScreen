"""Regressions for issues found in the independent backend review."""

from datetime import date

import pandas as pd
import pytest
import requests

from conftest import FactsBuilder, FakeClient
from zscreen.commentary import Note, check_figures
from zscreen.edgar import EdgarClient, EdgarError
from zscreen.extract import extract, extract_history
from zscreen.metrics import BY_KEY, MetricValue, compute
from zscreen.pipeline import _price, score_company
from zscreen.prices import unadjust_for_splits
from zscreen.verdicts import trend


def _bs(b, end="2023-12-31", filed="2024-02-01", accn="X", **tags):
    for tag, val in tags.items():
        b.add(tag, val, end, filed=filed, accn=accn)


# 1. split between year end and the 10-K cover date
def test_price_put_on_share_count_basis():
    seen = {}

    def price(ticker, on, basis=None):
        seen["basis"] = basis
        return 1.0

    assert _price(price, "T", date(2024, 1, 31), date(2024, 3, 15)) == 1.0
    assert seen["basis"] == date(2024, 3, 15)
    assert _price(lambda t, d: 2.0, "T", date(2024, 1, 31), date(2024, 3, 15)) == 2.0  # old-style fn


def test_split_after_year_end_but_before_cover_not_undone():
    splits = pd.Series([3.0], index=pd.DatetimeIndex([pd.Timestamp("2024-02-26", tz="America/New_York")]))
    # Cover dated after the split: shares are post-split, so keep the adjusted price.
    assert unadjust_for_splits(55.0, date(2024, 3, 15), splits) == 55.0
    assert unadjust_for_splits(55.0, date(2024, 1, 31), splits) == 165.0


def test_cover_share_date_recorded():
    b = FactsBuilder()
    _bs(b, Assets=100)
    b.add("EntityCommonStockSharesOutstanding", 50, "2024-03-15", filed="2024-04-01", accn="X",
          unit="shares", taxonomy="dei")
    b.doc["facts"]["us-gaap"]["Assets"]["units"]["USD"][0]["filed"] = "2024-04-01"
    ex = extract(b.doc, date(2024, 6, 1))
    assert ex.shares_outstanding == 50 and ex.shares_date == date(2024, 3, 15)


# 2. debt with implied current portion
def test_current_portion_implied_by_total_minus_noncurrent():
    b = FactsBuilder()
    _bs(b, Assets=2000, LongTermDebt=1000, LongTermDebtNoncurrent=900)
    ex = extract(b.doc, date(2024, 6, 1))
    assert ex.values["total_debt"] == 1000 and ex.values["debt_current"] == 100


def test_debt_current_split_when_only_long_term_debt_total():
    b = FactsBuilder()
    _bs(b, Assets=2000, LongTermDebt=1000, DebtCurrent=150, LongTermDebtCurrent=100)
    ex = extract(b.doc, date(2024, 6, 1))
    assert ex.values["total_debt"] == 1050  # 1000 incl. current LTD + 50 short-term borrowings


# 3. fiscal year labels
def test_fiscal_year_from_dei_fy_then_inferred():
    b = FactsBuilder()
    b.add("Assets", 100, "2024-06-30", filed="2024-08-01", accn="M")
    b.doc["facts"]["us-gaap"]["Assets"]["units"]["USD"][0]["fy"] = 2024
    b.add("Assets", 90, "2023-07-01", filed="2023-08-15", accn="L")
    hist = extract_history(b.doc, date(2025, 1, 1))
    assert [h.fiscal_year for h in hist] == [2023, 2024]


# 4. figure check
def _note(text):
    return Note(summary=text, strengths=[], risks=[], trend="", questions=[])


def test_figure_check_catches_invented_comma_and_small_figures():
    src = {"a": "2.1x", "b": "$1,250m"}
    r = check_figures(_note("Total debt of $2,050m and leverage of 7x; margin 9%."), src)
    assert r["checked"] == 3 and set(r["unmatched"]) == {"$2,050m", "7x", "9%"}


def test_figure_check_sign_and_unit():
    src = {"eq": "-$500m", "lev": "2.0x"}
    assert check_figures(_note("Book equity is -$500m."), src)["unmatched"] == []
    assert check_figures(_note("Book equity is negative at $500m."), src)["unmatched"] == []
    assert check_figures(_note("Leverage is -2.0x."), src)["unmatched"] == ["-2.0x"]
    assert check_figures(_note("Leverage of 2.0%."), src)["unmatched"] == ["2.0%"]


def test_figure_check_skips_years_counts_durations():
    r = check_figures(_note("From 2020 to 2024, three of 5 metrics; next 24 months."), {})
    assert r == {"checked": 0, "unmatched": []}


# 5. network errors become EdgarError
class BoomSession:
    def get(self, *a, **k):
        raise requests.ConnectionError("down")


def test_network_error_is_edgar_error(tmp_path, monkeypatch):
    monkeypatch.setattr("zscreen.edgar.time.sleep", lambda s: None)
    c = EdgarClient(user_agent="Z z@example.com", cache_dir=tmp_path, session=BoomSession())
    with pytest.raises(EdgarError, match="network error"):
        c.company_facts(1)


# 6. trend needs a latest value
def test_no_trend_when_latest_missing():
    assert trend(BY_KEY["debt_to_ebitda"], [5.0, 3.0, None]) == "n/a"


# 7. quick ratio without inventory is not rated
def test_quick_ratio_without_inventory_not_rated():
    from zscreen.verdicts import rate

    mv = compute({"current_assets": 150, "current_liabilities": 100})["quick_ratio"]
    assert mv.value == pytest.approx(1.5) and rate(BY_KEY["quick_ratio"], mv) == "n/a"


# 8. short 10-KT transition periods left out of history
def test_short_transition_period_skipped():
    b = FactsBuilder()
    rev = "Revenues"
    b.add("Assets", 100, "2022-12-31", filed="2023-02-01", accn="A")
    b.add(rev, 50, "2022-12-31", start="2022-01-01", filed="2023-02-01", accn="A")
    b.add("Assets", 110, "2023-06-30", filed="2023-08-01", accn="T", form="10-KT")
    b.add(rev, 26, "2023-06-30", start="2023-01-01", filed="2023-08-01", accn="T", form="10-KT")
    b.add("Assets", 120, "2024-06-30", filed="2024-08-01", accn="B")
    b.add(rev, 55, "2024-06-30", start="2023-07-01", filed="2024-08-01", accn="B")
    hist = extract_history(b.doc, date(2025, 1, 1))
    assert [h.period_end for h in hist] == [date(2022, 12, 31), date(2024, 6, 30)]
    growth = compute(hist[1].values, hist[0].values)["revenue_growth"].value
    assert growth == pytest.approx(0.10)


# 10. notes distinguish untagged from zero
def test_untagged_debt_not_described_as_no_debt():
    m = compute({"ebit": 10, "d_and_a": 2})
    assert m["ebit_interest"].note == "interest expense figure not found"
    m = compute({"ebit": 10, "d_and_a": 2, "total_debt": 0})
    assert m["ebit_interest"].note == "no debt and no interest expense"


def test_debt_free_negative_equity_not_penalised():
    mv = compute({"total_debt": 0, "book_equity": -50})["debt_to_capital"]
    assert mv.value == 0.0 and mv.forced_rating is None


def test_trend_unaffected_by_unrelated_none():
    assert trend(BY_KEY["ebit_interest"], [None, 4.0, 6.0]) == "improving"


def test_score_company_still_works_with_two_arg_price_fn():
    from conftest import acme

    res = score_company(FakeClient({1234: acme()}, {1234: 3711}), "ACME", 1234, lambda t, d: 16.0,
                        as_of=date(2024, 6, 1))
    assert res.score.z == pytest.approx(4.895)


def test_metric_value_defaults():
    assert MetricValue(1.0).forced_rating is None
