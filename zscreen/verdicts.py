"""Plain-English verdicts: a rating and trend per metric, and an overall snapshot.

The thresholds in metrics.METRICS are generic rules of thumb for a
non-financial operating company, not rating-agency criteria. They're there to
point the reader at what matters, and the UI says so.
"""

from __future__ import annotations

from dataclasses import dataclass

from .altman import Zone
from .metrics import BY_KEY, GROUPS, METRICS, Metric, MetricValue

STRONG, ADEQUATE, WEAK, NA = "strong", "adequate", "weak", "n/a"
IMPROVING, STABLE, DETERIORATING = "improving", "stable", "deteriorating"
TREND_YEARS = 3  # compare the latest year with the one two years before
_POINTS = {STRONG: 2, ADEQUATE: 1, WEAK: 0}


def rate(m: Metric, mv: MetricValue) -> str:
    if mv.forced_rating:
        return mv.forced_rating
    if mv.value is None:
        return NA
    v = mv.value
    if m.higher_is_better:
        return STRONG if v >= m.strong else WEAK if v < m.weak else ADEQUATE
    return STRONG if v <= m.strong else WEAK if v > m.weak else ADEQUATE


def trend(m: Metric, history: list[float | None]) -> str:
    """Direction over the last TREND_YEARS points, in the 'better' sense.

    A move smaller than 10% of the strong-to-weak gap counts as stable, so
    noise around a level doesn't read as a trend.
    """
    if not history or history[-1] is None:
        return NA  # no trend from older points when the latest year can't be measured
    pts = [v for v in history[-TREND_YEARS:] if v is not None]
    if len(pts) < 2:
        return NA
    if m.key == "net_debt_to_ebitda":
        pts = [max(p, 0.0) for p in pts]  # any net cash position is equally comfortable
    delta = pts[-1] - pts[0]
    if not m.higher_is_better:
        delta = -delta
    tol = 0.10 * abs(m.strong - m.weak)
    if delta > tol:
        return IMPROVING
    if delta < -tol:
        return DETERIORATING
    return STABLE


def fmt(m: Metric, v: float | None) -> str:
    if v is None:
        return "n/a"
    if m.unit == "%":
        sign = "+" if m.key == "revenue_growth" and v > 0 else ""
        return f"{sign}{v * 100:.1f}%"
    return f"{v:.1f}x"


# (lead phrase with {v}, words for strong / adequate / weak)
_PHRASES: dict[str, tuple[str, tuple[str, str, str]]] = {
    "debt_to_ebitda": ("Debt is {v} EBITDA", ("low leverage", "moderate leverage", "high leverage")),
    "net_debt_to_ebitda": ("Net debt is {v} EBITDA",
                           ("low net leverage", "moderate net leverage", "high net leverage")),
    "debt_to_capital": ("Debt funds {v} of capital",
                        ("conservative capital structure", "balanced capital structure",
                         "debt-heavy capital structure")),
    "ebitda_interest": ("EBITDA covers interest {v}",
                        ("ample interest cover", "adequate interest cover", "thin interest cover")),
    "ebit_interest": ("EBIT covers interest {v}",
                      ("ample interest cover", "adequate interest cover", "thin interest cover")),
    "current_ratio": ("Current assets are {v} current liabilities",
                      ("comfortable liquidity", "adequate liquidity", "tight liquidity")),
    "quick_ratio": ("Quick assets are {v} current liabilities",
                    ("comfortable without selling inventory", "adequate",
                     "relies on inventory or new funding")),
    "cash_to_st_debt": ("Cash covers debt due within a year {v}",
                        ("near-term maturities well covered", "near-term maturities covered",
                         "refinancing needed for near-term maturities")),
    "ebitda_margin": ("EBITDA margin of {v}", ("high", "moderate", "low")),
    "operating_margin": ("Operating margin of {v}", ("high", "moderate", "low")),
    "roa": ("Return on assets of {v}", ("strong", "moderate", "weak")),
    "revenue_growth": ("Revenue changed {v} on the prior year", ("growing", "steady", "shrinking")),
    "fcf_to_debt": ("Free cash flow is {v} of debt",
                    ("could repay debt quickly", "steady debt reduction capacity",
                     "little cash left to reduce debt")),
    "fcf_margin": ("Free cash flow margin of {v}",
                   ("strong cash conversion", "moderate cash conversion", "weak cash conversion")),
}
_TREND_SUFFIX = {
    IMPROVING: "improving over 3 years",
    DETERIORATING: "worsening over 3 years",
    STABLE: "stable over 3 years",
    NA: "",
}


def reading(m: Metric, mv: MetricValue, rating: str, tr: str) -> str:
    lead, words = _PHRASES[m.key]
    if mv.value is None:
        base = mv.note[:1].upper() + mv.note[1:] if mv.note else "Not available"
        return base + "."
    if m.key == "revenue_growth":
        pct = f"{abs(mv.value) * 100:.1f}%"
        text = f"Revenue {'grew' if mv.value >= 0 else 'fell'} {pct} on the prior year"
        suffix = {IMPROVING: "growth accelerating", DETERIORATING: "growth slowing",
                  STABLE: "a steady pace", NA: ""}[tr]
        return text + (f", {suffix}" if suffix else "") + "."
    text = lead.format(v=fmt(m, mv.value))
    if rating != NA:
        text += f": {words[[STRONG, ADEQUATE, WEAK].index(rating)]}"
    if mv.note:
        text += f" ({mv.note})"
    if _TREND_SUFFIX[tr]:
        text += f", {_TREND_SUFFIX[tr]}"
    return text + "."


@dataclass
class Verdict:
    key: str
    rating: str
    trend: str
    reading: str


def judge(key: str, history: list[MetricValue]) -> Verdict:
    """Verdict for the latest value of one metric, given its yearly history (oldest first)."""
    m = BY_KEY[key]
    latest = history[-1] if history else MetricValue(None, "no data")
    r = rate(m, latest)
    t = trend(m, [h.value for h in history])
    return Verdict(key, r, t, reading(m, latest, r, t))


@dataclass
class Snapshot:
    overall: str
    headline: str
    key_points: list[str]
    group_ratings: dict[str, str]
    counts: dict[str, int]
    method: str


METHOD = (
    "Each metric is rated strong / adequate / weak against fixed rules of thumb for a "
    "non-financial company. Ratings are averaged within each group (leverage, coverage, "
    "liquidity, profitability, cash flow), then across groups, with leverage and coverage "
    "counting 1.5x. A Distress-zone Altman score caps the overall view at adequate, and a "
    "Distress zone with weak leverage or coverage sets it to weak."
)
_GROUP_WEIGHT = {"Leverage": 1.5, "Coverage": 1.5, "Liquidity": 1.0, "Profitability": 1.0, "Cash flow": 1.0}


def _avg_to_rating(x: float) -> str:
    return STRONG if x >= 1.4 else ADEQUATE if x >= 0.7 else WEAK


def snapshot(verdicts: dict[str, Verdict], altman_zone: Zone | None) -> Snapshot:
    group_scores: dict[str, float] = {}
    for g in GROUPS:
        pts = [_POINTS[verdicts[m.key].rating] for m in METRICS
               if m.group == g and verdicts[m.key].rating in _POINTS]
        if pts:
            group_scores[g] = sum(pts) / len(pts)
    group_ratings = {g: _avg_to_rating(s) for g, s in group_scores.items()}
    counts = {r: sum(v.rating == r for v in verdicts.values()) for r in (STRONG, ADEQUATE, WEAK, NA)}

    if group_scores:
        wsum = sum(_GROUP_WEIGHT[g] for g in group_scores)
        overall = _avg_to_rating(sum(s * _GROUP_WEIGHT[g] for g, s in group_scores.items()) / wsum)
    else:
        overall = NA
    if altman_zone is Zone.DISTRESS and overall != NA:
        if WEAK in (group_ratings.get("Leverage"), group_ratings.get("Coverage")):
            overall = WEAK
        elif overall == STRONG:
            overall = ADEQUATE

    # Headline: overall view plus the word for each of the main groups.
    words = {
        "Leverage": {STRONG: "low leverage", ADEQUATE: "moderate leverage", WEAK: "high leverage"},
        "Coverage": {STRONG: "strong interest cover", ADEQUATE: "adequate interest cover",
                     WEAK: "thin interest cover"},
        "Liquidity": {STRONG: "ample liquidity", ADEQUATE: "adequate liquidity", WEAK: "tight liquidity"},
        "Profitability": {STRONG: "high profitability", ADEQUATE: "moderate profitability",
                          WEAK: "weak profitability"},
        "Cash flow": {STRONG: "strong cash generation", ADEQUATE: "moderate cash generation",
                      WEAK: "weak cash generation"},
    }
    parts = [words[g][group_ratings[g]] for g in GROUPS if g in group_ratings][:4]
    if overall == NA:
        headline = "Not enough tagged data for a credit view."
    else:
        headline = f"{overall.capitalize()} credit profile" + (": " + ", ".join(parts) if parts else "") + "."

    # Key points: weak and worsening first, then other weak, then worsening, then best strengths.
    def order(v: Verdict) -> tuple[int, int]:
        weight = _GROUP_WEIGHT[BY_KEY[v.key].group]
        if v.rating == WEAK and v.trend == DETERIORATING:
            return (0, -int(weight * 10))
        if v.rating == WEAK:
            return (1, -int(weight * 10))
        if v.trend == DETERIORATING and v.rating != NA:
            return (2, -int(weight * 10))
        if v.rating == STRONG:
            return (3, -int(weight * 10))
        return (9, 0)

    ranked = sorted((v for v in verdicts.values() if order(v)[0] < 9), key=order)
    seen_groups: set[str] = set()
    points: list[str] = []
    for v in ranked:  # one point per group, so three different things are said
        g = BY_KEY[v.key].group
        if g in seen_groups:
            continue
        seen_groups.add(g)
        points.append(v.reading)
        if len(points) == 3:
            break
    return Snapshot(overall, headline, points, group_ratings, counts, METHOD)


def altman_reading(model: str, score: float, zone_: Zone, history: list[float | None]) -> str:
    from .altman import Z2_CUTOFFS, Z_CUTOFFS

    lo, hi = Z_CUTOFFS if model == "Z" else Z2_CUTOFFS
    where = {Zone.SAFE: f"above {hi:.2f}", Zone.GREY: f"between {lo:.2f} and {hi:.2f}",
             Zone.DISTRESS: f"below {lo:.2f}"}[zone_]
    text = f"{model} of {score:.2f} sits in the {zone_.value} zone ({where})"
    pts = [h for h in history[-TREND_YEARS:] if h is not None]
    if len(pts) >= 2:
        d = pts[-1] - pts[0]
        if abs(d) >= 0.25:
            text += f", {'up' if d > 0 else 'down'} {abs(d):.2f} over {len(pts) - 1} years"
        else:
            text += ", little changed over the last few years"
    return text + "."
