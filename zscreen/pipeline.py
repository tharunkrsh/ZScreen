"""Score one company end to end: facts -> checks -> market value -> Altman."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from . import altman
from .checks import is_hard_fail, run_checks
from .edgar import EdgarClient, EdgarError
from .extract import Extraction, extract
from .prices import PriceFn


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
    if ex.period_end is None:
        res.reason = "; ".join(ex.notes)
        return res
    if ex.missing:
        res.reason = "missing " + ", ".join(ex.missing)
        return res

    fails = run_checks(ex)
    hard = [f for f in fails if is_hard_fail(f)]
    res.warnings.extend(f for f in fails if not is_hard_fail(f))
    if hard:
        res.reason = "failed checks: " + "; ".join(hard)
        return res

    market_equity = None
    if ex.shares_outstanding:
        res.price = price_fn(ticker, ex.period_end)
        if res.price is not None:
            market_equity = ex.shares_outstanding * res.price
            res.market_equity_source = "shares x close on period end"
    if market_equity is None and ex.public_float:
        market_equity = ex.public_float
        res.market_equity_source = "public float (10-K cover; excludes affiliates, mid-year date)"
        res.warnings.append("market value from public float")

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
        market_equity=market_equity,
    )
    res.score = altman.score(fin, res.sic)
    res.status = "scored" if market_equity is not None else "partial"
    if market_equity is None:
        res.reason = "no market value: original Z not computed"
    if v["retained_earnings"] < 0 or v["book_equity"] < 0:
        res.warnings.append("negative retained earnings or book equity (often buybacks): read X2/X4 with care")
    return res
