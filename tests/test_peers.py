import json
from datetime import date

from zscreen import peers
from zscreen.metrics import BY_KEY

AS_OF = date(2026, 12, 1)
PHARMA = [["sic4:2834", "Pharmaceutical preparations"], ["sic2:28", "Chemicals and pharmaceuticals"]]
GROUPS = [{"level": "industry", "code": "sic4:2834", "label": "Pharmaceutical preparations"},
          {"level": "major group", "code": "sic2:28", "label": "Chemicals and pharmaceuticals"}]


def _row(i, lev, groups=PHARMA, period_end="2025-12-31"):
    m = BY_KEY["debt_to_ebitda"]
    return {"ticker": f"T{i}", "period_end": period_end, "groups": groups, "revenue": 500e6,
            "goodness": {"debt_to_ebitda": peers._goodness(m, lev, "weak" if lev is None else "adequate")}}


def _stats(levs, **kw):
    return peers.build_stats([_row(i, v, **kw) for i, v in enumerate(levs)], AS_OF)


def test_quartiles_are_by_quality_lower_debt_is_top():
    s = _stats([float(x) for x in range(1, 13)])  # 1x .. 12x
    st = s["groups"]["sic4:2834"]["metrics"]["debt_to_ebitda"]
    assert st["n"] == 12 and st["median"] == 6.5
    assert st["top"] < st["median"] < st["bottom"]  # top-quartile boundary is the low-debt end
    m = BY_KEY["debt_to_ebitda"]
    assert peers.place(m, 1.5, "strong", GROUPS, s)["quartile_label"] == "top quartile"
    assert peers.place(m, 11.0, "weak", GROUPS, s)["quartile_label"] == "bottom quartile"
    assert "Sector median 6.5x" in peers.place(m, 6.0, "adequate", GROUPS, s)["summary"]


def test_negative_ebitda_ranks_worst_and_does_not_flatter_the_median():
    s = _stats([1.0, 2.0, 3.0, 4.0, 5.0] + [None] * 7)  # 7 loss-makers
    st = s["groups"]["sic4:2834"]["metrics"]["debt_to_ebitda"]
    assert st["n"] == 12 and st["median"] is None  # more than half can't service debt
    m = BY_KEY["debt_to_ebitda"]
    assert peers.place(m, None, "weak", GROUPS, s)["quartile"] == 4
    assert peers.place(m, None, "n/a", GROUPS, s) is None  # unknown, not ranked


def test_net_cash_ranks_best_on_net_debt():
    m = BY_KEY["net_debt_to_ebitda"]
    rows = [{"ticker": f"T{i}", "period_end": "2025-12-31", "groups": PHARMA, "revenue": 500e6,
             "goodness": {m.key: peers._goodness(m, v, "adequate")}} for i, v in enumerate(range(1, 12))]
    s = peers.build_stats(rows, AS_OF)
    assert peers.place(m, -0.8, "strong", GROUPS, s)["quartile"] == 1


def test_falls_back_to_broader_group_when_industry_is_small():
    small = [_row(i, float(i + 1)) for i in range(4)]  # only 4 in the industry
    other = [_row(10 + i, float(i + 1), groups=[["sic4:2800", "Chemicals"], PHARMA[1]]) for i in range(8)]
    s = peers.build_stats(small + other, AS_OF)
    assert "sic4:2834" not in s["groups"]
    p = peers.place(BY_KEY["debt_to_ebitda"], 2.0, "strong", GROUPS, s)
    assert p["group"] == "Chemicals and pharmaceuticals" and p["n"] == 12 and p["level"] == "major group"


def test_stale_filers_are_not_peers():
    s = _stats([float(x) for x in range(1, 13)], period_end="2023-12-31")
    assert s["groups"] == {} and s["companies"] == 0


def test_stats_survive_json_round_trip_with_worst_values():
    s = _stats([1.0] * 3 + [None] * 9)
    back = peers.from_json(json.loads(json.dumps(peers.to_json(s))))
    assert peers.place(BY_KEY["debt_to_ebitda"], None, "weak", GROUPS, back)["quartile"] == 4


def _profile(lev):
    return {"ticker": "X", "financial_company": False, "peer_groups": GROUPS,
            "latest": {"period_end": "2025-12-31"},
            "metrics": [{"key": "debt_to_ebitda", "label": "Debt / EBITDA", "group": "Leverage",
                         "value": lev, "display": "n/a" if lev is None else f"{lev:.1f}x", "rating": "weak"}],
            "talking_points": {"for": ["No ratio rates strong or adequate."], "against": ["x"],
                               "trend": "t", "questions": ["q"]}}


def test_annotate_adds_placements_and_one_point_without_changing_ratings():
    s = _stats([float(x) for x in range(1, 13)])
    p = _profile(11.5)
    out = peers.annotate(p, s)
    assert p["metrics"][0].get("sector") is None  # input untouched
    assert out["metrics"][0]["rating"] == "weak"  # context only
    assert out["metrics"][0]["sector"]["quartile"] == 4
    tp = out["talking_points"]
    assert "bottom quartile of 12 companies in Pharmaceutical preparations" in tp["against"][-1]
    assert tp["questions"][0].startswith("Why is Debt / EBITDA weaker")
    assert peers.peer_row(p)["goodness"]["debt_to_ebitda"] == -11.5


def test_a_ratio_with_no_number_is_explained_not_shown_as_na():
    p = _profile(None)
    p["metrics"][0].update(rating="weak", display="n/a", note="EBITDA is negative with net debt outstanding")
    out = peers.annotate(p, _stats([float(x) for x in range(1, 13)]))
    line = out["talking_points"]["against"][-1]
    assert "n/a" not in line and line.endswith("(median 6.5x), because EBITDA is negative with net debt outstanding.")


def test_a_loss_is_not_quoted_as_an_interest_cover_ratio():
    # Ford, 2025: "EBIT / interest of -7.3x ... (median -2.3x)".
    sector = {"quartile": 4, "quartile_label": "bottom quartile", "n": 10, "group": "Cars", "median": -2.3,
              "median_display": "-2.3x"}
    p = {"metrics": [{"label": "EBIT / interest", "group": "Coverage", "value": -7.3, "display": "-7.3x",
                      "note": "EBIT is negative: interest is not covered", "sector": sector}]}
    _, con, questions = peers._points(p)
    assert con == ["EBIT / interest is in the bottom quartile of 10 companies in Cars, "
                   "because EBIT is negative: interest is not covered."]
    assert questions == []


def test_annotate_without_stats_or_for_financials_places_nothing():
    assert peers.annotate(_profile(2.0), None)["metrics"][0]["sector"] is None
    fin = {**_profile(2.0), "financial_company": True}
    assert peers.annotate(fin, _stats([float(x) for x in range(1, 13)]))["metrics"][0]["sector"] is None
    assert peers.peer_row(fin) is None


def test_small_companies_are_placed_but_not_counted_as_peers():
    big = [_row(i, float(i + 1)) for i in range(12)]
    tiny = [{**_row(20 + i, None), "revenue": 5e6} for i in range(20)]  # pre-revenue loss-makers
    s = peers.build_stats(big + tiny, AS_OF)
    st = s["groups"]["sic4:2834"]["metrics"]["debt_to_ebitda"]
    assert st["n"] == 12 and st["median"] == 6.5 and s["companies"] == 12
    # A tiny company is still compared with the big ones.
    assert peers.place(BY_KEY["debt_to_ebitda"], None, "weak", GROUPS, s)["quartile"] == 4


def _altman_profile(i, model, score):
    return {"ticker": f"A{i}", "peer_groups": GROUPS, "latest": {"period_end": "2025-12-31"},
            "financial_company": False, "metrics": [], "years": [{"values": {"sales": 500e6}}],
            "altman": {"primary_model": model, "primary_score": score}}


def test_altman_is_compared_only_with_peers_on_the_same_version():
    # 12 manufacturers on Z (scores 1..12) and 12 companies on Z'' (scores 10..21).
    rows = ([peers.peer_row(_altman_profile(i, "Z", float(i + 1))) for i in range(12)]
            + [peers.peer_row(_altman_profile(100 + i, "Z''", float(i + 10))) for i in range(12)])
    s = peers.build_stats(rows, AS_OF)
    mets = s["groups"]["sic4:2834"]["metrics"]
    assert mets["altman_z"]["median"] == 6.5 and mets["altman_z2"]["median"] == 15.5
    out = peers.annotate(_altman_profile(999, "Z", 3.0), s)
    a = out["altman"]["sector"]
    assert a["n"] == 12 and a["median_display"] == "6.50" and a["quartile_label"] == "bottom quartile"
    # A Z' company has no Z' peers here: no comparison rather than a mixed-scale one.
    assert peers.annotate(_altman_profile(998, "Z'", 3.0), s)["altman"]["sector"] is None
