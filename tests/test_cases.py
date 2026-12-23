import json
import re

import pytest

from zscreen import cases

TOKEN = re.compile(r"\{m:-?\d+\}")


@pytest.fixture(scope="module")
def built():
    return cases.build_cases()


def test_key_risks_come_from_the_figures_and_match_each_pattern(built):
    # Key risks are worked out from the generated accounts; each pattern must produce the risks
    # it was designed to teach, no more and no fewer.
    for c in built:
        assert c["answer"]["key_risks"] == c["answer"]["expected_risks"], c["id"]


def test_every_pattern_appears_twice(built):
    patterns = [c["answer"]["pattern"] for c in built]
    assert sorted(set(patterns)) == sorted(label for label, _ in cases.PATTERNS.values())
    assert all(patterns.count(p) == 2 for p in set(patterns))


def test_each_case_has_a_profile_in_pounds_and_in_dollars(built):
    for c in built:
        assert set(c["profiles"]) == {"GBP", "USD"}
        for cur, p in c["profiles"].items():
            assert p["currency"] == cur and p["summary"] and p["years"][-1]["fiscal_year"] == cases.LAST_YEAR
            assert len(p["years"]) == c["years"] and 5 <= c["years"] <= 10
            assert all(y["filing_url"] is None for y in p["years"])  # made up: nothing to link to


def test_the_tools_verdict_agrees_with_the_expected_call(built):
    expected = {"lend": {"Strong"}, "conditions": {"Adequate", "Weak"}, "decline": {"Weak"}}
    for c in built:
        assert c["profiles"]["GBP"]["summary"]["verdict"] in expected[c["answer"]["call"]], c["id"]


def test_cash_and_equity_add_up_from_year_to_year(built):
    # A careful student will check: cash moves by free cash flow, borrowing, shares sold and dividends.
    for c in built:
        ys = [y["values"] for y in c["profiles"]["GBP"]["years"]]
        for a, b in zip(ys, ys[1:]):
            moved = b["fcf"] + b["total_debt"] - a["total_debt"] + b["equity_raised"] - b["dividends"]
            assert b["cash"] - a["cash"] == pytest.approx(moved, abs=10), c["id"]
            kept = b["net_income"] + b["equity_raised"] - b["dividends"]
            assert b["book_equity"] - a["book_equity"] == pytest.approx(kept, abs=10), c["id"]


def test_no_company_asks_for_a_loan_its_own_cash_could_easily_cover(built):
    for c in built:
        if c["answer"]["call"] != "decline" or "payouts" in c["answer"]["key_risks"]:
            asked = float(re.search(r"\{m:(\d+)\}", c["ask"]).group(1))
            assert c["profiles"]["GBP"]["years"][-1]["values"]["cash"] < 2 * asked, c["id"]


def test_dividends_beyond_free_cash_flow_are_always_a_key_risk(built):
    for c in built:
        ys = [y["values"] for y in c["profiles"]["GBP"]["years"]][1:]
        paid = sum(y["dividends"] for y in ys)
        if paid and paid > sum(y["fcf"] for y in ys):
            assert "payouts" in c["answer"]["key_risks"], c["id"]


def test_the_stress_includes_the_loan_being_asked_for(built):
    c = next(c for c in built if c["id"] == "c5")
    v = c["profiles"]["GBP"]["years"][-1]["values"]
    loan = float(re.search(r"\{m:(\d+)\}", c["ask"]).group(1))
    assert f"{(v['total_debt'] + loan) / v['ebitda']:.1f}× with the new loan" in c["answer"]["why"]
    assert "with the new loan included" in c["answer"]["twist"]


def test_only_the_debt_being_refinanced_moves_to_the_new_rate(built):
    c = next(c for c in built if c["id"] == "c3")
    v, wall = c["profiles"]["GBP"]["years"][-1]["values"], c["profiles"]["GBP"]["maturities"]
    new = wall["due_2y"] * 0.08 + (v["total_debt"] - wall["due_2y"]) * 0.032
    shown = [float(x) for x in re.findall(r"\{m:(\d+)\}", c["answer"]["twist"])]
    assert shown[2] == pytest.approx(new, abs=10)
    assert "8% today" in c["description"]  # the student is given the rate


def test_calls_and_texts_are_well_formed(built):
    calls = {cid for cid, _ in cases.CALLS}
    for c in built:
        a = c["answer"]
        assert a["call"] in calls and set(a["acceptable"]) <= calls and a["call"] not in a["acceptable"]
        for text in (c["description"], c["ask"], a["why"], a["twist"], *a["findings"].values()):
            assert "{" not in TOKEN.sub("", text) and "}" not in TOKEN.sub("", text), text
            assert not re.search(r"\b(None|nan|inf)\b", text), text
        assert set(a["findings"]) == {r for r, _ in cases.RISKS}


def test_the_same_cases_every_build(built):
    again = cases.build_cases()
    assert json.dumps(again, sort_keys=True) == json.dumps(built, sort_keys=True)


def test_the_answer_isnt_in_the_index(built):
    index = cases.case_index(built)
    text = json.dumps(index)
    assert "answer" not in text and "pattern" not in text
    assert [c["id"] for c in index["cases"]] == [c["id"] for c in built]


def test_nice_rounds_loan_requests():
    assert cases.nice(71_405_523) == 71_000_000
    assert cases.nice(1_270_000_000) == 1_300_000_000
