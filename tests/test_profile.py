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
    assert p["years"] == [] and "no 10-K" in p["reason"]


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
