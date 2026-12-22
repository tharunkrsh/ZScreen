"""Build ZScreen as a static website: one JSON file per company, plus search and meta files.

The hosted version has no server. A nightly job reads SEC's bulk files, works out every
company's profile with the same code the local app uses, and writes:

    data/meta.json              when it was built, how many companies
    data/search.json            [[ticker, name, cik], ...] for client-side search
    data/screen.json            one row per company, to sort and filter on the results page
    data/featured.json          the companies shown on the home page
    data/company/{TICKER}.json  the full profile, as /api/company/{ticker} returns it
    data/cases/index.json       the practice cases (no answers), the risk checklist and the calls
    data/cases/{id}.json        one practice case: accounts, answer and full analysis

Market value comes from the public float on each 10-K cover (no price feed is licensed for
redistribution), so Altman X4 is an approximation and the profile says so.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import zipfile
import zlib
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

from . import __version__, cases, peers, screen
from .classify import FEATURED_LIVE
from .edgar import EdgarError
from .pipeline import build_profile, foreign_annual_form, not_covered_reason
from .prices import no_prices

_SAFE_TICKER = re.compile(r"^[A-Z0-9][A-Z0-9.\-]{0,11}$")


class BulkClient:
    """Reads SEC's nightly bulk archives (companyfacts.zip, submissions.zip) like EdgarClient.

    Both archives hold one CIK##########.json per company. The zips are opened lazily so the
    client can be sent to worker processes.
    """

    def __init__(self, facts_zip: Path, submissions_zip: Path, tickers_json: Path) -> None:
        self.facts_zip, self.submissions_zip, self.tickers_json = map(Path, (facts_zip, submissions_zip, tickers_json))
        self._zips: dict[tuple[str, int], zipfile.ZipFile] = {}
        self._facts_names: set[str] | None = None

    def __getstate__(self) -> dict[str, Any]:
        return {**self.__dict__, "_zips": {}, "_facts_names": None}

    def _zip(self, path: Path) -> zipfile.ZipFile:
        # One open handle per process. Worker processes forked on Linux inherit the parent's open
        # files and share their read position, so reads through an inherited handle race and come
        # back as "damaged" entries. Keying by process id makes each worker open its own.
        key = (str(path), os.getpid())
        if key not in self._zips:
            self._zips[key] = zipfile.ZipFile(path)
        return self._zips[key]

    def _read(self, path: Path, cik: int) -> dict[str, Any]:
        try:
            return json.loads(self._zip(path).read(f"CIK{cik:010d}.json"))
        except KeyError as e:
            raise EdgarError(f"CIK {cik} not in {path.name}") from e
        except (zipfile.BadZipFile, zlib.error, EOFError, ValueError) as e:
            # One damaged entry (bad CRC, truncated, bad JSON) skips that company, not the build.
            raise EdgarError(f"CIK {cik}: damaged entry in {path.name} ({e})") from e

    def has_facts(self, cik: int) -> bool:
        if self._facts_names is None:
            self._facts_names = set(self._zip(self.facts_zip).namelist())
        return f"CIK{cik:010d}.json" in self._facts_names

    def company_facts(self, cik: int) -> dict[str, Any]:
        return self._read(self.facts_zip, cik)

    def submissions(self, cik: int) -> dict[str, Any]:
        return self._read(self.submissions_zip, cik)

    def sic(self, cik: int) -> int | None:
        try:
            return int(self.submissions(cik).get("sic"))
        except (EdgarError, TypeError, ValueError):
            return None

    def company_list(self) -> list[dict[str, Any]]:
        data = json.loads(self.tickers_json.read_text())
        return [{"ticker": r["ticker"].upper(), "cik": int(r["cik_str"]), "name": r.get("title", "")}
                for r in data.values()]


@dataclass
class BuildStats:
    written: int = 0
    not_covered: int = 0
    skipped: int = 0
    sector_groups: int = 0  # peer groups with enough companies for a sector comparison
    compared: int = 0  # company files given a sector comparison
    errors: list[str] = field(default_factory=list)


def _dump(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, separators=(",", ":"), allow_nan=False), encoding="utf-8")


# Worker state: set once per process so the client isn't re-sent with every company.
_W: dict[str, Any] = {}


def _init_worker(client: Any, as_of: date, demo: bool) -> None:
    _W.update(client=client, as_of=as_of, demo=demo)


def _not_covered_stub(cik: int, ticker: str, name: str, form: str) -> dict[str, Any]:
    """A small page for a foreign filer: findable in search, opens to 'not covered yet'."""
    return {"ticker": ticker, "cik": cik, "name": name, "status": "not_covered",
            "reason": not_covered_reason(form), "form": form, "years": []}


def _profile_one(job: tuple[int, str, str, str]) -> tuple[int, str, dict[str, Any] | None, str]:
    """(cik, ticker, profile or None, error) for one company. Foreign filers get a stub.
    Never raises for data problems: a bad company is reported, and the build goes on."""
    try:
        return _profile_one_unsafe(job)
    except EdgarError as e:
        cik, ticker = job[0], job[1]
        return cik, ticker, None, f"{ticker} ({cik}): {e}"


def _profile_one_unsafe(job: tuple[int, str, str, str]) -> tuple[int, str, dict[str, Any] | None, str]:
    cik, ticker, name, sector = job
    client = _W["client"]
    has_facts = getattr(client, "has_facts", None)
    if has_facts is not None and not has_facts(cik):
        try:
            form = foreign_annual_form(client.submissions(cik))
        except EdgarError:
            form = None
        return cik, ticker, (_not_covered_stub(cik, ticker, name, form) if form else None), ""
    try:
        p = build_profile(client, ticker, cik, no_prices, as_of=_W["as_of"], name=name,
                          sector=sector, demo=_W["demo"])
    except (EdgarError, ValueError, KeyError, TypeError, ZeroDivisionError) as e:
        return cik, ticker, None, f"{ticker} ({cik}): {type(e).__name__}: {e}"
    if p["status"] == "not_covered":
        form = foreign_annual_form(client.submissions(cik)) or "20-F"
        return cik, ticker, _not_covered_stub(cik, ticker, name or p["name"], form), ""
    if not p["years"]:
        return cik, ticker, None, ""
    return cik, ticker, p, ""


def build_site(
    out: Path,
    client: Any,
    companies: Iterable[dict[str, Any]],
    featured: list[dict[str, Any]],
    as_of: date | None = None,
    demo: bool = False,
    web_dir: Path | None = None,
    workers: int = 1,
    progress: Callable[[int, int], None] | None = None,
) -> BuildStats:
    """Write the static site into `out`. `companies` rows need ticker, cik and name (sector optional).

    Every ticker of a company gets its own file (share classes share a CIK); the profile is
    worked out once per CIK. Companies with no 10-K history are left out of search.
    """
    out, as_of = Path(out), as_of or date.today()
    data = out / "data"
    if web_dir is not None:
        if not (Path(web_dir) / "index.html").exists():
            raise FileNotFoundError(f"{web_dir} has no index.html: run `npm run build:static` in web/ first")
        shutil.copytree(web_dir, out, dirs_exist_ok=True)
    if (data / "company").exists():
        shutil.rmtree(data / "company")

    by_cik: dict[int, list[dict[str, Any]]] = {}
    for c in companies:
        t = c["ticker"].upper()
        if _SAFE_TICKER.match(t):
            by_cik.setdefault(int(c["cik"]), []).append({**c, "ticker": t})
    jobs = [(cik, rows[0]["ticker"], rows[0].get("name", ""), rows[0].get("sector", ""))
            for cik, rows in by_cik.items()]

    stats, search = BuildStats(), []
    peer_rows: list[dict[str, Any]] = []
    screen_rows: list[dict[str, Any]] = []
    to_compare: list[int] = []  # CIKs whose files get a sector comparison in the second stage
    if workers > 1:
        pool = ProcessPoolExecutor(workers, initializer=_init_worker, initargs=(client, as_of, demo))
        results = pool.map(_profile_one, jobs, chunksize=16)
    else:
        pool = None
        _init_worker(client, as_of, demo)
        results = map(_profile_one, jobs)
    try:
        for i, (cik, _, p, err) in enumerate(results, 1):
            if progress:
                progress(i, len(jobs))
            if p is None:
                stats.skipped += 1
                if err:
                    stats.errors.append(err)
                continue
            if p.get("peer_groups") and not p.get("financial_company"):
                to_compare.append(cik)
                peer_rows.append(peers.peer_row(p))
            written = []
            for row in by_cik[cik]:
                try:
                    _dump(data / "company" / f"{row['ticker']}.json", {**p, "ticker": row["ticker"]})
                except ValueError as e:  # e.g. a NaN that slipped through
                    stats.errors.append(f"{row['ticker']} ({cik}): {e}")
                    continue
                search.append([row["ticker"], row.get("name") or p["name"], cik])
                written.append(row["ticker"])
                stats.written += 1
                stats.not_covered += p.get("status") == "not_covered"
            if written:
                name = by_cik[cik][0].get("name") or p["name"]
                screen_rows.append(screen.screen_row(p, written, name, as_of))
    finally:
        if pool:
            pool.shutdown()

    _compare_sectors(data, by_cik, to_compare, peer_rows, as_of, stats)

    have = {s[0] for s in search}
    search.sort(key=lambda s: s[0])
    _dump(data / "search.json", {"companies": search})
    _dump(data / "screen.json", screen.to_json(screen_rows, as_of))
    _dump(data / "featured.json", {"companies": [f for f in featured if f["ticker"] in have]})
    built_cases = cases.build_cases()
    _dump(data / "cases" / "index.json", cases.case_index(built_cases))
    for c in built_cases:
        _dump(data / "cases" / f"{c['id']}.json", c)
    _dump(data / "meta.json", {
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "as_of": as_of.isoformat(),
        "companies": len(search),
        "demo": demo,
        "version": __version__,
    })
    return stats


def _compare_sectors(data: Path, by_cik: dict[int, list[dict[str, Any]]], ciks: list[int],
                     rows: list[dict[str, Any] | None], as_of: date, stats: BuildStats) -> None:
    """Second stage, once every company is profiled: sector stats into data/sectors.json, then
    each comparable company's files rewritten with its placements."""
    sector_stats = peers.build_stats([r for r in rows if r], as_of)
    _dump(data / "sectors.json", peers.to_json(sector_stats))
    stats.sector_groups = len(sector_stats["groups"])
    if not sector_stats["groups"]:
        return
    for cik in ciks:
        tickers = [r["ticker"] for r in by_cik[cik]]
        files = [data / "company" / f"{t}.json" for t in tickers]
        existing = [f for f in files if f.exists()]
        if not existing:
            continue
        p = peers.annotate(json.loads(existing[0].read_text(encoding="utf-8")), sector_stats)
        for f, t in zip(files, tickers):
            if f.exists():
                _dump(f, {**p, "ticker": t})
        stats.compared += 1


def demo_inputs() -> tuple[Any, list[dict[str, Any]], list[dict[str, Any]]]:
    from .demo import DemoClient

    client = DemoClient()
    rows = [{"ticker": c.ticker, "name": c.name, "cik": c.cik, "sector": c.sector} for c in client.companies]
    featured = [{"ticker": c.ticker, "name": c.name, "cik": c.cik, "sector": c.sector, "story": c.story}
                for c in client.companies]
    return client, rows, featured


def live_featured(client: BulkClient, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_t = {r["ticker"]: r for r in rows}
    out = []
    for t in FEATURED_LIVE:
        r = by_t.get(t)
        if not r:
            continue
        try:
            desc = client.submissions(r["cik"]).get("sicDescription", "")
        except EdgarError:
            desc = ""
        out.append({"ticker": t, "name": r["name"], "cik": r["cik"], "sector": "", "story": desc})
    return out


def default_workers() -> int:
    return max(1, min(8, (os.cpu_count() or 2) - 1))
