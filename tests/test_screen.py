"""The results page's company list: what each row holds, and what is left out of a ranking."""
from datetime import date

import pytest

from zscreen import screen

AS_OF = date(2026, 12, 22)


def profile(**over):
    p = {"cik": 1, "status": "scored", "currency": "GBP", "financial_company": False, "reit": False,
         "peer_groups": [{"level": "industry", "label": "Soap"}, {"level": "major group", "label": "Chemicals"}],
         "years": [{"fiscal_year": 2025, "period_end": "2025-12-31", "values": {"sales": 32667123456.0, "ebitda": 1e9}}],
         "metrics": [{"key": "debt_to_ebitda", "value": 1.7294}, {"key": "ebit_interest", "value": 11.3},
                     {"key": "current_ratio", "value": 0.8186}, {"key": "ebitda_margin", "value": None}],
         "summary": {"verdict": "Adequate", "rating": "adequate"},
         "snapshot": {"risk_profile": {"level": 4}}}
    return {**p, **over}


def row(p):
    return screen.screen_row(p, ["ABC"], "Abc plc", AS_OF)


def test_a_covered_company():
    r = row(profile())
    assert (r["industry"], r["verdict"], r["level"], r["year"], r["currency"]) == ("Chemicals", "adequate", 4, 2025, "GBP")
    assert (r["revenue"], r["ebitda"], r["debt_to_ebitda"], r["interest_cover"]) == (32667000000, 1000000000, 1.7294, 11.3)
    assert r["ebitda_margin"] is None and r["note"] == ""


def test_a_bank_has_no_ebitda_or_ratios_to_rank():
    r = row(profile(financial_company=True))
    assert r["note"] == "financial" and r["industry"] == screen.FINANCIAL_INDUSTRY
    assert r["revenue"] is not None
    assert all(r[k] is None for k in ("ebitda", "debt_to_ebitda", "interest_cover", "current_ratio", "verdict"))


def test_old_accounts_are_listed_without_figures():
    p = profile()
    p["years"][0].update(fiscal_year=2012, period_end="2012-12-31")
    r = row(p)
    assert r["note"] == "old" and r["year"] == 2012 and r["ebitda"] is None and r["verdict"] is None


def test_a_company_that_is_not_covered():
    r = row({"cik": 2, "status": "not_covered", "years": []})
    assert r["note"] == "not_covered" and r["year"] is None and r["industry"] == screen.OTHER_INDUSTRY


@pytest.mark.parametrize("over,industry", [({"reit": True}, screen.REIT_INDUSTRY), ({"peer_groups": []}, screen.OTHER_INDUSTRY)])
def test_industry_fallbacks(over, industry):
    assert row(profile(**over))["industry"] == industry


def test_file_keeps_the_order_and_indexes_industries():
    f = screen.to_json([row(profile()), row(profile(reit=True))], AS_OF)
    col = f["fields"].index("industry")
    assert [f["industries"][r[col]] for r in f["rows"]] == ["Chemicals", screen.REIT_INDUSTRY]
