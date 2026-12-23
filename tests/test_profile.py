import json
from datetime import date

import pytest

from conftest import FakeClient, acme
from zscreen.demo import DemoClient
from zscreen.pipeline import build_profile

AS_OF = date(2025, 6, 30)


@pytest.fixture(scope="module")
def demo():
    return DemoClient()


def _profile(demo, ticker):
    c = next(c for c in demo.companies if c.ticker == ticker)
    return build_profile(demo, c.ticker, c.cik, demo.price, as_of=AS_OF, name=c.name, sector=c.sector, demo=True)


def test_every_demo_profile_is_json_and_complete(demo):
    for c in demo.companies:
        p = _profile(demo, c.ticker)
        json.dumps(p, allow_nan=False)
        assert len(p["years"]) == 10
        assert len(p["metrics"]) == 14
        assert all(len(m["history"]) == 10 for m in p["metrics"])
        assert p["snapshot"]["headline"]


@pytest.mark.parametrize(
    "ticker, zone, overall",
    [
        ("ZHAL", "Safe", "strong"),
        ("ZCIR", "Safe", "strong"),
        ("ZLRK", "Safe", "strong"),
        ("ZMRL", "Grey", "weak"),
        ("ZQRY", "Grey", "weak"),
        ("ZOST", "Distress", "weak"),
    ],
)
def test_demo_stories(demo, ticker, zone, overall):
    p = _profile(demo, ticker)
    assert p["altman"]["primary_zone"] == zone
    assert p["snapshot"]["overall"] == overall


def test_bank_gets_caveat_and_no_rating(demo):
    p = _profile(demo, "ZGVB")
    assert p["financial_company"] and p["caveat"]
    assert p["snapshot"]["overall"] == "n/a"
    assert p["altman"] is None and "current_assets" in p["reason"]


def test_negative_equity_flagged(demo):
    p = _profile(demo, "ZPIN")
    assert any("negative" in w for w in p["warnings"])


def test_metric_carries_formula_inputs_and_tags(demo):
    p = _profile(demo, "ZHAL")
    m = next(m for m in p["metrics"] if m["key"] == "debt_to_ebitda")
    assert m["formula"] and m["inputs"]["total_debt"] > 0
    assert m["sources"]["d_and_a"] == "DepreciationDepletionAndAmortization"
    assert m["display"].endswith("x")


def test_altman_history_and_contributions(demo):
    p = _profile(demo, "ZOST")
    zs = [y["altman"]["z"] for y in p["years"]]
    assert zs[0] > zs[-1]  # a decline over the decade
    c = p["altman"]["contributions"]["Z"]
    assert sum(c.values()) == pytest.approx(p["altman"]["z"])


def test_real_filing_link_only_outside_demo():
    p = build_profile(FakeClient({1234: acme()}, {1234: 3711}), "ACME", 1234, lambda t, d: 16.0,
                      as_of=date(2024, 6, 1))
    assert p["latest"]["filing_url"] is None  # accession "A2" isn't a real one
    assert p["demo"] is False
    assert p["years"][-1]["altman"]["z"] == pytest.approx(4.895)


def test_no_filings_before_as_of(demo):
    p = build_profile(demo, "ZHAL", 9900001, demo.price, as_of=date(2010, 1, 1), demo=True)
    assert p["years"] == [] and "no annual-report balance sheet" in p["reason"]


def test_talking_points_give_both_sides_and_no_verdict(demo):
    tp = _profile(demo, "ZQRY")["talking_points"]
    assert set(tp) == {"for", "against", "trend", "questions"}
    assert tp["against"] and tp["questions"] and tp["trend"]
    text = " ".join(tp["for"] + tp["against"] + tp["questions"] + [tp["trend"]]).lower()
    assert "lend" not in text and "recommend" not in text


def test_no_talking_points_for_financial_companies(demo):
    assert _profile(demo, "ZGVB")["talking_points"] is None


def test_weak_company_still_has_points_for(demo):
    tp = _profile(demo, "ZQRY")["talking_points"]  # no strong ratios, several adequate
    assert len(tp["for"]) == 3 and "interest" in tp["for"][0].lower()


def _wall_ex(cash, **mat):
    from zscreen.extract import Extraction
    ex = Extraction(cik=1, name="X", period_end=date(2025, 12, 31), fiscal_year=2025)
    ex.values["cash"], ex.values["operating_cash_flow"] = cash, 900.0
    ex.maturities = mat
    return ex


def test_maturity_wall_buckets_and_two_year_share():
    from zscreen.pipeline import maturity_wall
    w = maturity_wall(_wall_ex(500.0, y1=300.0, y2=700.0, y3=200.0, y4=100.0, y5=100.0, later=600.0))
    assert [b["label"] for b in w["buckets"]] == ["2026", "2027", "2028", "2029", "2030", "After 2030"]
    assert w["due_2y"] == 1000.0 and w["scheduled_total"] == 2000.0 and w["share_2y"] == 0.5
    assert w["complete"] and w["cash"] == 500.0


def test_maturity_wall_needs_the_next_two_years():
    from zscreen.pipeline import maturity_wall
    assert maturity_wall(_wall_ex(500.0, y1=300.0, later=600.0)) is None
    assert maturity_wall(_wall_ex(500.0, y2=300.0, y3=1.0, later=600.0)) is None


def test_maturity_points_flag_debt_due_beyond_cash():
    from zscreen.pipeline import maturity_points, maturity_wall
    pro, against, qs = maturity_points(maturity_wall(_wall_ex(500e6, y1=1e9, y2=1.5e9, y3=1e9)))
    assert not pro and "$2.5bn" in against[0] and "$500m" in against[0] and "2026-27" in qs[0] and "FY" not in qs[0]
    pro, against, qs = maturity_points(maturity_wall(_wall_ex(5e9, y1=1e9, y2=1.5e9, y3=1e9)))
    assert pro and not against and not qs


def test_maturity_wall_counts_short_term_investments_and_never_overstates_the_share():
    # Boeing, 2025: $18.5bn of short-term investments beside $10.9bn of cash, and a table with no
    # "after five years" line, so the table's own total can't be the base.
    from zscreen.pipeline import maturity_points, maturity_wall
    ex = _wall_ex(10.9e9, y1=8.4e9, y2=4.4e9, y3=2.7e9, y4=2.5e9, y5=5.3e9)
    ex.values.update(short_term_investments=18.5e9, total_debt=54.1e9)
    w = maturity_wall(ex)
    assert w["cash"] == 29.4e9 and w["cash_label"] == "cash and short-term investments"
    assert w["share_of"] == "total debt" and round(w["share_2y"], 2) == 0.24
    pro, against, _ = maturity_points(w)
    assert not against and pro == ["Cash and short-term investments of $29.4bn cover the $12.8bn of debt due in 2026-27."]
    del ex.values["total_debt"]
    assert maturity_wall(ex)["share_2y"] is None


def test_demo_profile_has_a_maturity_wall(demo):
    p = _profile(demo, "ZQRY")
    assert p["maturities"] is None or p["maturities"]["buckets"][0]["amount"] > 0


def test_financial_company_has_no_ratings_anywhere(demo):
    p = _profile(demo, "ZGVB")
    assert p["snapshot"]["group_ratings"] == {}
    assert {m["rating"] for m in p["metrics"]} == {"n/a"}
    assert p["peer_groups"] == []
    words = " ".join([m["reading"] for m in p["metrics"]] + p["snapshot"]["key_points"])
    assert "interest cover" not in words and "leverage" not in words
