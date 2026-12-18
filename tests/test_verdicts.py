import pytest

from zscreen.altman import Zone
from zscreen.metrics import BY_KEY, MetricValue
from zscreen.verdicts import Verdict, altman_reading, judge, rate, snapshot, trend


@pytest.mark.parametrize(
    "key, value, expected",
    [
        ("debt_to_ebitda", 2.0, "strong"),  # lower is better; boundary is strong
        ("debt_to_ebitda", 3.0, "adequate"),
        ("debt_to_ebitda", 4.0, "adequate"),
        ("debt_to_ebitda", 4.01, "weak"),
        ("ebitda_interest", 8.0, "strong"),  # higher is better
        ("ebitda_interest", 3.0, "adequate"),
        ("ebitda_interest", 2.99, "weak"),
    ],
)
def test_rating_boundaries(key, value, expected):
    assert rate(BY_KEY[key], MetricValue(value)) == expected


def test_missing_value_is_na_unless_forced():
    m = BY_KEY["debt_to_ebitda"]
    assert rate(m, MetricValue(None)) == "n/a"
    assert rate(m, MetricValue(None, "neg", "weak")) == "weak"


def test_trend_direction_respects_better_sense():
    lev = BY_KEY["debt_to_ebitda"]  # tolerance 0.1 * |2 - 4| = 0.2
    assert trend(lev, [1.0, 1.5, 2.0]) == "deteriorating"
    assert trend(lev, [3.0, 2.5, 2.0]) == "improving"
    assert trend(lev, [2.0, 2.1, 2.15]) == "stable"
    assert trend(lev, [None, 2.0]) == "n/a"


def test_trend_uses_last_three_years_only():
    lev = BY_KEY["debt_to_ebitda"]
    assert trend(lev, [9.0, 9.0, 2.0, 2.0, 2.0]) == "stable"


def test_net_cash_changes_are_not_a_trend():
    assert trend(BY_KEY["net_debt_to_ebitda"], [-3.0, -2.0, -1.0]) == "stable"


def test_reading_is_plain_english():
    v = judge("debt_to_ebitda", [MetricValue(1.8), MetricValue(2.4), MetricValue(3.1)])
    assert v.rating == "adequate" and v.trend == "deteriorating"
    assert v.reading == "Debt is 3.1x EBITDA: moderate leverage, worsening over 3 years."


def test_revenue_growth_reading():
    v = judge("revenue_growth", [MetricValue(0.30), MetricValue(0.20), MetricValue(0.10)])
    assert v.reading == "Revenue grew 10.0% on the prior year, growth slowing."


def test_reading_explains_missing_value():
    v = judge("debt_to_ebitda", [MetricValue(None, "no debt tagged")])
    assert v.reading == "No debt tagged."


def _all(rating, trend_="stable"):
    return {k: Verdict(k, rating, trend_, "r") for k in BY_KEY}


def test_snapshot_overall():
    assert snapshot(_all("strong"), Zone.SAFE).overall == "strong"
    assert snapshot(_all("weak"), Zone.SAFE).overall == "weak"
    assert snapshot(_all("n/a"), None).overall == "n/a"


def test_distress_zone_caps_a_strong_view():
    assert snapshot(_all("strong"), Zone.DISTRESS).overall == "adequate"


def test_distress_with_weak_leverage_is_weak():
    v = _all("strong")
    for k in ("debt_to_ebitda", "net_debt_to_ebitda", "debt_to_capital"):
        v[k] = Verdict(k, "weak", "stable", "r")
    assert snapshot(v, Zone.DISTRESS).overall == "weak"


def test_key_points_lead_with_weak_and_worsening():
    v = _all("strong")
    v["current_ratio"] = Verdict("current_ratio", "weak", "deteriorating", "Liquidity is tight.")
    s = snapshot(v, Zone.SAFE)
    assert s.key_points[0] == "Liquidity is tight."
    assert len(s.key_points) == 3


def test_altman_reading():
    text = altman_reading("Z''", 2.0, Zone.GREY, [3.0, 2.5, 2.0])
    assert text == "Z'' of 2.00 sits in the Grey zone (between 1.10 and 2.60), down 1.00 over 2 years."
