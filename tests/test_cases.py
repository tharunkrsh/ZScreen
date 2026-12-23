import json
import re

import pytest

from zscreen import cases
from zscreen.model_answers import NO_TITLES, TITLES

TOKEN = re.compile(r"\{m:-?\d+\}")


@pytest.fixture(scope="module")
def built():
    return cases.build_cases()


def test_key_risks_come_from_the_figures_and_match_each_pattern(built):
    # Key risks are worked out from the generated accounts; each pattern must produce the risks
    # it was designed to teach, no more and no fewer.
    for c in built:
        assert c["answer"]["key_risks"] == c["answer"]["expected_risks"], c["id"]


def test_every_case_is_a_different_story(built):
    patterns = [c["answer"]["pattern"] for c in built]
    assert len(built) == 10 and sorted(patterns) == sorted(label for label, _ in cases.PATTERNS.values())
    assert len({c["name"] for c in built}) == len({c["industry"] for c in built}) == 10
    assert len({(c["answer"]["call"], tuple(c["answer"]["key_risks"])) for c in built}) == 10  # no two share an answer


def test_ids_of_removed_cases_are_not_reused(built):
    # A reader's saved answer is kept in the browser under the id.
    assert not {c["id"] for c in built} & {"c6", "c7", "c8", "c9", "c10"}


def test_each_case_has_a_profile_in_pounds_and_in_dollars(built):
    for c in built:
        assert set(c["profiles"]) == {"GBP", "USD"}
        for cur, p in c["profiles"].items():
            assert p["currency"] == cur and p["summary"] and p["years"][-1]["fiscal_year"] == cases.LAST_YEAR
            assert len(p["years"]) == c["years"] and 5 <= c["years"] <= 10
            assert all(y["filing_url"] is None for y in p["years"])  # made up: nothing to link to


def test_the_tools_verdict_agrees_with_the_call_or_the_twist_says_why_not(built):
    expected = {"lend": {"Strong"}, "conditions": {"Adequate", "Weak"}, "decline": {"Weak"}}
    for c in built:
        verdict = c["profiles"]["GBP"]["summary"]["verdict"]
        agrees = verdict in expected[c["answer"]["call"]]
        assert agrees != ("credit profile" in c["answer"]["twist"]), c["id"]
        named = re.search(r"credit profile says (\w+)", c["answer"]["twist"])
        assert named is None or named.group(1) == verdict, c["id"]
        if "credit profile looks healthy" in c["answer"]["twist"]:
            assert verdict == "Strong", c["id"]


def test_cash_and_equity_add_up_from_year_to_year(built):
    # A careful student will check: cash moves by free cash flow, borrowing, shares and property
    # sold, and dividends.
    for c in built:
        ys = [y["values"] for y in c["profiles"]["GBP"]["years"]]
        for a, b in zip(ys, ys[1:]):
            moved = b["fcf"] + b["total_debt"] - a["total_debt"] + b["equity_raised"] + b["asset_sales"] - b["dividends"]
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


def _tokens(text):
    return [float(x) for x in re.findall(r"\{m:(-?\d+)\}", text)]


def test_growing_company_would_not_need_the_loan_if_customers_paid_as_before(built):
    c = next(c for c in built if c["id"] == "c11")
    ys = [y["values"] for y in c["profiles"]["GBP"]["years"]]
    freed, asked = _tokens(c["answer"]["twist"])
    assert freed == pytest.approx(ys[-1]["receivables"] - ys[-1]["sales"] * ys[0]["receivables"] / ys[0]["sales"], abs=10)
    assert _tokens(c["answer"]["why"])[2] == ys[-1]["total_debt"] + asked  # debt with the loan, against the invoices
    assert freed > asked == _tokens(c["ask"])[0] and "more than the" in c["answer"]["twist"]
    assert all(b["net_income"] > a["net_income"] for a, b in zip(ys, ys[1:])) and ys[-1]["fcf"] < 0


def test_ratios_without_the_gain(built):
    c = next(c for c in built if c["id"] == "c12")
    v, why = c["profiles"]["GBP"]["years"][-1]["values"], c["answer"]["why"]
    own = v["ebit"] - v["one_off_gain"]
    assert f"covers interest {own / v['interest_expense']:.1f}×, not the {v['ebit'] / v['interest_expense']:.1f}×" in why
    assert f"debt is {v['total_debt'] / (own + v['d_and_a']):.1f}× EBITDA" in why
    assert c["profiles"]["GBP"]["one_offs"]  # the full analysis flags it too
    rent = _tokens(c["description"])[1]
    before = c["profiles"]["GBP"]["years"][-2]["values"]
    # Sold in December: 2025 bears the old interest, and only 2026 gets the saving.
    assert v["interest_expense"] == pytest.approx(before["interest_expense"], abs=10)
    next_year = before["interest_expense"] * v["total_debt"] / before["total_debt"]
    assert f"still only {(own - rent) / next_year:.1f}× cover" in c["answer"]["twist"]


def test_regulated_debt_stays_under_its_cap_with_the_loan(built):
    c = next(c for c in built if c["id"] == "c13")
    v, network = c["profiles"]["GBP"]["years"][-1]["values"], _tokens(c["description"])[0]
    share = (v["total_debt"] + _tokens(c["ask"])[0]) / network
    assert share < 0.70 and f"{share:.0%} of the network's value" in c["answer"]["why"]


def test_shrinking_company_can_repay_early_but_not_at_the_end(built):
    c = next(c for c in built if c["id"] == "c14")
    v, loan = c["profiles"]["GBP"]["years"][-1]["values"], _tokens(c["ask"])[0]
    assert v["fcf"] * 0.91 + v["fcf"] > loan + 2 * loan * 0.08  # two years, even as cash flow shrinks
    then, today = _tokens(c["answer"]["twist"])
    assert today == pytest.approx(v["ebitda"], abs=10)
    assert f"{(v['total_debt'] + loan) / then:.1f}× EBITDA" in c["answer"]["twist"]


def test_takeover_is_judged_after_the_deal(built):
    c = next(c for c in built if c["id"] == "c15")
    v, price = c["profiles"]["GBP"]["years"][-1]["values"], _tokens(c["ask"])[0]
    _, t_ebit, t_da, saving = _tokens(c["description"])
    ebitda = v["ebitda"] + t_ebit + t_da
    lev, planned = (v["total_debt"] + price) / ebitda, (v["total_debt"] + price) / (ebitda + saving)
    assert f"{lev:.1f}× after the deal" in c["answer"]["findings"]["high_leverage"]
    assert f"will be {planned:.1f}× EBITDA" in c["description"] and f"Without them it is {lev:.1f}×" in c["answer"]["twist"]
    assert t_ebit < price * 0.08  # the target can't pay the interest on its own price


def test_calls_and_texts_are_well_formed(built):
    calls = {cid for cid, _ in cases.CALLS}
    for c in built:
        a = c["answer"]
        assert a["call"] in calls and set(a["acceptable"]) <= calls and a["call"] not in a["acceptable"]
        memo = [p for s in a["model"] for p in s["points"]]
        for text in (c["description"], c["ask"], a["why"], a["twist"], *a["findings"].values(), *memo):
            assert "{" not in TOKEN.sub("", text) and "}" not in TOKEN.sub("", text), text
            assert not re.search(r"\b(None|nan|inf)\b", text), text
        assert set(a["findings"]) == {r for r, _ in cases.RISKS}


def _memo(built, case_id):
    c = next(c for c in built if c["id"] == case_id)
    return c, c["profiles"]["GBP"]["years"][-1]["values"], {s["title"]: " ".join(s["points"]) for s in c["answer"]["model"]}


def test_every_model_answer_fits_a_page_and_agrees_with_the_call(built):
    starts = {"lend": "Lend the", "conditions": "Lend ", "decline": "Decline the"}
    for c in built:
        memo, call = c["answer"]["model"], c["answer"]["call"]
        assert [s["title"] for s in memo] == list(NO_TITLES if call == "decline" else TITLES), c["id"]
        assert memo[0]["points"][0].startswith(starts[call]), c["id"]
        assert 200 <= sum(len(p.split()) for s in memo for p in s["points"]) <= 330, c["id"]
        ways = memo[-1]["points"]
        assert ways[0].startswith("First:") and ways[1].startswith("Second:"), c["id"]


def test_model_answers_quote_the_same_ratios_as_the_short_answers(built):
    # Each of these is worked out separately in cases.py and model_answers.py.
    for case_id, quoted in {"c1": ["6.0×", "1.2×"], "c3": ["5.3×", "2.6×"], "c13": ["5.6×", "2.8×", "66%"],
                            "c14": ["2.1×"], "c5": ["4.4×"], "c15": ["4.1×", "2.4×"], "c4": ["17 months"]}.items():
        c, _, memo = _memo(built, case_id)
        for q in quoted:
            assert q in memo["The figures"] and q in c["answer"]["why"] + c["answer"]["twist"], (case_id, q)


def test_model_answer_figures(built):
    c, v, memo = _memo(built, "c2")  # the fire year would pass the proposed covenants
    fire = c["profiles"]["GBP"]["years"][4]["values"]
    loan = _tokens(c["ask"])[0]
    assert (v["total_debt"] + loan) / fire["ebitda"] < 2.5 and fire["ebit"] / (v["interest_expense"] + loan * 0.06) > 4

    # Dividends must fall once old and new debt are both being repaid.
    due = [b["amount"] for b in c["profiles"]["GBP"]["maturities"]["buckets"]]
    free = v["fcf"] - loan * 0.06 * 0.75 - loan / 5 - due[1]
    assert f"fall by about {1 - free / v['dividends']:.0%}" in memo["Main risks"]

    c, v, memo = _memo(built, "c11")
    assert 1 < _tokens(c["ask"])[0] / -v["fcf"] < 2  # "lasts under two years"
    assert v["receivables"] * 0.8 > v["total_debt"] + _tokens(c["ask"])[0]  # "barely more than"

    c, v, memo = _memo(built, "c12")
    homes = _tokens(memo["How the loan gets repaid"])[0]
    assert homes == pytest.approx(v["asset_sales"] / 11, abs=10)
    assert homes * (58 - 11) > v["total_debt"] + _tokens(c["ask"])[0]  # "may be worth more than its debt"

    c, v, memo = _memo(built, "c14")
    cash, loan, old, left = _tokens(memo["How the loan gets repaid"])
    due = [b["amount"] for b in c["profiles"]["GBP"]["maturities"]["buckets"]]
    assert old == pytest.approx(sum(due[:3]), abs=10) and left == pytest.approx(v["total_debt"] - old, abs=10)
    assert cash > loan + old  # three years of cash covers both

    c, v, memo = _memo(built, "c5")
    lent, asked, own, cash = _tokens(memo["Recommendation"])
    assert lent + own == asked and own < cash == v["cash"]

    c, v, memo = _memo(built, "c15")
    ours = _tokens(memo["Terms"])[1]
    cash, us, old, low, *_ = _tokens(memo["How the loan gets repaid"])
    due = [b["amount"] for b in c["profiles"]["GBP"]["maturities"]["buckets"]]
    assert us == ours and old == pytest.approx(due[1], abs=10)
    assert cash > low > us + old  # still covers old and new debt if profit is lower
    lent, price, owners = _tokens(memo["Recommendation"])
    assert lent + owners == price and {lent, owners} <= set(_tokens(c["answer"]["why"]))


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
