"""SEC EDGAR client: fetch with a declared User-Agent, rate-limit, cache to disk.

SEC asks automated clients to identify themselves and stay under 10 requests a
second: https://www.sec.gov/os/accessing-edgar-data
Set ZSCREEN_USER_AGENT, e.g. "ZScreen Your Name you@example.com".
"""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Any

import requests

COMPANYFACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"

DEFAULT_CACHE = Path("data/raw")
MIN_INTERVAL_S = 0.12  # keeps us under 10 requests/second


class EdgarError(RuntimeError):
    pass


class EdgarClient:
    def __init__(
        self,
        user_agent: str | None = None,
        cache_dir: Path = DEFAULT_CACHE,
        session: requests.Session | None = None,
        offline: bool = False,
    ) -> None:
        self.user_agent = user_agent or os.environ.get("ZSCREEN_USER_AGENT", "")
        self.cache_dir = Path(cache_dir)
        self.session = session or requests.Session()
        self.offline = offline
        self._last_request = 0.0

    # -- public -----------------------------------------------------------
    def company_facts(self, cik: int) -> dict[str, Any]:
        return self._get_json(COMPANYFACTS_URL.format(cik=cik), f"companyfacts/{cik:010d}.json")

    def submissions(self, cik: int) -> dict[str, Any]:
        return self._get_json(SUBMISSIONS_URL.format(cik=cik), f"submissions/{cik:010d}.json")

    def sic(self, cik: int) -> int | None:
        raw = self.submissions(cik).get("sic")
        try:
            return int(raw)
        except (TypeError, ValueError):
            return None

    def ticker_map(self) -> dict[str, int]:
        """Ticker (upper case) -> CIK, from SEC's own list."""
        data = self._get_json(TICKERS_URL, "company_tickers.json")
        return {row["ticker"].upper(): int(row["cik_str"]) for row in data.values()}

    def company_list(self) -> list[dict[str, Any]]:
        """Every SEC-listed ticker with its CIK and company name."""
        data = self._get_json(TICKERS_URL, "company_tickers.json")
        return [{"ticker": r["ticker"].upper(), "cik": int(r["cik_str"]), "name": r.get("title", "")}
                for r in data.values()]

    # -- internals --------------------------------------------------------
    def _get_json(self, url: str, cache_name: str) -> dict[str, Any]:
        path = self.cache_dir / cache_name
        if path.exists():
            return json.loads(path.read_text())
        if self.offline:
            raise EdgarError(f"not cached and offline: {cache_name}")
        if not self.user_agent or "@" not in self.user_agent:
            raise EdgarError(
                "Set ZSCREEN_USER_AGENT to a name and email, "
                'e.g. "ZScreen Jane Doe jane@example.com" (SEC requirement).'
            )
        data = self._request(url)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(data))
        os.replace(tmp, path)  # atomic: a concurrent reader never sees half a file
        return data

    def _request(self, url: str, retries: int = 3) -> dict[str, Any]:
        for attempt in range(retries + 1):
            wait = MIN_INTERVAL_S - (time.monotonic() - self._last_request)
            if wait > 0:
                time.sleep(wait)
            self._last_request = time.monotonic()
            try:
                resp = self.session.get(
                    url, headers={"User-Agent": self.user_agent, "Accept-Encoding": "gzip, deflate"}, timeout=30
                )
            except requests.RequestException as e:
                if attempt < retries:
                    time.sleep(2**attempt)
                    continue
                raise EdgarError(f"network error reaching SEC ({type(e).__name__})") from e
            if resp.status_code == 200:
                try:
                    return resp.json()
                except ValueError as e:
                    raise EdgarError(f"SEC returned something that isn't JSON for {url}") from e
            if resp.status_code == 404:
                raise EdgarError(f"404 Not Found: {url}")
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2**attempt)
                continue
            raise EdgarError(f"HTTP {resp.status_code} for {url}")
        raise EdgarError(f"gave up on {url}")
