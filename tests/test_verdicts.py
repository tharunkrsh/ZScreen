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


@pytest.mark.parametrize("history,text", [
    # Shell, 2025: a smaller fall isn't "growth accelerating".
    ([-0.17, -0.10, -0.06], "Revenue fell 6.0% on the prior year, a smaller fall than two years earlier."),
    ([-0.02, -0.04, -0.06], "Revenue fell 6.0% on the prior year, a steeper fall than two years earlier."),
    ([0.05, 0.01, -0.06], "Revenue fell 6.0% on the prior year, after growing two years earlier."),
    ([None, 0.05, -0.06], "Revenue fell 6.0% on the prior year, after growing a year earlier."),
    ([-0.06], "Revenue fell 6.0% on the prior year."),
    ([0.05, 0.05, 0.0001], "Revenue was flat on the prior year."),
])
def test_revenue_fall_readings(history, text):
    assert judge("revenue_growth", [MetricValue(h) for h in history]).reading == text


def test_uncovered_interest_has_no_ratio_and_no_false_improvement():
    # A loss over a bigger interest bill gives a "better" ratio; it isn't an improvement.
    loss = [MetricValue(v, "EBIT is negative: interest is not covered", "weak") for v in (-9.0, -5.0, -2.0)]
    v = judge("ebit_interest", loss)
    assert v.trend == "stable" and v.reading == "EBIT is negative: interest is not covered."
    v = judge("ebit_interest", [MetricValue(4.0), *loss[1:]])
    assert v.reading == "EBIT is negative: interest is not covered, worsening over 3 years."


def test_reading_explains_missing_value():
    v = judge("debt_to_ebitda", [MetricValue(None, "total debt figure not found")])
    assert v.reading == "Total debt figure not found."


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


# --- six-level financial risk profile ---
from zscreen.verdicts import Verdict, risk_profile  # noqa: E402


def _v(rating):
    return Verdict("ebitda_interest", rating, "stable", "")


@pytest.mark.parametrize("ratio,level", [(1.0, 1), (1.5, 2), (1.99, 2), (2.0, 3), (3.5, 4), (4.5, 5), (5.0, 6)])
def test_debt_ebitda_scale(ratio, level):
    vals = {"total_debt": ratio * 100, "ebit": 100, "d_and_a": 0}
    assert risk_profile(vals, {}, {}, None)["basis"][0]["level"] == level


@pytest.mark.parametrize("ratio,level", [(0.51, 1), (0.5, 2), (0.3, 3), (0.2, 4), (0.12, 5), (0.10, 6), (-0.1, 6)])
def test_cfo_debt_scale(ratio, level):
    vals = {"total_debt": 100, "operating_cash_flow": ratio * 100}
    assert risk_profile(vals, {}, {}, None)["basis"][0]["level"] == level


def test_risk_profile_rounds_to_weaker_and_adjusts():
    vals = {"total_debt": 250, "ebit": 100, "d_and_a": 0, "operating_cash_flow": 35}  # 2.5x -> 3, 14% -> 5
    rp = risk_profile(vals, {"ebitda_interest": _v("weak")}, {"Liquidity": "weak"}, None)
    assert rp["base_level"] == 4 and rp["level"] == 6 and rp["key"] == "highly_leveraged"
    assert len(rp["adjustments"]) == 2


def test_risk_profile_no_adjustment_listed_at_floor():
    vals = {"total_debt": 900, "ebit": 100, "d_and_a": 0, "operating_cash_flow": 10}
    rp = risk_profile(vals, {"ebitda_interest": _v("weak")}, {"Liquidity": "weak"}, None)
    assert rp["level"] == 6 and rp["adjustments"] == []


def test_risk_profile_distress_floor_and_no_debt():
    from zscreen.altman import Zone

    vals = {"total_debt": 0, "ebit": 100, "d_and_a": 0, "operating_cash_flow": 50}
    assert risk_profile(vals, {}, {}, None)["level"] == 1
    rp = risk_profile(vals, {}, {}, Zone.DISTRESS)
    assert rp["level"] == 5 and "Distress" in rp["adjustments"][0]


def test_risk_profile_needs_debt_figure():
    assert risk_profile({"ebit": 1, "d_and_a": 1, "operating_cash_flow": 1}, {}, {}, None) is None


# Little debt and strong cash flow, so the core ratios alone say minimal.
LIGHT_DEBT = {"total_debt": 100, "d_and_a": 200, "operating_cash_flow": 200, "interest_expense": 10}


@pytest.mark.parametrize("ebit,level", [(-5, 3), (9, 3), (10, 1), (50, 1)])
def test_profile_not_strong_when_profit_does_not_cover_interest(ebit, level):
    rp = risk_profile({**LIGHT_DEBT, "ebit": ebit}, {}, {}, None)
    assert rp["base_level"] == 1 and rp["level"] == level
    assert any("doesn't cover interest" in a for a in rp["adjustments"]) == (level == 3)
    assert snapshot(_all("strong"), Zone.SAFE, {**LIGHT_DEBT, "ebit": ebit}).overall == ("adequate" if level == 3 else "strong")


def test_uncovered_interest_never_improves_a_weaker_profile():
    vals = {"total_debt": 900, "ebit": 5, "d_and_a": 95, "operating_cash_flow": 50, "interest_expense": 10}
    assert risk_profile(vals, {}, {}, None)["level"] == 6


def test_uncovered_interest_caps_the_average_when_debt_is_not_tagged():
    s = snapshot(_all("strong"), Zone.SAFE, {"ebit": 5, "interest_expense": 10})
    assert s.risk_profile is None and s.overall == "adequate"


def test_the_page_explains_the_cutoffs_actually_used():
    import json
    from pathlib import Path

    from zscreen import verdicts as vd

    shown = json.loads((Path(__file__).parents[1] / "web/src/lib/riskScale.json").read_text(encoding="utf-8"))
    assert shown["debt_ebitda_max"] == vd.DEBT_EBITDA_MAX
    assert shown["cash_flow_debt_min"] == vd.CFO_DEBT_MIN
    assert shown["thin_cover_below"] == BY_KEY["ebitda_interest"].weak
    assert shown["group_weights"] == vd._GROUP_WEIGHT
    a, s = shown["adequate_from"], shown["strong_from"]
    assert [vd._avg_to_rating(x) for x in (s, s - 0.01, a, a - 0.01)] == ["strong", "adequate", "adequate", "weak"]
    light = {**LIGHT_DEBT, "ebit": 5}
    assert risk_profile(light, {}, {}, None)["level"] == shown["uncovered_level"]
    assert risk_profile({**light, "ebit": 50}, {}, {}, Zone.DISTRESS)["level"] == shown["distress_level"]
