"""The plain-English summary at the top of a company page.

A reader who isn't from finance (a recruiter, a first-time visitor) should get the point in ten
seconds: one verdict word, one sentence of reasoning, four rows (debt, interest cover, liquidity,
direction) and one chart with a single marked year. Everything here is worked out from the
profile's own figures and ratings, so it can never disagree with the full analysis below it.

Wording rules: plain years ("2025", not "FY2025"); no ratio names in the rows' results; the one
finance term kept is "interest cover", which the page explains on hover.
"""

from __future__ import annotations

from typing import Any

from .metrics import liquid_assets, liquid_words
from .verdicts import ADEQUATE, DETERIORATING, IMPROVING, NA, STABLE, STRONG, TREND_YEARS, WEAK

VERDICT = {STRONG: "Strong", ADEQUATE: "Adequate", WEAK: "Weak"}

# Rows: (key, label, metric behind it). Interest cover uses operating profit (EBIT): "a year's
# operating profit pays that year's interest bill N times".
ROWS = (("debt", "Debt", "debt_to_ebitda"),
        ("interest_cover", "Interest cover", "ebit_interest"),
        ("liquidity", "Liquidity", "current_ratio"))

_DEBT_WORD = {STRONG: "Low", ADEQUATE: "Moderate", WEAK: "High"}
_LIQ_WORD = {STRONG: "Ample", ADEQUATE: "Adequate", WEAK: "Tight"}
# Why a row can't be measured. "Couldn't find", never "the filing has none": a company may report
# the figure by segment or under its own tag.
_NOT_FOUND = "ZScreen couldn't find {} in the filing"


def _why_missing(key: str, m: dict[str, Any]) -> str:
    inputs = m.get("inputs") or {}
    if key == "interest_cover":
        if m.get("note") == "no debt and no interest expense":
            return "No debt, so no interest to pay"
        if inputs.get("interest_expense") is not None and inputs.get("ebit") is None:
            return _NOT_FOUND.format("an operating profit figure")
        return _NOT_FOUND.format("an interest figure")
    if key == "debt":
        if inputs.get("total_debt") is not None:
            return _NOT_FOUND.format("an operating earnings figure")
        return _NOT_FOUND.format("a total debt figure")
    return _NOT_FOUND.format("short-term assets and obligations")


# Clauses for the one-sentence reasoning, by row and rating.
_CLAUSE = {
    ("debt", STRONG): "debt is modest relative to earnings",
    ("debt", ADEQUATE): "debt is moderate relative to earnings",
    ("debt", WEAK): "debt is high relative to earnings and cash flow",
    ("interest_cover", STRONG): "operating profit covers interest costs comfortably",
    ("interest_cover", ADEQUATE): "operating profit covers interest costs, with some margin",
    ("interest_cover", WEAK): "operating profit only just covers interest costs",
    ("liquidity", STRONG): "short-term assets comfortably exceed short-term obligations",
    ("liquidity", ADEQUATE): "short-term assets cover short-term obligations",
    ("liquidity", WEAK): "short-term obligations exceed short-term assets",
}


# Symbols for the common reporting currencies; any other shows its ISO code (CAD 1.2bn).
CURRENCY_SYMBOLS = {"USD": "$", "GBP": "£", "EUR": "€", "JPY": "¥"}


def money(v: float, currency: str = "USD") -> str:
    """$1.7bn / £850m / CAD 3.2bn, for evidence lines. Never converted between currencies."""
    sign = "-" if v < 0 else ""
    v = abs(v)
    sym = CURRENCY_SYMBOLS.get(currency, f"{currency} ")
    if v >= 999.95e9:
        return f"{sign}{sym}{v / 1e12:,.1f}tn"
    return f"{sign}{sym}{v / 1e9:,.1f}bn" if v >= 999.5e6 else f"{sign}{sym}{v / 1e6:,.0f}m"


def _cur(profile: dict[str, Any]) -> str:
    return profile.get("currency") or "USD"


def _times(v: float) -> str:
    return f"{v:,.1f}×"


def _metric(profile: dict[str, Any], key: str) -> dict[str, Any] | None:
    return next((m for m in profile.get("metrics", []) if m["key"] == key), None)


def _not_covered(m: dict[str, Any]) -> bool:
    ebit = (m.get("inputs") or {}).get("ebit")
    return (ebit is not None and ebit < 0) or (m.get("value") is not None and m["value"] < 1)


def _level_rating(level: int) -> str:
    return STRONG if level <= 2 else ADEQUATE if level <= 4 else WEAK


def _debt_from_risk(risk: dict[str, Any]) -> dict[str, Any] | None:
    """The debt row from the risk profile's two core ratios (debt to earnings, cash flow to debt),
    so the row says what actually drives the verdict."""
    parts = []
    for b in risk.get("basis", []):
        shown = b["display"]
        if shown == "no debt":
            return {"rating": STRONG, "result": "None", "evidence": "No debt reported"}
        if b["label"] == "Debt / EBITDA":
            if shown == "negative EBITDA":
                parts.append("operating earnings are negative")
            else:
                v = float(shown.rstrip("x"))
                parts.append(f"debt equals {v:,.1f} {'year' if round(v, 1) == 1 else 'years'} of operating earnings")
        elif b["label"] == "Operating cash flow / debt":
            pct = float(shown.rstrip("%"))
            if shown.startswith("-"):
                parts.append("operations used more cash than they brought in")
            elif pct == 0:
                parts.append(f"a year's operating cash flow would repay less than 1% of {'it' if parts else 'debt'}")
            elif pct >= 100:
                parts.append("a year's operating cash flow exceeds it" if parts
                             else "a year's operating cash flow exceeds all debt")
            else:
                parts.append(f"a year's operating cash flow would repay {shown} of it" if parts
                             else f"a year's operating cash flow would repay {shown} of debt")
    if not parts:
        return None
    rating = _level_rating(risk["base_level"])
    text = "; ".join(parts)
    return {"rating": rating, "result": _DEBT_WORD[rating], "evidence": text[0].upper() + text[1:]}


def _one_off(profile: dict[str, Any]) -> str:
    """What to add to a sentence about operating profit when a one-off item moved it a lot."""
    o = profile.get("one_offs")
    if not o:
        return ""
    return f", {'helped by' if o['helped'] else 'after'} {o['what']}"


def _row(profile: dict[str, Any], key: str, label: str, metric_key: str, year: int) -> dict[str, Any]:
    m = _metric(profile, metric_key) or {}
    risk = (profile.get("snapshot") or {}).get("risk_profile")
    if key == "debt" and risk:
        d = _debt_from_risk(risk)
        if d:
            return {"key": key, "label": label, "metric": metric_key, **d}
    rating, value = m.get("rating", NA), m.get("value")
    row: dict[str, Any] = {"key": key, "label": label, "metric": metric_key, "rating": rating}
    if value is None or rating == NA:
        return {**row, "rating": NA, "result": "Not measurable", "evidence": _why_missing(key, m)}
    if key == "debt":
        years = "year" if round(value, 1) == 1 else "years"
        evidence = (f"Debt equals {value:,.1f} {years} of operating earnings" if value > 0
                    else "Cash exceeds debt")
        return {**row, "result": _DEBT_WORD[rating], "evidence": evidence}
    if key == "interest_cover":
        inputs = m.get("inputs") or {}
        interest, ebit = inputs.get("interest_expense"), inputs.get("ebit")
        if _not_covered(m):
            if ebit is not None and ebit < 0 and interest:
                evidence = f"An operating loss against {money(interest, _cur(profile))} of interest in {year}"
            else:
                evidence = f"Operating profit paid only {_times(value)} the {year} interest bill"
            return {**row, "rating": WEAK, "result": "Not covered", "evidence": evidence + _one_off(profile)}
        return {**row, "result": _times(value), "evidence": f"Profit pays the interest bill {value:,.1f} times over{_one_off(profile)}"}
    # Liquidity: the group's rating (it is what the verdict uses), told through the current ratio,
    # plus the weak measure when the group is weaker than the current ratio alone suggests.
    group = (profile.get("snapshot") or {}).get("group_ratings", {}).get("Liquidity", rating)
    evidence = f"Short-term assets cover short-term obligations {_times(value)}"
    clause = None
    quick, cash = _metric(profile, "quick_ratio") or {}, _metric(profile, "cash_to_st_debt") or {}
    if group == WEAK and rating != WEAK:
        if cash.get("rating") == WEAK and cash.get("value") is not None:
            evidence += f", but cash covers only {_times(cash['value'])} the debt due within a year"
            clause = "cash falls short of the debt due within a year"
        elif quick.get("rating") == WEAK and quick.get("value") is not None:
            evidence += f", but only {_times(quick['value'])} excluding inventory"
            clause = "short-term obligations exceed short-term assets once inventory is excluded"
    elif rating == WEAK and group in (STRONG, ADEQUATE):
        # The current ratio alone is weak, but the group is lifted by cash against near-term debt
        # (airlines' ticket sales sit in current liabilities): say what lifts it.
        if cash.get("rating") == STRONG and cash.get("value") is not None:
            evidence += f", but cash covers the debt due within a year {_times(cash['value'])}"
    rating = group if group in _LIQ_WORD else rating
    out = {**row, "rating": rating, "result": _LIQ_WORD[rating], "evidence": evidence}
    return {**out, "clause": clause} if clause else out


def _direction(profile: dict[str, Any], since: int | None) -> dict[str, Any]:
    names = {"debt_to_ebitda": "debt", "ebit_interest": "interest cover", "current_ratio": "liquidity"}
    trends = {names[k]: (_metric(profile, k) or {}).get("trend", NA) for k in names}
    up = [n for n, t in trends.items() if t == IMPROVING]
    down = [n for n, t in trends.items() if t == DETERIORATING]
    known = [t for t in trends.values() if t != NA]
    when = f"since {since}" if since else "recently"
    if not known:
        return {"key": "direction", "label": "Direction", "rating": NA, "trend": NA,
                "result": "Not measurable", "evidence": "Too few years to compare"}
    if down and not up:
        t, word, rating = DETERIORATING, "Deteriorating", WEAK
        ev = f"{_join(down).capitalize()} weakened {when}"
    elif up and not down:
        t, word, rating = IMPROVING, "Improving", STRONG
        ev = f"{_join(up).capitalize()} strengthened {when}"
    elif up and down:
        t, word, rating = "mixed", "Mixed", ADEQUATE
        ev = f"{_join(up).capitalize()} strengthened, {_join(down)} weakened {when}"
    else:
        t, word, rating = STABLE, "Stable", ADEQUATE
        ev = f"Little change {when}"
    return {"key": "direction", "label": "Direction", "rating": rating, "trend": t, "result": word, "evidence": ev}


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _sentence(overall: str, rows: list[dict[str, Any]], direction: dict[str, Any],
              altman_distress: bool, year: int, since: int | None) -> str:
    rated = [r for r in rows if r["rating"] in (STRONG, ADEQUATE, WEAK)]
    weak = [r for r in rated if r["rating"] == WEAK]
    strong = [r for r in rated if r["rating"] == STRONG]

    def clause(r: dict[str, Any]) -> str:
        if r["key"] == "interest_cover" and r["result"] == "Not covered":
            return f"operating profit did not cover interest costs in {year}"
        if r["key"] == "debt" and r["result"] == "None":
            return "it has no debt"
        if r.get("clause"):
            return r["clause"]
        return _CLAUSE[(r["key"], r["rating"])]

    distress = "its Altman bankruptcy-risk score is in the distress zone"
    if overall == WEAK and altman_distress and not weak:
        clauses = [f"{clause(strong[0]) if strong else 'the main ratios look sound'}, but {distress}"]
    elif overall == WEAK:
        clauses = [clause(r) for r in weak[:2]] + ([distress] if altman_distress else [])
        clauses = clauses[:2]
    elif overall == STRONG and strong:
        clauses = [clause(r) for r in strong[:2]]
    elif strong and weak:
        clauses = [f"{clause(strong[0])}, but {clause(weak[0])}"]
    elif rated:
        clauses = [clause(r) for r in (weak + [r for r in rated if r not in weak])[:2]]
    else:
        clauses = ["too few figures are reported to judge debt, interest cover or liquidity"]

    text = " and ".join(clauses)
    # The direction only joins a single clause; with two, the sentence gets too long and the
    # direction row says it anyway.
    if len(clauses) == 1 and "but" not in text and since:
        text += {DETERIORATING: f", and the position has weakened since {since}",
                 IMPROVING: f", and the position has strengthened since {since}"}.get(direction["trend"], "")
    text += "."
    return text[0].upper() + text[1:]


def _chart(profile: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    """One ratio's history with the latest year marked: the weakest of the three rows (ties go to
    interest cover, then debt), so the chart shows what drives the verdict."""
    order = {WEAK: 0, ADEQUATE: 1, STRONG: 2}
    rated = sorted((r for r in rows if r["rating"] in order), key=lambda r: order[r["rating"]])
    if not rated:
        return None
    pref = {"interest_cover": 0, "debt": 1, "liquidity": 2}
    worst = order[rated[0]["rating"]]
    row = min((r for r in rated if order[r["rating"]] == worst), key=lambda r: pref[r["key"]])
    m = _metric(profile, row["metric"]) or {}
    years = profile.get("years", [])
    points = [{"year": y["fiscal_year"], "period_end": h["period_end"], "value": h["value"]}
              for y, h in zip(years, m.get("history", []))]
    if sum(p["value"] is not None for p in points) < 2:
        return None
    reference = {"interest_cover": (1.0, "1×: profit just pays the interest"),
                 "debt": (m.get("thresholds", {}).get("weak"), "High above this"),
                 "liquidity": (1.0, "1×: assets just cover obligations")}[row["key"]]
    latest = points[-1]
    return {
        "row": row["key"],
        "title": {"interest_cover": "Interest cover", "debt": "Debt to operating earnings",
                  "liquidity": "Short-term assets to obligations"}[row["key"]],
        "unit": "x",
        "points": points,
        "reference": {"value": reference[0], "label": reference[1]} if reference[0] is not None else None,
        "marked": {"year": latest["year"], "note": row["evidence"]},
        "rating": row["rating"],
    }


def build(profile: dict[str, Any]) -> dict[str, Any] | None:
    """The summary for a rated company; None for financial companies and when nothing is rated."""
    snap = profile.get("snapshot") or {}
    overall = snap.get("overall", NA)
    if profile.get("financial_company") or overall not in VERDICT or not profile.get("years"):
        return None
    years = profile["years"]
    year = years[-1]["fiscal_year"]
    since = years[-TREND_YEARS]["fiscal_year"] if len(years) >= TREND_YEARS else None
    rows = [_row(profile, k, label, mk, year) for k, label, mk in ROWS]
    direction = _direction(profile, since)
    altman = profile.get("altman") or {}
    distress = altman.get("primary_zone") == "Distress" and altman.get("moves_verdict", True)
    return {
        "verdict": VERDICT[overall],
        "rating": overall,
        "year": year,
        "period_end": years[-1]["period_end"],
        "sentence": _sentence(overall, rows, direction, distress, year, since),
        "rows": [*rows, direction],
        "chart": _chart(profile, rows),
    }


def check_next(profile: dict[str, Any]) -> list[dict[str, str]] | None:
    """For an Altman score in the grey or distress zone: the three figures to look at next, since
    the score alone doesn't say whether the company can pay its way. Free cash flow (can it fund
    itself), interest cover (can profit pay the interest), debt due within two years (does it need
    to refinance soon). None when the score is safe or missing."""
    a = profile.get("altman")
    if not a or a.get("primary_zone") not in ("Grey", "Distress") or not profile.get("years"):
        return None
    latest = profile["years"][-1]
    year, values = latest["fiscal_year"], latest.get("values") or {}
    out = []

    fcf = values.get("fcf")
    if fcf is None:
        lacks = [w for k, w in (("operating_cash_flow", "operating cash flow"), ("capex", "capital spending"))
                 if values.get(k) is None]
        out.append({"label": "Free cash flow",
                    "text": f"Not measurable: {_NOT_FOUND.format(' or '.join(lacks) or 'the cash flow figures')}"})
    elif fcf < 0:
        out.append({"label": "Free cash flow", "text": f"{money(fcf, _cur(profile))} in {year}: the business used more cash than it made"})
    else:
        out.append({"label": "Free cash flow", "text": f"{money(fcf, _cur(profile))} in {year}"})

    cover = _metric(profile, "ebit_interest") or {}
    ebit, interest = (cover.get("inputs") or {}).get("ebit"), (cover.get("inputs") or {}).get("interest_expense")
    if cover.get("value") is None and not interest:
        out.append({"label": "Interest cover", "text": f"Not measurable: {_why_missing('interest_cover', cover)}"})
    elif ebit is not None and ebit <= 0:
        out.append({"label": "Interest cover", "text": f"Not covered: an operating loss against {money(interest, _cur(profile))} of interest in {year}"})
    elif cover.get("value") is not None:
        out.append({"label": "Interest cover", "text": f"{_times(cover['value'])} in {year}"})

    wall = profile.get("maturities")
    if wall and wall.get("due_2y") is not None:
        fy = wall["fiscal_year"]
        text = f"{money(wall['due_2y'], _cur(profile))} due in {fy + 1}-{str(fy + 2)[-2:]}"
        if wall.get("cash") is not None:
            text += f", against {money(wall['cash'], _cur(profile))} of {wall.get('cash_label') or 'cash'}"
        out.append({"label": "Debt due within two years", "text": text})
    elif values.get("debt_current") is not None:
        have = {k: v for k, v in values.items() if v is not None}
        liquid = liquid_assets(have)
        out.append({"label": "Debt due within a year", "text": f"{money(values['debt_current'], _cur(profile))} at the end of {year}"
                    + (f", against {money(liquid, _cur(profile))} of {liquid_words(have)}" if liquid is not None else "")})
    else:
        out.append({"label": "Debt due soon", "text": "Not measurable: no debt maturity table could be read from the filing"})
    return out
