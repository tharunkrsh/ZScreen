"""The downside case: ratios recalculated for operating profit falling 10/20/30%."""

from zscreen import downside


def _profile(**values):
    return {"financial_company": False,
            "years": [{"fiscal_year": 2025, "period_end": "2025-12-31", "values": values}]}


def test_ratios_recalculated_with_debt_interest_and_depreciation_unchanged():
    d = downside.build(_profile(ebit=100.0, d_and_a=50.0, total_debt=450.0, interest_expense=20.0))
    debt, cover = d["rows"]
    assert d["falls"] == [0.0, 0.10, 0.20, 0.30]
    # EBITDA = EBIT + D&A; only EBIT falls.
    assert [round(c["value"], 3) for c in debt["cells"]] == [3.0, round(450 / 140, 3), round(450 / 130, 3), 3.75]
    assert [round(c["value"], 2) for c in cover["cells"]] == [5.0, 4.5, 4.0, 3.5]
    assert [c["rating"] for c in cover["cells"]] == ["adequate"] * 4


def test_headroom_lines_use_the_same_rules_as_the_ratings():
    d = downside.build(_profile(ebit=100.0, d_and_a=50.0, total_debt=450.0, interest_expense=20.0))
    # Interest 20 against profit 100: an 80% fall still just covers it, 81% doesn't.
    assert d["lines"][0] == "Operating profit could fall 80% before it stops covering the 2025 interest bill."
    # Debt / EBITDA passes 4.0x (weak) when EBITDA < 112.5, i.e. EBIT falls more than 37.5%.
    assert d["lines"][1] == "Debt / EBITDA turns weak once operating profit falls 38%."


def test_profit_already_short_of_interest_is_said_plainly():
    short = downside.build(_profile(ebit=10.0, d_and_a=50.0, total_debt=450.0, interest_expense=20.0))
    assert short["lines"][0] == "Operating profit already falls short of the 2025 interest bill."
    level = downside.build(_profile(ebit=20.0, d_and_a=50.0, total_debt=450.0, interest_expense=20.0))
    assert level["lines"][0] == ("Operating profit only just covers the 2025 interest bill: "
                                 "a 1% fall would leave it short.")


def test_operating_loss_and_missing_figures():
    loss = downside.build(_profile(ebit=-5.0, d_and_a=50.0, total_debt=450.0, interest_expense=20.0))
    assert loss["rows"] == [] and "already an operating loss" in loss["lines"][0]
    no_interest = downside.build(_profile(ebit=100.0, d_and_a=50.0, total_debt=450.0))
    assert [r["key"] for r in no_interest["rows"]] == ["debt_to_ebitda"]
    assert downside.build(_profile(total_debt=450.0)) is None
    assert downside.build({**_profile(ebit=1.0), "financial_company": True}) is None
