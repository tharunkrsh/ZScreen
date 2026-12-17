from zscreen.checks import is_hard_fail, run_checks
from zscreen.extract import Extraction

CLEAN = dict(
    current_assets=500, current_liabilities=300, total_assets=1000, total_liabilities=400,
    retained_earnings=400, ebit=150, sales=1200, book_equity=600,
)


def ex_with(**overrides):
    ex = Extraction(cik=1, name="t")
    ex.values = {**CLEAN, **overrides}
    ex.sources = {k: "Tag" for k in ex.values}
    return ex


def test_clean_passes():
    assert run_checks(ex_with()) == []


def test_current_assets_above_total_is_hard_fail():
    fails = run_checks(ex_with(current_assets=1200))
    assert fails and all(is_hard_fail(f) for f in fails)


def test_non_positive_sales_flagged():
    assert "sales not positive" in run_checks(ex_with(sales=0))


def test_balance_gap_is_warning_not_hard_fail():
    fails = run_checks(ex_with(book_equity=500))  # 1000 vs 400 + 500
    assert len(fails) == 1 and not is_hard_fail(fails[0])


def test_balance_check_skipped_when_liabilities_derived():
    ex = ex_with(book_equity=500)
    ex.sources["total_liabilities"] = "LiabilitiesAndStockholdersEquity - StockholdersEquity"
    assert run_checks(ex) == []
