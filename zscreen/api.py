"""Local web API for the ZScreen app, plus the built frontend.

Run with `zscreen serve` (live SEC data) or `zscreen serve --demo`
(fictional companies, no network).
"""

from __future__ import annotations

import json
import threading
from collections import OrderedDict
from functools import lru_cache
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

from . import __version__, cases, commentary, peers, screen
from .classify import FEATURED_LIVE
from .edgar import EdgarClient, EdgarError
from .pipeline import build_profile
from .prices import PriceFn, yfinance_close

STATIC_DIR = Path(__file__).parent / "static"
UNIVERSE_CSV = Path("data/universe.csv")
SECTOR_STATS_JSON = Path("site/data/sectors.json")  # written by `zscreen build-site site ...`
SCREEN_JSON = Path("site/data/screen.json")  # likewise


class CommentaryRequest(BaseModel):
    as_of: str | None = None
    refresh: bool = False


@dataclass
class State:
    demo: bool
    offline: bool
    client: Any
    price_fn: PriceFn
    universe: pd.DataFrame | None
    sector_stats: dict[str, Any] | None = None  # for the latest view only; see peers.py
    stories: dict[str, str] = field(default_factory=dict)
    profiles: OrderedDict = field(default_factory=OrderedDict)
    lock: threading.Lock = field(default_factory=threading.Lock)


def _err(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message})


def _edgar_http_error(e: EdgarError) -> HTTPException:
    msg = str(e)
    if "not cached and offline" in msg:
        return _err(503, "offline_not_cached",
                    "This company's filings aren't cached, and the server is running offline. "
                    "Restart without --offline to fetch them from SEC EDGAR.")
    if "ZSCREEN_USER_AGENT" in msg:
        return _err(400, "user_agent_missing",
                    "SEC EDGAR asks every client to identify itself. Add a line like "
                    'ZSCREEN_USER_AGENT="ZScreen Your Name you@example.com" to the .env file '
                    "in the project folder, then restart `zscreen serve`.")
    if "404" in msg or "not a demo company" in msg:
        return _err(404, "not_found", "SEC EDGAR has no XBRL financial data for this company.")
    return _err(502, "edgar_error", f"Couldn't fetch filings from SEC EDGAR: {msg}")


def _load_universe(path: Path) -> pd.DataFrame | None:
    try:
        df = pd.read_csv(path)
        df["ticker"] = df["ticker"].astype(str).str.upper()
        return df
    except (OSError, ValueError, KeyError):
        return None


def _load_sector_stats(path: Path) -> dict[str, Any] | None:
    try:
        return peers.from_json(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError, TypeError):
        return None


@lru_cache(maxsize=1)
def _cases() -> tuple[dict[str, Any], ...]:
    """The practice cases. Made-up companies, so the same in every mode; built once."""
    return tuple(cases.build_cases())


def create_app(demo: bool = False, offline: bool = False, client: Any = None,
               price_fn: PriceFn | None = None, sector_stats: dict[str, Any] | None = None) -> FastAPI:
    if demo:
        from .demo import DemoClient

        dc = client or DemoClient()
        state = State(demo=True, offline=True, client=dc, price_fn=price_fn or dc.price, universe=None,
                      stories={c.ticker: c.story for c in dc.companies})
    else:
        state = State(demo=False, offline=offline, client=client or EdgarClient(offline=offline),
                      price_fn=price_fn or yfinance_close, universe=_load_universe(UNIVERSE_CSV),
                      sector_stats=sector_stats or _load_sector_stats(SECTOR_STATS_JSON))

    app = FastAPI(title="ZScreen", version=__version__)
    app.state.zs = state

    # -- helpers ------------------------------------------------------------
    def companies() -> list[dict[str, Any]]:
        """Every searchable company: demo list, or SEC's list (falling back to the S&P snapshot)."""
        if state.demo:
            return state.client.company_list()
        try:
            return state.client.company_list()
        except EdgarError:
            if state.universe is None:
                return []
            return [{"ticker": r.ticker, "cik": int(r.cik), "name": r.name}
                    for r in state.universe.itertuples(index=False)]

    def universe_row(ticker: str) -> dict[str, Any] | None:
        if state.universe is None:
            return None
        hit = state.universe[state.universe["ticker"] == ticker]
        return None if hit.empty else hit.iloc[0].to_dict()

    def resolve(ticker: str, cik: int | None) -> tuple[int, str, str]:
        """(cik, name, sector) for a ticker."""
        row = universe_row(ticker)
        sector = str(row["sector"]) if row else ""
        if cik is not None:
            return cik, str(row["name"]) if row else "", sector
        if state.demo:
            c = next((c for c in state.client.companies if c.ticker == ticker), None)
            if c is None:
                raise _err(404, "not_found", f"{ticker} isn't one of the demo companies.")
            return c.cik, c.name, c.sector
        if row:
            return int(row["cik"]), str(row["name"]), sector
        try:
            m = {c["ticker"]: c for c in state.client.company_list()}
        except EdgarError as e:
            raise _edgar_http_error(e) from e
        if ticker not in m:
            raise _err(404, "not_found", f"{ticker} isn't in SEC's list of company tickers.")
        return m[ticker]["cik"], m[ticker]["name"], ""

    def profile(ticker: str, as_of: str | None, cik: int | None = None) -> dict[str, Any]:
        ticker = ticker.strip().upper()
        try:
            day = date.fromisoformat(as_of) if as_of else date.today()
        except ValueError as e:
            raise _err(400, "bad_date", "as_of must be a date like 2024-06-30.") from e
        latest_view = as_of is None
        key = (ticker, day, cik, latest_view)
        with state.lock:
            if key in state.profiles:
                state.profiles.move_to_end(key)
                return state.profiles[key]
        cik_, name, sector = resolve(ticker, cik)
        try:
            p = build_profile(state.client, ticker, cik_, state.price_fn, as_of=day, name=name,
                              sector=sector, demo=state.demo)
        except EdgarError as e:
            raise _edgar_http_error(e) from e
        if not p["years"]:
            code = "not_covered" if p["status"] == "not_covered" else "not_found"
            raise _err(404, code, p["reason"] or "No 10-K filings found for this company.")
        # Sector stats are a snapshot of today's filings, so an earlier "as of" view has none.
        p = peers.annotate(p, state.sector_stats if latest_view else None)
        with state.lock:
            state.profiles[key] = p
            while len(state.profiles) > 64:
                state.profiles.popitem(last=False)
        return p

    # -- routes -------------------------------------------------------------
    @app.get("/api/health")
    def health() -> dict[str, Any]:
        ua = bool(getattr(state.client, "user_agent", "") and "@" in state.client.user_agent)
        return {
            "mode": "demo" if state.demo else "live",
            "offline": state.offline,
            "ai": {"available": commentary.ai_available(),
                   "model": commentary.model_name() if commentary.ai_available() else None},
            "user_agent_set": True if state.demo else ua,
            "version": __version__,
        }

    @app.get("/api/search")
    def search(q: str = Query("", max_length=80), limit: int = Query(8, ge=1, le=50)) -> dict[str, Any]:
        q = q.strip()
        if not q:
            return {"results": []}
        qu, ql = q.upper(), q.lower()
        exact, prefix, name_hit = [], [], []
        for c in companies():
            t, n = c["ticker"], c.get("name", "")
            if t == qu:
                exact.append(c)
            elif t.startswith(qu):
                prefix.append(c)
            elif ql in n.lower():
                name_hit.append(c)
        prefix.sort(key=lambda c: len(c["ticker"]))
        name_hit.sort(key=lambda c: (not c["name"].lower().startswith(ql), len(c["name"])))
        seen, out = set(), []
        for c in exact + prefix + name_hit:
            if c["cik"] in seen:
                continue
            seen.add(c["cik"])
            out.append({"ticker": c["ticker"], "name": c["name"], "cik": c["cik"], "demo": state.demo})
            if len(out) == limit:
                break
        return {"results": out}

    @app.get("/api/featured")
    def featured() -> dict[str, Any]:
        if state.demo:
            return {"companies": [{"ticker": c.ticker, "name": c.name, "cik": c.cik, "sector": c.sector,
                                   "story": c.story} for c in state.client.companies]}
        out = []
        for t in FEATURED_LIVE:
            row = universe_row(t)
            if row:
                out.append({"ticker": t, "name": row["name"], "cik": int(row["cik"]),
                            "sector": row["sector"], "story": row.get("sub_industry", "")})
        return {"companies": out}

    @app.get("/api/company/{ticker}")
    def company(ticker: str, as_of: str | None = None, cik: int | None = None) -> dict[str, Any]:
        return profile(ticker, as_of, cik)

    @app.post("/api/company/{ticker}/commentary")
    def company_commentary(ticker: str, body: CommentaryRequest | None = None) -> dict[str, Any]:
        body = body or CommentaryRequest()
        p = profile(ticker, body.as_of)
        return commentary.generate(p, refresh=body.refresh)

    @app.get("/api/screen")
    def screen_list() -> dict[str, Any]:
        """Every company with the figures the results page sorts on. Too slow to work out on
        demand for real companies, so live mode serves the last site build's list."""
        if state.demo:
            today = date.today()
            return screen.to_json([screen.screen_row(profile(c.ticker, None), [c.ticker], c.name, today)
                                   for c in state.client.companies], today)
        try:
            return json.loads(SCREEN_JSON.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise _err(404, "not_found", "The company list isn't built yet. Run `zscreen build-site site` first.") from e

    @app.get("/api/cases")
    def case_list() -> dict[str, Any]:
        return cases.case_index(list(_cases()))

    @app.get("/api/cases/{case_id}")
    def case_detail(case_id: str) -> dict[str, Any]:
        found = next((c for c in _cases() if c["id"] == case_id), None)
        if found is None:
            raise _err(404, "not_found", f"No practice case {case_id}")
        return found

    @app.get("/api/{rest:path}", include_in_schema=False)
    def api_404(rest: str):
        raise _err(404, "not_found", f"No API route /api/{rest}")

    # -- frontend -----------------------------------------------------------
    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        index = STATIC_DIR / "index.html"
        if not index.exists():
            return HTMLResponse(
                "<h1>ZScreen</h1><p>The web frontend isn't built yet. Run "
                "<code>cd web &amp;&amp; npm install &amp;&amp; npm run build</code>, then restart.</p>"
                "<p>The API is up: try <a href='/api/health'>/api/health</a>.</p>", status_code=200)
        target = (STATIC_DIR / path).resolve()
        if path and target.is_file() and STATIC_DIR.resolve() in target.parents:
            return FileResponse(target)
        return FileResponse(index)

    return app
