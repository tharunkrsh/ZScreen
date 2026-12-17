"""Sanity checks: score names with a known outcome and compare with expectations.

known_names.csv columns: ticker, cik, name, group, expected, as_of, note
- group: "strong" or "weak"
- expected: zones that count as a hit, separated by "/" (e.g. "Safe" or "Distress/Grey")
- as_of: date to score at (blank = today). For past failures, use a date shortly
  before the bankruptcy filing so the last 10-K before failure is used.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

from .edgar import EdgarClient
from .pipeline import score_company
from .prices import PriceFn


def run(path: Path, client: EdgarClient, price_fn: PriceFn) -> pd.DataFrame:
    known = pd.read_csv(path, dtype=str, keep_default_na=False)
    out = []
    for k in known.itertuples(index=False):
        as_of = date.fromisoformat(k.as_of) if k.as_of else date.today()
        res = score_company(client, k.ticker, int(k.cik), price_fn, as_of=as_of, name=k.name)
        expected = {e.strip() for e in str(k.expected).split("/")}
        zone = res.score.primary_zone.value if res.score else None
        out.append(
            {
                "ticker": k.ticker,
                "group": k.group,
                "as_of": as_of.isoformat(),
                "period_end": res.extraction.period_end.isoformat()
                if res.extraction and res.extraction.period_end
                else "",
                "model": res.score.primary_model if res.score else "",
                "score": res.score.primary_score if res.score else None,
                "zone": zone or "",
                "expected": k.expected,
                "result": "as expected" if zone in expected else ("not scored" if zone is None else "MISS"),
                "detail": res.reason or "; ".join(res.warnings),
            }
        )
    return pd.DataFrame(out)
