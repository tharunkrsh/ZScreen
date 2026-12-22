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
    if m.unit == "score":
        return f"{v:.2f}"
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
    risk_profile: dict | None = None


# Six-level financial risk scale, modelled on the leverage tables rating agencies publish.
# Level n applies when debt/EBITDA is below DEBT_EBITDA_MAX[n-1] (level 6 above the last),
# and when operating cash flow/debt is above CFO_DEBT_MIN[n-1] (level 6 below the last).
RISK_LEVELS = [
    ("minimal", "Minimal"),
    ("modest", "Modest"),
    ("intermediate", "Intermediate"),
    ("significant", "Significant"),
    ("aggressive", "Aggressive"),
    ("highly_leveraged", "Highly leveraged"),
]
DEBT_EBITDA_MAX = [1.5, 2.0, 3.0, 4.0, 5.0]
CFO_DEBT_MIN = [0.60, 0.45, 0.30, 0.20, 0.12]
RISK_METHOD = (
    "Financial risk profile only: business risk (industry, market position, scale) is not "
    "assessed. Two core ratios are placed on a six-level scale modelled on the leverage tables "
    "rating agencies publish: debt / EBITDA (minimal below 1.5x, modest 1.5-2x, intermediate "
    "2-3x, significant 3-4x, aggressive 4-5x, highly leveraged above 5x) and operating cash "
    "flow / debt, a stand-in for funds from operations / debt (above 60%, 45-60%, 30-45%, "
    "20-30%, 12-20%, below 12%). The profile is the average of the two, rounded to the weaker "
    "level. It moves one level weaker for thin interest cover (EBITDA / interest weak) and one "
    "for tight liquidity (liquidity group weak). Operating profit below the interest bill means no "
    "better than intermediate, however little debt there is, and an Altman score in the Distress zone means "
    "no better than aggressive (Z and Z'' only: Z', used when a manufacturer's market value isn't "
    "available, is shown but doesn't move the profile). This is not a credit rating."
)


def _level_debt_ebitda(debt: float, ebitda: float) -> int:
    if debt <= 0:
        return 1
    if ebitda <= 0:
        return 6
    r = debt / ebitda
    return next((i + 1 for i, cap in enumerate(DEBT_EBITDA_MAX) if r < cap), 6)


def _level_cfo_debt(cfo: float, debt: float) -> int:
    if debt <= 0:
        return 1
    r = cfo / debt
    return next((i + 1 for i, floor in enumerate(CFO_DEBT_MIN) if r > floor), 6)


def interest_uncovered(values: dict[str, float]) -> bool:
    """Operating profit (EBIT) didn't pay the year's interest bill."""
    ebit, interest = values.get("ebit"), values.get("interest_expense")
    return ebit is not None and interest is not None and interest > 0 and ebit < interest


def risk_profile(values: dict[str, float], verdicts: dict[str, Verdict],
                 group_ratings: dict[str, str], altman_zone: Zone | None) -> dict | None:
    """Six-level financial risk profile from the latest year's figures, or None if the
    core ratios can't be measured (no debt tagged, or neither EBITDA nor cash flow)."""
    from .metrics import ebitda as _ebitda

    debt = values.get("total_debt")
    if debt is None:
        return None
    e, cfo = _ebitda(values), values.get("operating_cash_flow")
    basis = []
    if e is not None:
        lvl = _level_debt_ebitda(debt, e)
        shown = "no debt" if debt <= 0 else "negative EBITDA" if e <= 0 else f"{debt / e:.1f}x"
        basis.append({"label": "Debt / EBITDA", "display": shown, "level": lvl, "key": RISK_LEVELS[lvl - 1][0]})
    if cfo is not None:
        lvl = _level_cfo_debt(cfo, debt)
        shown = "no debt" if debt <= 0 else f"{cfo / debt * 100:.0f}%"
        basis.append({"label": "Operating cash flow / debt", "display": shown, "level": lvl,
                      "key": RISK_LEVELS[lvl - 1][0]})
    if not basis:
        return None

    base = -(-sum(b["level"] for b in basis) // len(basis))  # mean, rounded to the weaker level
    level, adjustments = base, []
    if verdicts.get("ebitda_interest") and verdicts["ebitda_interest"].rating == WEAK and level < 6:
        level += 1
        adjustments.append("One level weaker: thin interest cover.")
    if group_ratings.get("Liquidity") == WEAK and level < 6:
        level += 1
        adjustments.append("One level weaker: tight liquidity.")
    if interest_uncovered(values) and level < 3:
        level = 3
        adjustments.append("Set to intermediate: operating profit doesn't cover interest.")
    if altman_zone is Zone.DISTRESS and level < 5:
        level = 5
        adjustments.append("Set to aggressive: Altman score in the Distress zone.")
    key, label = RISK_LEVELS[level - 1]
    return {"level": level, "key": key, "label": label, "base_level": base,
            "basis": basis, "adjustments": adjustments, "method": RISK_METHOD}


def _overall_from_level(level: int) -> str:
    return STRONG if level <= 2 else ADEQUATE if level <= 4 else WEAK


METHOD = (
    "Each metric is rated strong / adequate / weak against fixed rules of thumb for a "
    "non-financial company. Ratings are averaged within each group (leverage, coverage, "
    "liquidity, profitability, cash flow), then across groups, with leverage and coverage "
    "counting 1.5x. A Distress-zone Altman score caps the overall view at adequate, and a "
    "Distress zone with weak leverage or coverage sets it to weak. Operating profit below the "
    "interest bill also caps it at adequate."
)
_GROUP_WEIGHT = {"Leverage": 1.5, "Coverage": 1.5, "Liquidity": 1.0, "Profitability": 1.0, "Cash flow": 1.0}


def _avg_to_rating(x: float) -> str:
    return STRONG if x >= 1.4 else ADEQUATE if x >= 0.7 else WEAK


def snapshot(verdicts: dict[str, Verdict], altman_zone: Zone | None,
             values: dict[str, float] | None = None) -> Snapshot:
    """Group ratings, key points and the overall view.

    With the latest year's values, the overall view is the six-level financial risk
    profile (and `overall` its strong/adequate/weak colour). Without them, or when the
    core ratios can't be measured, it falls back to the weighted group average.
    """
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
    if overall == STRONG and values is not None and interest_uncovered(values):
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
    rp = risk_profile(values, verdicts, group_ratings, altman_zone) if values is not None else None
    method = METHOD
    if rp is not None:
        overall = _overall_from_level(rp["level"])
        method = rp["method"]
        headline = f"{rp['label']} financial risk profile" + (": " + ", ".join(parts) if parts else "") + "."
    elif overall == NA:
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
    return Snapshot(overall, headline, points, group_ratings, counts, method, rp)


def altman_reading(model: str, score: float, zone_: Zone, history: list[float | None]) -> str:
    from .altman import CUTOFFS

    lo, hi = CUTOFFS[model]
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
