"""The plain-English summary: rows, verdict sentence and chart must agree with the profile."""

from zscreen import summary


def _metric(key, value, rating, trend="stable", inputs=None, weak=4.0):
    return {"key": key, "value": value, "rating": rating, "trend": trend, "inputs": inputs or {},
            "thresholds": {"strong": 2.0, "weak": weak},
            "history": [{"period_end": f"{y}-12-31", "value": value} for y in (2023, 2024, 2025)]}


def _profile(overall="adequate", metrics=(), risk=None, groups=None, zone="Safe"):
    return {
        "financial_company": False,
        "years": [{"fiscal_year": y, "period_end": f"{y}-12-31"} for y in (2023, 2024, 2025)],
        "metrics": list(metrics),
        "snapshot": {"overall": overall, "risk_profile": risk, "group_ratings": groups or {}},
        "altman": {"primary_zone": zone},
    }


def _risk(base, debt_ebitda="3.1x", cfo_debt="16%", adjustments=()):
    return {"base_level": base, "level": base, "adjustments": list(adjustments),
            "basis": [{"label": "Debt / EBITDA", "display": debt_ebitda, "level": base},
                      {"label": "Operating cash flow / debt", "display": cfo_debt, "level": base}]}


def _rows(s):
    return {r["key"]: r for r in s["rows"]}


def test_operating_loss_reads_not_covered_with_the_interest_bill():
    p = _profile("weak", [
        _metric("debt_to_ebitda", None, "n/a"),
        _metric("ebit_interest", -7.3, "weak", "deteriorating", {"ebit": -9.2e9, "interest_expense": 1.26e9}),
        _metric("current_ratio", 1.1, "adequate", "deteriorating"),
    ], zone="Grey")
    s = summary.build(p)
    rows = _rows(s)
    assert s["verdict"] == "Weak"
    assert rows["interest_cover"]["result"] == "Not covered"
    assert rows["interest_cover"]["evidence"] == "An operating loss against $1.3bn of interest in 2025"
    assert rows["debt"]["result"] == "Not measurable"
    assert s["sentence"].startswith("Operating profit did not cover interest costs in 2025")
    assert rows["direction"]["result"] == "Deteriorating"
    assert s["chart"]["row"] == "interest_cover" and s["chart"]["reference"]["value"] == 1.0


def test_debt_row_follows_the_risk_profile_not_one_ratio():
    # Debt / EBITDA alone is adequate, but cash flow to debt pulls the risk profile to aggressive.
    p = _profile("weak", [
        _metric("debt_to_ebitda", 3.1, "adequate", "improving"),
        _metric("ebit_interest", 8.3, "strong", "improving", {"ebit": 1, "interest_expense": 1}),
        _metric("current_ratio", 1.5, "strong", "improving"),
    ], risk=_risk(5))
    s = summary.build(p)
    assert _rows(s)["debt"]["result"] == "High"
    assert _rows(s)["debt"]["evidence"] == ("Debt equals 3.1 years of operating earnings; "
                                           "a year's operating cash flow would repay 16% of it")
    assert s["sentence"] == "Debt is high relative to earnings and cash flow, and the position has strengthened since 2023."


def test_distress_zone_is_named_when_it_drives_the_verdict():
    p = _profile("weak", [
        _metric("debt_to_ebitda", 3.0, "adequate"),
        _metric("ebit_interest", 3.6, "adequate", inputs={"ebit": 1, "interest_expense": 1}),
        _metric("current_ratio", 0.9, "weak"),
    ], risk=_risk(4, "3.0x", "30%"), groups={"Liquidity": "adequate"}, zone="Distress")
    s = summary.build(p)
    assert "Altman bankruptcy-risk score is in the distress zone" in s["sentence"]


def test_liquidity_row_uses_the_group_rating_and_names_the_weak_measure():
    p = _profile("adequate", [
        _metric("debt_to_ebitda", 1.3, "strong"),
        _metric("ebit_interest", 7.4, "strong", inputs={"ebit": 1, "interest_expense": 1}),
        _metric("current_ratio", 1.5, "strong"),
        _metric("quick_ratio", 0.5, "weak"),
    ], risk=_risk(2, "1.3x", "59%"), groups={"Liquidity": "weak"})
    rows = _rows(summary.build(p))
    assert rows["liquidity"]["result"] == "Tight"
    assert rows["liquidity"]["evidence"].endswith("but only 0.5× excluding inventory")


def test_plain_years_and_no_summary_for_financial_companies():
    p = _profile("strong", [_metric("debt_to_ebitda", 0.5, "strong")], risk=_risk(1, "0.5x", "181%"))
    s = summary.build(p)
    assert s["year"] == 2025 and "FY" not in s["sentence"]
    assert _rows(s)["debt"]["evidence"] == "Debt equals 0.5 years of operating earnings; a year's operating cash flow exceeds it"
    assert summary.build({**p, "financial_company": True}) is None
    assert summary.build({**p, "snapshot": {"overall": "n/a"}}) is None


def test_liquidity_lifted_by_cash_says_so():
    p = _profile("adequate", [
        _metric("debt_to_ebitda", 1.6, "strong"),
        _metric("ebit_interest", 6.8, "strong", inputs={"ebit": 1, "interest_expense": 1}),
        _metric("current_ratio", 0.4, "weak"),
        _metric("cash_to_st_debt", 3.1, "strong"),
    ], risk=_risk(2, "1.6x", "63%"), groups={"Liquidity": "adequate"})
    row = _rows(summary.build(p))["liquidity"]
    assert row["result"] == "Adequate"
    assert row["evidence"] == ("Short-term assets cover short-term obligations 0.4×, "
                               "but cash covers the debt due within a year 3.1×")
