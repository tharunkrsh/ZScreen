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


def test_cash_outflow_is_not_a_negative_repayment():
    p = _profile("weak", [_metric("debt_to_ebitda", 3.1, "adequate")], risk=_risk(5, cfo_debt="-28%"))
    assert _rows(summary.build(p))["debt"]["evidence"] == ("Debt equals 3.1 years of operating earnings; "
                                                          "operations used more cash than they brought in")
    p = _profile("weak", [_metric("debt_to_ebitda", 3.1, "adequate")], risk=_risk(5, cfo_debt="0%"))
    assert _rows(summary.build(p))["debt"]["evidence"].endswith("would repay less than 1% of it")


def test_a_missing_figure_is_never_blamed_on_the_filing():
    p = _profile("weak", [_metric("ebit_interest", None, "n/a", inputs={"ebit": 5e9}),
                          _metric("current_ratio", 1.1, "adequate")])
    assert _rows(summary.build(p))["interest_cover"]["evidence"] == "ZScreen couldn't find an interest figure in the filing"
    # Verizon, 2025: only capital spending wasn't found.
    q = summary.check_next(_with_altman(p, "Grey", {"operating_cash_flow": 37e9}))
    assert q[0]["text"] == "Not measurable: ZScreen couldn't find capital spending in the filing"


def _with_altman(p, zone, values, wall=None):
    p["altman"] = {"primary_zone": zone}
    p["years"][-1]["values"] = values
    p["maturities"] = wall
    return p


def test_check_next_points_to_cash_flow_cover_and_near_term_debt_in_grey_or_distress():
    p = _with_altman(_profile("weak", [_metric("ebit_interest", 3.3, "adequate", inputs={"ebit": 3.3e9, "interest_expense": 1e9})]),
                     "Distress", {"fcf": -4.9e9, "cash": 1.9e9},
                     {"fiscal_year": 2025, "due_2y": 5.1e9, "cash": 1.9e9})
    assert summary.check_next(p) == [
        {"label": "Free cash flow", "text": "-$4.9bn in 2025: the business used more cash than it made"},
        {"label": "Interest cover", "text": "3.3× in 2025"},
        {"label": "Debt due within two years", "text": "$5.1bn due in 2026-27, against $1.9bn of cash"},
    ]


def test_check_next_only_outside_the_safe_zone():
    p = _with_altman(_profile("strong", []), "Safe", {"fcf": 1e9})
    assert summary.check_next(p) is None
    grey = summary.check_next(_with_altman(_profile("adequate", []), "Grey", {"debt_current": 2e8, "cash": 5e8}))
    assert grey[2] == {"label": "Debt due within a year", "text": "$200m at the end of 2025, against $500m of cash"}
    assert grey[0]["text"].startswith("Not measurable")
