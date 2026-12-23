"""Sector comparison: how a company's ratios sit among its peers.

Two steps, both on plain numbers:

1. `build_stats(rows)` takes the latest ratios of many companies, each tagged with its peer groups
   (see classify.py), and gives the quartiles and median of each ratio in each group.
2. `annotate(profile, stats)` places one company against them: for each ratio, the narrowest peer
   group with at least MIN_PEERS companies, the median, and which quartile the company is in.

The comparison is context only: it never changes a rating or the risk profile.

The Altman score is compared too, but only with peers scored on the same version (Z, Z' or
Z''): the versions use different weights and scales, so each is its own "ratio" here.

Ranking rules:
- Quartiles are by quality, not size: "top quartile" is the best quarter for that ratio, so for
  debt / EBITDA it is the lowest debt.
- A ratio that is forced weak with no value (negative EBITDA, negative equity larger than debt)
  ranks as the worst, so loss-makers don't flatter the median.
- Net cash ranks as the best on net debt / EBITDA (its value is negative).
"""

from __future__ import annotations

import copy
import math
from datetime import date, timedelta
from typing import Any

from .altman import CUTOFFS, SCORE_FIELD
from .metrics import BY_KEY, Metric, MetricValue
from .verdicts import fmt


def _altman_metric(model: str) -> Metric:
    distress, safe = CUTOFFS[model]

    def unused(_v, _p) -> MetricValue:  # placed from the profile's score, never computed here
        return MetricValue(None)

    return Metric(f"altman_{SCORE_FIELD[model]}", f"Altman {model}", "Altman",
                  "score", "", (), True, safe, distress, unused)


ALTMAN_BY_MODEL = {model: _altman_metric(model) for model in CUTOFFS}
_ALL = {**BY_KEY, **{m.key: m for m in ALTMAN_BY_MODEL.values()}}

MIN_PEERS = 10
# Only companies with at least this much revenue count as peers, so pre-revenue start-ups don't
# drag the medians (pharma's median operating margin is -135% with them, 9.9% without). Any
# company, whatever its size, is still placed against these peers.
MIN_PEER_REVENUE = 100e6
STALE_AFTER = timedelta(days=548)  # about 18 months: older latest 10-Ks don't count as peers
QUARTILES = ("top quartile", "second quartile", "third quartile", "bottom quartile")
_WORST = -math.inf  # goodness of a ratio forced weak with no value
TALKING_GROUPS = ("Leverage", "Coverage", "Cash flow")


def _goodness(m: Metric, value: float | None, rating: str | None) -> float | None:
    """Higher is better, whatever the ratio. None when the company can't be ranked on it."""
    if value is None:
        return _WORST if rating == "weak" else None
    return value if m.higher_is_better else -value


def _natural(m: Metric, g: float) -> float | None:
    if g == _WORST:
        return None
    return g if m.higher_is_better else -g


def _quantile(sorted_vals: list[float], q: float) -> float:
    """Linear-interpolated quantile; -inf values stay -inf."""
    pos = (len(sorted_vals) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    a, b = sorted_vals[lo], sorted_vals[hi]
    if lo == hi or a == b:
        return a
    if math.isinf(a) or math.isinf(b):
        return a if pos - lo < 0.5 else b
    return a + (b - a) * (pos - lo)


def peer_row(profile: dict[str, Any]) -> dict[str, Any] | None:
    """What the stats need from one company profile, or None if it isn't a peer for anyone."""
    groups = profile.get("peer_groups") or []
    latest = profile.get("latest") or {}
    if not groups or not latest.get("period_end") or profile.get("financial_company"):
        return None
    goodness = {}
    for met in profile.get("metrics", []):
        m = BY_KEY.get(met["key"])
        if m is None:
            continue
        g = _goodness(m, met["value"], met["rating"])
        if g is not None:
            goodness[met["key"]] = g
    a = profile.get("altman")
    if a and a.get("primary_score") is not None and a.get("primary_model") in ALTMAN_BY_MODEL:
        goodness[ALTMAN_BY_MODEL[a["primary_model"]].key] = a["primary_score"]
    years = profile.get("years") or [{}]
    revenue = (years[-1].get("values") or {}).get("sales")
    if (profile.get("currency") or "USD") != "USD":
        # The revenue floor is in dollars and nothing is converted, so a company reporting in
        # another currency is placed against its peers but isn't counted among them.
        revenue = None
    return {"ticker": profile["ticker"], "period_end": latest["period_end"], "revenue": revenue,
            "groups": [[g["code"], g["label"]] for g in groups], "goodness": goodness}


def build_stats(rows: list[dict[str, Any]], as_of: date) -> dict[str, Any]:
    """Quartiles of each ratio in each peer group, from peer rows. Stale filers and companies
    with less than MIN_PEER_REVENUE of revenue are left out."""
    cutoff = (as_of - STALE_AFTER).isoformat()
    members: dict[str, dict[str, list[float]]] = {}
    labels: dict[str, str] = {}
    counted = 0
    for r in rows:
        if r is None or r["period_end"] < cutoff or (r.get("revenue") or 0) < MIN_PEER_REVENUE:
            continue
        counted += 1
        for code, label in r["groups"]:
            labels.setdefault(code, label)
            per = members.setdefault(code, {})
            for key, g in r["goodness"].items():
                per.setdefault(key, []).append(g)
    groups: dict[str, Any] = {}
    for code, per in members.items():
        mets = {}
        for key, vals in per.items():
            if len(vals) < MIN_PEERS:
                continue
            m = _ALL[key]
            vals.sort()
            # Boundaries in goodness: g25 marks the bottom quartile, g75 the top quartile.
            g25, g50, g75 = (_quantile(vals, q) for q in (0.25, 0.5, 0.75))
            mets[key] = {"n": len(vals), "g25": g25, "g50": g50, "g75": g75,
                         "median": _natural(m, g50), "top": _natural(m, g75), "bottom": _natural(m, g25)}
        if mets:
            groups[code] = {"label": labels[code], "metrics": mets}
    return {"as_of": as_of.isoformat(), "min_peers": MIN_PEERS, "min_peer_revenue": MIN_PEER_REVENUE,
            "companies": counted, "groups": groups}


def to_json(stats: dict[str, Any]) -> dict[str, Any]:
    """-inf isn't valid JSON: store the worst rank as null."""
    out = copy.deepcopy(stats)
    for grp in out["groups"].values():
        for s in grp["metrics"].values():
            for k in ("g25", "g50", "g75"):
                if s[k] == _WORST:
                    s[k] = None
    return out


def from_json(data: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(data)
    for grp in out["groups"].values():
        for s in grp["metrics"].values():
            for k in ("g25", "g50", "g75"):
                if s[k] is None:
                    s[k] = _WORST
    return out


def place(m: Metric, value: float | None, rating: str | None, groups: list[dict[str, str]],
          stats: dict[str, Any]) -> dict[str, Any] | None:
    """Where one ratio sits in the narrowest peer group with enough companies, or None."""
    g = _goodness(m, value, rating)
    if g is None:
        return None
    for grp in groups:
        s = (stats["groups"].get(grp["code"]) or {}).get("metrics", {}).get(m.key)
        if not s:
            continue
        if g == _WORST:  # can't service debt from operations: always the bottom quarter
            q = 3
        else:
            q = 0 if g >= s["g75"] else 1 if g >= s["g50"] else 2 if g > s["g25"] else 3
        label = stats["groups"][grp["code"]]["label"]
        median = fmt(m, s["median"]) if s["median"] is not None else "n/a"
        return {
            "group": label,
            "level": grp["level"],
            "n": s["n"],
            "median": s["median"],
            "top": s["top"],
            "bottom": s["bottom"],
            "median_display": median,
            "top_display": fmt(m, s["top"]) if s["top"] is not None else "n/a",
            "bottom_display": fmt(m, s["bottom"]) if s["bottom"] is not None else "n/a",
            "quartile": q + 1,
            "quartile_label": QUARTILES[q],
            "summary": f"Sector median {median} · {QUARTILES[q]} of {s['n']} in {label}",
        }
    return None


def _points(profile: dict[str, Any]) -> tuple[list[str], list[str], list[str]]:
    """(for, against, questions): at most one each, from the extreme leverage, coverage and
    cash-flow placements, in that order of priority."""
    mets = [x for x in profile["metrics"] if x.get("sector") and x["group"] in TALKING_GROUPS]
    mets.sort(key=lambda x: TALKING_GROUPS.index(x["group"]))
    best = next((x for x in mets if x["sector"]["quartile"] == 1), None)
    worst = next((x for x in mets if x["sector"]["quartile"] == 4), None)

    def no_number(x: dict[str, Any], value: float | None) -> bool:
        """No ratio worth quoting: none could be worked out, or it's a loss divided by interest."""
        return value is None or (x["group"] == "Coverage" and value < 0)

    def line(x: dict[str, Any]) -> str:
        s = x["sector"]
        if no_number(x, x["value"]):  # the note says why
            median = "" if no_number(x, s["median"]) else f" (median {s['median_display']})"
            return (f"{x['label']} is in the {s['quartile_label']} of {s['n']} companies in {s['group']}{median}, "
                    f"because {x['note']}.")
        return (f"{x['label']} of {x['display']} is in the {s['quartile_label']} of {s['n']} companies in "
                f"{s['group']} (median {s['median_display']}).")

    pro = [line(best)] if best else []
    con = [line(worst)] if worst else []
    qs = ([f"Why is {worst['label']} weaker than most of {worst['sector']['group']} "
           f"(median {worst['sector']['median_display']})?"]
          if worst and not no_number(worst, worst["sector"]["median"]) else [])
    return pro, con, qs


def annotate(profile: dict[str, Any], stats: dict[str, Any] | None) -> dict[str, Any]:
    """A copy of the profile with each ratio placed among its peers (`metric["sector"]`) and the
    sector points added to the talking points. Unchanged (no placements) without stats."""
    out = copy.deepcopy(profile)
    groups = out.get("peer_groups") or []
    for met in out.get("metrics", []):
        met["sector"] = None
        m = BY_KEY.get(met["key"])
        if stats and groups and m is not None and not out.get("financial_company"):
            met["sector"] = place(m, met["value"], met["rating"], groups, stats)
    a = out.get("altman")
    if a is not None:
        a["sector"] = None
        model = ALTMAN_BY_MODEL.get(a.get("primary_model"))
        if stats and groups and model is not None and not out.get("financial_company"):
            a["sector"] = place(model, a.get("primary_score"), None, groups, stats)
    out["sector_stats_as_of"] = stats["as_of"] if stats and groups else None
    tp = out.get("talking_points")
    if tp and stats:
        pro, con, qs = _points(out)
        none_weak = tp["against"] == ["No metric rates as weak."]
        none_strong = tp["for"] == ["No ratio rates strong or adequate."]
        tp["for"] = [*([] if none_strong and pro else tp["for"]), *pro]
        tp["against"] = [*([] if none_weak and con else tp["against"]), *con]
        tp["questions"] = [*qs, *tp["questions"]]
    return out
