"""Score one company end to end: facts -> checks -> market value -> Altman.

score_company: the latest year, as one flat row (used by `zscreen run`).
build_profile: up to 10 years with credit metrics and verdicts (used by the web app).
"""

from __future__ import annotations

import inspect
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from . import altman, downside, metrics, oneoffs, summary, verdicts
from .checks import is_hard_fail, run_checks
from .classify import FINANCIAL_SECTORS, FINANCIAL_SIC, REIT_SIC, classify  # noqa: F401
from .edgar import EdgarClient, EdgarError
from .extract import Extraction, extract, extract_history
from .prices import PriceFn
from .successors import PREDECESSORS

FINANCIAL_CAVEAT = (
    "This looks like a bank, insurer or other financial company. Altman Z and the "
    "leverage and liquidity ratios here are built for operating companies: deposits, policy "
    "reserves and funding debt make them read as distress when they aren't. Use the figures "
    "for reference only."
)
REIT_NOTE = (
    "Real estate investment trust: REITs carry more debt than most companies by design and pay "
    "out most of their income, so leverage reads high and retained earnings low. The ratings "
    "apply, but compare them with other REITs rather than with companies in general."
)


@dataclass
class Result:
    ticker: str
    cik: int
    name: str
    sector: str = ""
    sic: int | None = None
    status: str = "excluded"  # scored / partial / excluded
    reason: str = ""
    extraction: Extraction | None = None
    score: altman.Score | None = None
    price: float | None = None
    market_equity_source: str = ""
    warnings: list[str] = field(default_factory=list)

    def row(self) -> dict[str, Any]:
        ex, s = self.extraction, self.score
        r: dict[str, Any] = {
            "ticker": self.ticker,
            "name": self.name,
            "sector": self.sector,
            "sic": self.sic,
            "status": self.status,
            "reason": self.reason,
            "period_end": ex.period_end.isoformat() if ex and ex.period_end else None,
            "filed": ex.filed.isoformat() if ex and ex.filed else None,
        }
        if s:
            r.update(
                x1=s.ratios.x1,
                x2=s.ratios.x2,
                x3=s.ratios.x3,
                x4_market=s.ratios.x4_market,
                x4_book=s.ratios.x4_book,
                x5=s.ratios.x5,
                z=s.z,
                z_zone=s.z_zone.value if s.z_zone else None,
                z1=s.z1,
                z2=s.z2,
                z2_zone=s.z2_zone.value,
                primary_model=s.primary_model,
                primary_score=s.primary_score,
                primary_zone=s.primary_zone.value,
            )
        r["market_equity_source"] = self.market_equity_source
        r["tags_used"] = "; ".join(f"{k}={v}" for k, v in ex.sources.items()) if ex else ""
        r["warnings"] = "; ".join(self.warnings)
        return r


@dataclass
class YearScore:
    status: str = "excluded"
    reason: str = ""
    score: altman.Score | None = None
    price: float | None = None
    market_equity: float | None = None
    market_equity_source: str = ""
    warnings: list[str] = field(default_factory=list)


def _price(price_fn: PriceFn, ticker: str, on: date, basis: date | None) -> float | None:
    """Close on the year end, on the split basis of the share-count date when the
    price function supports it (a split between year end and the 10-K cover date
    would otherwise put pre-split prices against post-split shares)."""
    if basis is not None and basis != on:
        try:
            params = inspect.signature(price_fn).parameters
        except (TypeError, ValueError):
            params = {}
        if "basis" in params:
            return price_fn(ticker, on, basis=basis)
    return price_fn(ticker, on)


def score_extraction(ex: Extraction, sic: int | None, ticker: str, price_fn: PriceFn) -> YearScore:
    """Checks, market value and Altman score for one fiscal year's extraction."""
    ys = YearScore()
    if ex.period_end is None:
        ys.reason = "; ".join(ex.notes)
        return ys
    if ex.missing:
        ys.reason = "missing " + ", ".join(ex.missing)
        return ys

    fails = run_checks(ex)
    hard = [f for f in fails if is_hard_fail(f)]
    ys.warnings.extend(f for f in fails if not is_hard_fail(f))
    if hard:
        ys.reason = "failed checks: " + "; ".join(hard)
        return ys

    if ex.currency != "USD" or ex.form.startswith(("20-F", "40-F")):
        # Foreign filers: no market value. Prices and the public float are in dollars and the
        # accounts may not be (nothing is converted), and a US-listed ADR can stand for several
        # ordinary shares, so shares x price would be wrong. The Altman score uses book equity.
        return _score_altman(ex, sic, ys)
    if ex.shares_outstanding:
        ys.price = _price(price_fn, ticker, ex.period_end, ex.shares_date)
        if ys.price is not None:
            ys.market_equity = ex.shares_outstanding * ys.price
            ys.market_equity_source = "shares x close on period end"
    if ys.market_equity is None and ex.public_float:
        ys.market_equity = ex.public_float
        ys.market_equity_source = "public float (10-K cover; excludes affiliates, mid-year date)"
        ys.warnings.append("market value from public float")
    return _score_altman(ex, sic, ys)


def _score_altman(ex: Extraction, sic: int | None, ys: YearScore) -> YearScore:
    v = ex.values
    fin = altman.Financials(
        current_assets=v["current_assets"],
        current_liabilities=v["current_liabilities"],
        total_assets=v["total_assets"],
        total_liabilities=v["total_liabilities"],
        retained_earnings=v["retained_earnings"],
        ebit=v["ebit"],
        sales=v["sales"],
        book_equity=v["book_equity"],
        market_equity=ys.market_equity,
    )
    ys.score = altman.score(fin, sic)
    ys.status = "scored" if ys.market_equity is not None else "partial"
    if ys.market_equity is None:
        ys.reason = ("no market value: original Z not computed" if not ex.form.startswith(("20-F", "40-F"))
                     else "foreign filer, so no market value is used: original Z not computed")
    if v["retained_earnings"] < 0 or v["book_equity"] < 0:
        ys.warnings.append("negative retained earnings or book equity (often buybacks): read X2/X4 with care")
    return ys


def score_company(
    client: EdgarClient,
    ticker: str,
    cik: int,
    price_fn: PriceFn,
    as_of: date | None = None,
    name: str = "",
    sector: str = "",
) -> Result:
    res = Result(ticker=ticker, cik=cik, name=name, sector=sector)
    try:
        doc = client.company_facts(cik)
        res.sic = client.sic(cik)
    except EdgarError as e:
        res.reason = f"EDGAR: {e}"
        return res

    ex = extract(doc, as_of)
    res.extraction = ex
    res.name = res.name or ex.name
    res.warnings.extend(n for n in ex.notes if not n.startswith("missing "))
    ys = score_extraction(ex, res.sic, ticker, price_fn)
    res.status, res.reason, res.score = ys.status, ys.reason, ys.score
    res.price, res.market_equity_source = ys.price, ys.market_equity_source
    res.warnings.extend(ys.warnings)
    return res


# -- web profile ----------------------------------------------------------
def _num(x: float | None) -> float | None:
    """JSON-safe float (no NaN/inf)."""
    if x is None:
        return None
    x = float(x)
    return x if x == x and abs(x) != float("inf") else None


def filing_url(cik: int, accession: str | None) -> str | None:
    if not accession or "-" not in accession:
        return None
    return f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/{accession}-index.htm"


def _altman_dict(s: altman.Score) -> dict[str, Any]:
    r = s.ratios
    contrib: dict[str, dict[str, float | None]] = {
        "Z''": {"x1": 6.56 * r.x1, "x2": 3.26 * r.x2, "x3": 6.72 * r.x3, "x4": 1.05 * r.x4_book},
    }
    if s.z1 is not None:
        contrib["Z'"] = {"x1": 0.717 * r.x1, "x2": 0.847 * r.x2, "x3": 3.107 * r.x3,
                         "x4": 0.420 * r.x4_book, "x5": 0.998 * r.x5}
    if r.x4_market is not None:
        contrib["Z"] = {"x1": 1.2 * r.x1, "x2": 1.4 * r.x2, "x3": 3.3 * r.x3,
                        "x4": 0.6 * r.x4_market, "x5": 1.0 * r.x5}
    return {
        "z": _num(s.z),
        "z_zone": s.z_zone.value if s.z_zone else None,
        "z1": _num(s.z1),
        "z1_zone": s.z1_zone.value if s.z1_zone else None,
        "z2": _num(s.z2),
        "z2_zone": s.z2_zone.value,
        "primary_model": s.primary_model,
        "primary_score": _num(s.primary_score),
        "primary_zone": s.primary_zone.value,
        "ratios": {"x1": r.x1, "x2": r.x2, "x3": r.x3, "x4_market": _num(r.x4_market),
                   "x4_book": r.x4_book, "x5": r.x5},
        "contributions": {k: {kk: _num(vv) for kk, vv in d.items()} for k, d in contrib.items()},
    }


def build_profile(
    client: EdgarClient,
    ticker: str,
    cik: int,
    price_fn: PriceFn,
    as_of: date | None = None,
    name: str = "",
    sector: str = "",
    years: int = 10,
    demo: bool = False,
) -> dict[str, Any]:
    """Everything the company page shows, as a JSON-serialisable dict.

    Raises EdgarError if the filings can't be fetched.
    """
    as_of = as_of or date.today()
    doc = client.company_facts(cik)
    sic = client.sic(cik)
    sub: dict[str, Any] = {}
    try:
        sub = client.submissions(cik)
    except (EdgarError, AttributeError):
        pass

    history = extract_history(doc, as_of, years)
    data_cik, predecessor_note = cik, None
    if not history and cik in PREDECESSORS:
        # New holding company with no 10-K yet: read the predecessor filer's 10-Ks.
        pred_cik, pred_name = PREDECESSORS[cik]
        pred_doc = client.company_facts(pred_cik)
        pred_history = extract_history(pred_doc, as_of, years)
        if pred_history:
            doc, history, data_cik = pred_doc, pred_history, pred_cik
            predecessor_note = (f"figures are from the 10-Ks of {pred_name} (CIK {pred_cik}), the predecessor "
                                "company; the new holding company hasn't filed its first 10-K yet")
    kind = classify(sic, sector, sub.get("sicDescription", ""))
    financial, reit = kind.financial, kind.reit
    profile: dict[str, Any] = {
        "ticker": ticker,
        "cik": cik,
        "name": name or doc.get("entityName", "") or sub.get("name", ""),
        "sic": sic,
        "sic_description": sub.get("sicDescription", ""),
        "sector": sector,
        "exchange": (sub.get("exchanges") or [""])[0] or "",
        "as_of": as_of.isoformat(),
        "demo": demo,
        "financial_company": financial,
        "caveat": FINANCIAL_CAVEAT if financial else None,
        "reit": reit,
        "sector_note": REIT_NOTE if reit else None,
        "years": [],
        "metrics": [],
        "altman": None,
        "snapshot": None,
        "warnings": [],
        "status": "excluded",
        "reason": "",
        "latest": None,
        "talking_points": None,
        "maturities": None,
        "peer_groups": [{"level": g.level, "code": g.code, "label": g.label} for g in kind.peer_groups],
    }
    if not history:
        form = foreign_annual_form(sub)
        if form:
            profile["status"], profile["reason"] = "not_covered", not_covered_reason(form)
        else:
            profile["reason"] = f"no annual-report balance sheet filed on or before {as_of}"
        return profile

    year_scores: list[YearScore] = []
    metric_hist: dict[str, list[metrics.MetricValue]] = {m.key: [] for m in metrics.METRICS}
    prior: dict[str, float] | None = None
    for ex in history:
        ys = score_extraction(ex, sic, ticker, price_fn)
        year_scores.append(ys)
        mv = metrics.compute(ex.values, prior)
        for k, v in mv.items():
            metric_hist[k].append(v)
        profile["years"].append({
            "period_end": ex.period_end.isoformat(),
            "fiscal_year": ex.fiscal_year,
            "filed": ex.filed.isoformat() if ex.filed else None,
            "accession": ex.accession,
            "filing_url": None if demo else filing_url(data_cik, ex.accession),
            "values": {k: _num(v) for k, v in {**ex.values, **metrics.derived(ex.values)}.items()},
            "sources": dict(ex.sources),
            "shares_outstanding": _num(ex.shares_outstanding),
            "price": _num(ys.price),
            "market_equity": _num(ys.market_equity),
            "market_equity_source": ys.market_equity_source,
            "altman": _altman_dict(ys.score) if ys.score else None,
            "altman_status": ys.status,
            "altman_reason": ys.reason,
            "metrics": {k: _num(v.value) for k, v in mv.items()},
            "warnings": [n for n in ex.notes if not n.startswith("missing ")] + ys.warnings,
            "one_offs": ex.one_offs,
        })
        prior = ex.values

    latest_ex, latest_ys = history[-1], year_scores[-1]
    profile["name"] = profile["name"] or latest_ex.name
    profile["currency"] = latest_ex.currency
    profile["accounting"] = "IFRS" if latest_ex.taxonomy == "ifrs-full" else "US GAAP"
    profile["form"] = latest_ex.form.split("/")[0] or "10-K"
    profile["latest"] = {
        "period_end": latest_ex.period_end.isoformat(),
        "filed": latest_ex.filed.isoformat() if latest_ex.filed else None,
        "accession": latest_ex.accession,
        "filing_url": profile["years"][-1]["filing_url"],
    }
    profile["status"], profile["reason"] = latest_ys.status, latest_ys.reason
    profile["warnings"] = profile["years"][-1]["warnings"]
    if predecessor_note:
        profile["warnings"] = [predecessor_note, *profile["warnings"]]

    vds: dict[str, verdicts.Verdict] = {}
    for m in metrics.METRICS:
        hist = metric_hist[m.key]
        vd = verdicts.judge(m.key, hist)
        vds[m.key] = vd
        latest_v = hist[-1]
        profile["metrics"].append({
            "key": m.key,
            "label": m.label,
            "group": m.group,
            "unit": m.unit,
            "value": _num(latest_v.value),
            "display": verdicts.fmt(m, latest_v.value),
            "note": latest_v.note,
            "rating": vd.rating,
            "trend": vd.trend,
            "reading": vd.reading,
            "formula": m.formula,
            "higher_is_better": m.higher_is_better,
            "thresholds": {"strong": m.strong, "weak": m.weak},
            "inputs": {f: _num(latest_ex.values.get(f)) for f in m.inputs},
            "sources": {f: latest_ex.sources[f] for f in m.inputs if f in latest_ex.sources},
            "history": [{"period_end": y["period_end"], "fiscal_year": y["fiscal_year"], "value": _num(h.value)}
                        for y, h in zip(profile["years"], hist)],
        })

    zone = latest_ys.score.primary_zone if latest_ys.score else None
    # Z' stands in for Z when a listed manufacturer's market value isn't available here: shown,
    # but it doesn't move the verdict (book equity understates listed companies with large
    # buybacks or intangibles). Z and Z'' are the textbook versions and do.
    if latest_ys.score and latest_ys.score.primary_model == "Z'":
        zone = None
    if latest_ys.score:
        s = latest_ys.score
        model = s.primary_model
        hist_scores: list[float | None] = []
        for y in profile["years"]:
            a = y["altman"]
            hist_scores.append(None if a is None else a.get(altman.SCORE_FIELD[model]))
        profile["altman"] = {
            **_altman_dict(s),
            "reading": verdicts.altman_reading(model, s.primary_score, s.primary_zone, hist_scores),
            "cutoffs": {m: list(c) for m, c in altman.CUTOFFS.items()},
            "moves_verdict": model != "Z'",
            "market_equity_source": latest_ys.market_equity_source,
            "why_model": {
                "Z": "Manufacturer (SIC 2000-3999) with a market value: original Z.",
                "Z'": "Manufacturer (SIC 2000-3999) without a market value: Z' (book equity in place of market value).",
                "Z''": "Not a manufacturer: Z'' (no sales/assets term, book equity).",
            }[model],
        }
    snap = verdicts.snapshot(vds, zone, latest_ex.values)
    if not kind.rated:
        # Shown for reference only: no rating on any ratio, group or the company as a whole.
        snap.overall = verdicts.NA
        snap.risk_profile = None
        snap.group_ratings = {}
        snap.headline = "Not rated: operating-company credit ratios don't apply to financial companies."
        plain = {}
        for m in profile["metrics"]:
            m["rating"] = verdicts.NA
            # The figure without the judgement: "thin interest cover" means nothing for a bank,
            # whose interest is the cost of what it lends.
            hist = metric_hist[m["key"]]
            text = verdicts.reading(metrics.BY_KEY[m["key"]], hist[-1], verdicts.NA, verdicts.NA)
            plain[m["reading"]] = m["reading"] = text
        snap.key_points = [plain.get(p, p) for p in snap.key_points]
    profile["snapshot"] = {
        "overall": snap.overall,
        "headline": snap.headline,
        "key_points": snap.key_points,
        "group_ratings": snap.group_ratings,
        "counts": snap.counts,
        "method": snap.method,
        "risk_profile": snap.risk_profile,
    }
    profile["maturities"] = None if financial else maturity_wall(latest_ex)
    profile["one_offs"] = oneoffs.build(profile) if kind.rated else None
    profile["talking_points"] = None if financial else talking_points(profile)
    profile["summary"] = summary.build(profile) if kind.rated else None
    profile["downside"] = downside.build(profile) if kind.rated else None
    if profile.get("altman") is not None:
        profile["altman"]["check_next"] = summary.check_next(profile) if kind.rated else None
    return profile


MATURITY_BUCKETS = ("y1", "y2", "y3", "y4", "y5", "later")


def maturity_wall(ex: Extraction) -> dict[str, Any] | None:
    """Principal due by fiscal year from the debt note's maturity table, beside cash and operating
    cash flow. None unless the next two years and at least one more bucket are tagged."""
    m = ex.maturities
    if "y1" not in m or "y2" not in m or len(m) < 3:
        return None
    fy = ex.fiscal_year or ex.period_end.year
    buckets = [{"key": k, "label": (str(fy + i + 1) if k != "later" else f"After {fy + 5}"),
                "amount": _num(m.get(k))} for i, k in enumerate(MATURITY_BUCKETS)]
    scheduled = sum(v for v in m.values())
    due_2y = m["y1"] + m["y2"]
    share, share_of = _due_share(due_2y, scheduled, ex.values.get("total_debt"), len(m) == len(MATURITY_BUCKETS))
    return {
        "period_end": ex.period_end.isoformat(),
        "fiscal_year": fy,
        "buckets": buckets,
        "scheduled_total": _num(scheduled),
        "due_2y": _num(due_2y),
        "share_2y": _num(share),
        "share_of": share_of,
        "cash": _num(metrics.liquid_assets(ex.values)),
        "cash_label": metrics.liquid_words(ex.values),
        "operating_cash_flow": _num(ex.values.get("operating_cash_flow")),
        "complete": len(m) == len(MATURITY_BUCKETS),
        "source": "Debt maturity table in the annual report's debt note (principal; excludes leases and discounts)",
    }


def _due_share(due: float, scheduled: float, total_debt: float | None, complete: bool) -> tuple[float | None, str | None]:
    """(share due within two years, what it's a share of). The table's own total is the base only
    when the table has every year and accounts for the debt on the balance sheet; a table with gaps
    would overstate the share, so total debt is used instead (Boeing, 2025: no "after five years")."""
    if complete and scheduled > 0 and (not total_debt or scheduled >= 0.9 * total_debt):
        return due / scheduled, "scheduled debt"
    if total_debt and total_debt >= due:
        return due / total_debt, "total debt"
    return None, None


def maturity_points(wall: dict[str, Any] | None, currency: str = "USD") -> tuple[list[str], list[str], list[str]]:
    """(for, against, questions) points from the maturity wall."""

    def _bn(v: float) -> str:
        return summary.money(v, currency)

    if not wall or not wall["due_2y"]:
        return [], [], []
    due, cash, share = wall["due_2y"], wall["cash"], wall["share_2y"]
    fy = wall["fiscal_year"]
    years = f"{fy + 1}-{str(fy + 2)[-2:]}"
    pct = f" ({share:.0%} of {wall.get('share_of') or 'scheduled debt'})" if share is not None else ""
    liquid = wall.get("cash_label") or "cash"
    if cash is not None and due > cash:
        against = [f"{_bn(due)} of debt falls due in {years}{pct}, more than its {_bn(cash)} of {liquid}: "
                   "it relies on refinancing or cash flow to repay it."]
        return [], against, [f"How will the {_bn(due)} due in {years} be refinanced or repaid?"]
    if cash is not None:
        return [f"{liquid.capitalize()} of {_bn(cash)} {'cover' if ' and ' in liquid else 'covers'} the {_bn(due)} of debt due in {years}."], [], []
    return [], [], []


FOREIGN_ANNUAL_FORMS = ("20-F", "40-F")


def foreign_annual_form(submissions: dict[str, Any]) -> str | None:
    """'20-F' or '40-F' when a filer reports annually on a foreign form and has never filed a
    10-K in its recent history; None otherwise."""
    forms = ((submissions or {}).get("filings") or {}).get("recent", {}).get("form") or []
    base = {f.split("/")[0] for f in forms}
    if base & {"10-K", "10-KT"}:
        return None
    return next((f for f in FOREIGN_ANNUAL_FORMS if f in base), None)


def not_covered_reason(form: str) -> str:
    return (f"Files a {form} with the SEC, and its annual figures aren't tagged in a form ZScreen "
            "can read (no balance sheet in the SEC's XBRL data).")


def talking_points(profile: dict[str, Any]) -> dict[str, Any]:
    """Interview talking points from the rule-based note: the points for and against lending,
    the trend and questions for management. Points for each side, never a verdict."""
    from .commentary import rules_note

    note = rules_note(profile)
    mets = profile.get("metrics", [])
    # For: strong ratios first, then adequate ones as mitigants (cover and cash flow matter most
    # to a lender), so a weak company still has points on its side of the case.
    order = {"Coverage": 0, "Cash flow": 1, "Liquidity": 2, "Leverage": 3, "Profitability": 4}
    pro = [m["reading"] for m in mets if m["rating"] == "strong"][:3]
    adequate = sorted((m for m in mets if m["rating"] == "adequate"), key=lambda m: order.get(m["group"], 9))
    pro += [m["reading"] for m in adequate][: max(0, 3 - len(pro))]
    m_for, m_against, m_q = maturity_points(profile.get("maturities"), profile.get("currency") or "USD")
    o_for, o_against, o_q = oneoffs.points(profile.get("one_offs"))
    against = o_against + [r for r in note.risks if r != "No metric rates as weak."] + m_against
    return {"for": (o_for + pro + m_for) or ["No ratio rates strong or adequate."],
            "against": against or note.risks, "trend": note.trend, "questions": o_q + m_q + note.questions}
