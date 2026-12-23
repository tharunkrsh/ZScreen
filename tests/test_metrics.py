"""Credit metrics checked against a hand-worked example.

Example C, figures in $m:
  EBIT 150, D&A 50 -> EBITDA 200. Total debt 400 (50 due within a year).
  Cash 80, short-term investments 20 -> liquid 100. Interest 25.
  Book equity 600. CA 500, CL 300, inventory 100. Sales 1200 (prior 1000).
  Net income 90, total assets 1000. Operating cash flow 180, capex 60 -> FCF 120.

  Debt/EBITDA      400/200            = 2.0
  Net debt/EBITDA  (400-100)/200      = 1.5
  Debt/capital     400/(400+600)      = 0.40
  EBITDA/interest  200/25             = 8.0
  EBIT/interest    150/25             = 6.0
  Current ratio    500/300            = 1.667
  Quick ratio      (500-100)/300      = 1.333
  Cash/ST debt     100/50             = 2.0
  EBITDA margin    200/1200           = 0.1667
  Operating margin 150/1200           = 0.125
  ROA              90/1000            = 0.09
  Revenue growth   1200/1000 - 1      = 0.20
  FCF/debt         120/400            = 0.30
  FCF margin       120/1200           = 0.10
"""

import pytest

from zscreen.metrics import compute, derived

C = dict(
    ebit=150, d_and_a=50, total_debt=400, debt_current=50, cash=80, short_term_investments=20,
    interest_expense=25, book_equity=600, current_assets=500, current_liabilities=300, inventory=100,
    sales=1200, net_income=90, total_assets=1000, operating_cash_flow=180, capex=60,
)
PRIOR = dict(sales=1000)


def test_example_c():
    got = {k: v.value for k, v in compute(C, PRIOR).items()}
    assert got == pytest.approx({
        "debt_to_ebitda": 2.0, "net_debt_to_ebitda": 1.5, "debt_to_capital": 0.40,
        "ebitda_interest": 8.0, "ebit_interest": 6.0, "current_ratio": 500 / 300,
        "quick_ratio": 400 / 300, "cash_to_st_debt": 2.0, "ebitda_margin": 200 / 1200,
        "operating_margin": 0.125, "roa": 0.09, "revenue_growth": 0.20, "fcf_to_debt": 0.30,
        "fcf_margin": 0.10,
    })


def test_derived_figures():
    assert derived(C) == {"ebitda": 200, "fcf": 120, "net_debt": 300}


def test_negative_ebitda_with_debt_is_weak_without_a_number():
    mv = compute({**C, "ebit": -80})["debt_to_ebitda"]
    assert mv.value is None and mv.forced_rating == "weak" and "negative" in mv.note


def test_no_debt_is_zero_leverage():
    mv = compute({**C, "total_debt": 0})["debt_to_ebitda"]
    assert mv.value == 0.0 and mv.note == "no debt"


def test_missing_da_means_no_ebitda_metrics():
    v = {k: x for k, x in C.items() if k != "d_and_a"}
    m = compute(v)
    assert m["debt_to_ebitda"].value is None and "D&A" in m["debt_to_ebitda"].note
    assert m["ebit_interest"].value == pytest.approx(6.0)  # EBIT-based still works


def test_no_debt_tagged_is_not_available():
    v = {k: x for k, x in C.items() if k not in ("total_debt", "debt_current")}
    m = compute(v)
    assert m["debt_to_ebitda"].value is None and m["debt_to_ebitda"].note == "total debt figure not found"


def test_missing_short_term_debt_is_not_reported_as_none_due():
    # Ford, GM (2025): no figure in the data, and billions actually due.
    v = {k: x for k, x in C.items() if k != "debt_current"}
    assert compute(v)["cash_to_st_debt"].note == "no figure found for debt due within a year"
    assert compute({**C, "debt_current": 0})["cash_to_st_debt"].note == "no debt due within a year"
    assert compute({**v, "total_debt": 0})["cash_to_st_debt"].note == "no debt due within a year"


def test_net_cash_is_negative_net_leverage():
    mv = compute({**C, "cash": 500})["net_debt_to_ebitda"]
    assert mv.value == pytest.approx((400 - 520) / 200) and mv.note == "net cash position"


def test_negative_equity_debt_to_capital_flagged():
    mv = compute({**C, "book_equity": -100})["debt_to_capital"]
    assert mv.value == pytest.approx(400 / 300) and "negative" in mv.note


def test_interest_cover_with_operating_loss():
    mv = compute({**C, "ebit": -50})["ebit_interest"]
    assert mv.value == pytest.approx(-2.0) and mv.forced_rating == "weak"


def test_quick_ratio_without_inventory_notes_it():
    v = {k: x for k, x in C.items() if k != "inventory"}
    mv = compute(v)["quick_ratio"]
    assert mv.value == pytest.approx(500 / 300) and "inventory" in mv.note


def test_growth_needs_prior_year():
    assert compute(C)["revenue_growth"].value is None
