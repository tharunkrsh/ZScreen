"""Compare ZScreen's latest-year figures with the statements in each company's annual report (10-K, 20-F, 40-F).

For each ticker this builds the profile from SEC's XBRL data (as the app does), then opens the
10-K's own statement pages (the R pages SEC renders for every filing: balance sheet, income
statement, cash flow) and looks for each ZScreen figure among the statement lines.

    python scripts/verify_filings.py AAPL F BA ...    # prints a report, saves JSON to data/cache/verify/

A figure "matches" when a statement line has the same value (within 0.5%). Total debt is usually
spread over several lines, so its candidate lines are listed for a person to add up.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from datetime import date
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from zscreen.edgar import EdgarClient  # noqa: E402
from zscreen.pipeline import build_profile  # noqa: E402
from zscreen.prices import no_prices, yfinance_close  # noqa: E402

OUT = Path("data/cache/verify")
FIELDS = ["sales", "ebit", "total_assets", "cash", "operating_cash_flow", "interest_expense",
          "total_debt", "current_assets", "current_liabilities", "total_liabilities", "book_equity"]
DEBT_WORDS = re.compile(r"debt|long-term obligations|borrowing|notes payable|loans payable|notes and loans|commercial paper|term loan|credit facilit|senior notes", re.I)
DEBT_EXCLUDE = re.compile(r"securities|deferred|issuance|repayment|proceeds|payments? (of|on)|extinguishment|discount", re.I)

_last = [0.0]


def sec_get(session: requests.Session, url: str) -> requests.Response:
    wait = 0.15 - (time.monotonic() - _last[0])  # stay well under SEC's 10 requests a second
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.monotonic()
    r = session.get(url, headers={"User-Agent": os.environ["ZSCREEN_USER_AGENT"]}, timeout=30)
    r.raise_for_status()
    return r


def _num(text: str) -> float | None:
    t = text.replace("$", "").replace(",", "").replace("\xa0", " ").strip()
    neg = t.startswith("(") and t.endswith(")")
    t = t.strip("()").strip()
    try:
        v = float(t)
    except ValueError:
        return None
    return -v if neg else v


def _scale(header: str) -> float:
    h = header.lower()
    m = re.search(r"(?:\$|£|€|¥|\b[a-z]{3})\s*in\s*(billions|millions|thousands)", h)
    if m:
        return {"billions": 1e9, "millions": 1e6, "thousands": 1e3}[m.group(1)]
    if "shares in" in h:  # "shares in Millions" scales share counts, not dollars
        return 1.0
    if "in billions" in h:
        return 1e9
    if "in millions" in h:
        return 1e6
    if "in thousands" in h:
        return 1e3
    return 1.0


def read_statement(html: str) -> tuple[str, list[tuple[str, float]]]:
    """(title, [(label, value in dollars)]) using the first numeric column (the latest period)."""
    soup = BeautifulSoup(html, "lxml")
    table = soup.find("table")
    if table is None:
        return "", []
    rows = table.find_all("tr")
    header = " ".join(th.get_text(" ", strip=True) for th in rows[0].find_all("th")) if rows else ""
    scale = _scale(header)
    out = []
    for tr in rows:
        cells = tr.find_all("td")
        if len(cells) < 2:
            continue
        label = cells[0].get_text(" ", strip=True)
        for c in cells[1:]:
            v = _num(c.get_text(" ", strip=True))
            if v is not None:
                out.append((label, v * scale))
                break
    return header, out


def statements(session: requests.Session, cik: int, accession: str) -> dict[str, tuple[str, list]]:
    base = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/"
    root = etree.fromstring(sec_get(session, base + "FilingSummary.xml").content)
    picks: dict[str, str] = {}
    for rep in root.iter("Report"):
        cat = (rep.findtext("MenuCategory") or "").lower()
        name = (rep.findtext("ShortName") or "").lower()
        html = rep.findtext("HtmlFileName")
        if cat != "statements" or not html or "parenthetical" in name:
            continue
        if any(w in name for w in ("balance sheet", "financial position", "financial condition")):
            picks.setdefault("balance", html)
        elif "cash flow" in name:
            picks.setdefault("cash_flow", html)
        elif ("comprehensive" not in name or "income" not in picks) and any(
                w in name for w in ("operations", "income", "earnings")) and "equity" not in name:
            picks.setdefault("income", html)
    return {k: read_statement(sec_get(session, base + v).text) for k, v in picks.items()}


def compare(values: dict[str, float], stmts: dict[str, tuple[str, list]]) -> dict[str, Any]:
    lines = [(k, lab, v) for k, (_, rows) in stmts.items() for lab, v in rows]
    res: dict[str, Any] = {}
    for f in FIELDS:
        ours = values.get(f)
        if ours is None:
            res[f] = {"ours": None, "status": "not tagged"}
            continue
        hits = [(k, lab, v) for k, lab, v in lines
                if abs(v - ours) <= max(abs(ours) * 0.005, 1.0) or abs(-v - ours) <= max(abs(ours) * 0.005, 1.0)]
        if hits:
            res[f] = {"ours": ours, "status": "match", "line": f"{hits[0][0]}: {hits[0][1]}"}
        else:
            res[f] = {"ours": ours, "status": "no line"}
    debt_lines = [(lab, v) for k, lab, v in lines if k == "balance" and DEBT_WORDS.search(lab)
                  and not DEBT_EXCLUDE.search(lab)]
    res["debt_lines"] = debt_lines
    # Debt is spread over several lines: compare with their sum, not with any single line.
    ours = values.get("total_debt")
    if ours is not None:
        total = sum(v for _, v in debt_lines)
        single = [lab for lab, v in debt_lines if abs(v - ours) <= max(abs(ours) * 0.005, 1.0)]
        if debt_lines and abs(total - ours) <= max(abs(ours) * 0.005, 1.0):
            res["total_debt"] = {"ours": ours, "status": "match", "line": "sum of debt lines"}
        elif single:
            res["total_debt"] = {"ours": ours, "status": "match", "line": f"balance: {single[0]}"}
        else:
            res["total_debt"] = {"ours": ours, "status": "check", "line": f"debt lines sum to {total / 1e6:,.0f}m"}
    return res


def check(ticker: str, client: EdgarClient, ciks: dict[str, int], session: requests.Session) -> dict[str, Any]:
    cik = ciks[ticker]
    p_price = build_profile(client, ticker, cik, yfinance_close, as_of=date.today())
    p_float = build_profile(client, ticker, cik, no_prices, as_of=date.today())
    out: dict[str, Any] = {"ticker": ticker, "cik": cik, "name": p_price["name"], "status": p_price["status"],
                           "reason": p_price["reason"]}
    if not p_price["years"]:
        return out
    y = p_price["years"][-1]
    snap = p_price["snapshot"] or {}
    rp = snap.get("risk_profile") or {}
    a1, a2 = p_price["altman"] or {}, p_float["altman"] or {}
    out.update({
        "fiscal_year": y["fiscal_year"], "period_end": y["period_end"], "accession": y["accession"],
        "filing_url": y["filing_url"], "sources": y["sources"], "warnings": p_price["warnings"],
        "risk_profile": rp.get("label"), "overall": snap.get("overall"), "headline": snap.get("headline"),
        "financial": p_price["financial_company"], "reit": p_price.get("reit"),
        "altman_price": (a1.get("primary_model"), a1.get("primary_score"), a1.get("primary_zone"),
                         a1.get("market_equity_source")),
        "altman_float": (a2.get("primary_model"), a2.get("primary_score"), a2.get("primary_zone"),
                         a2.get("market_equity_source")),
        "metrics": {m["key"]: m["display"] for m in p_price["metrics"]},
    })
    try:
        # The 10-K may belong to a predecessor filer (zscreen/successors.py): use the filing's own CIK.
        m = re.search(r"/data/(\d+)/", y["filing_url"] or "")
        out["compare"] = compare(y["values"], statements(session, int(m.group(1)) if m else cik, y["accession"]))
    except Exception as e:  # noqa: BLE001 - report, don't stop the batch
        out["compare_error"] = f"{type(e).__name__}: {e}"
    return out


def fmt(v: float | None) -> str:
    return "-" if v is None else f"{v / 1e6:,.0f}m"


def report(r: dict[str, Any]) -> str:
    lines = [f"== {r['ticker']} {r.get('name', '')} FY{r.get('fiscal_year')} ({r.get('period_end')}) status={r['status']} {r.get('reason') or ''}"]
    if "compare" in r:
        for f in FIELDS:
            c = r["compare"][f]
            extra = c.get("line", "")
            src = r["sources"].get(f, "")
            lines.append(f"   {f:20} {fmt(c['ours']):>12}  {c['status']:10} {extra[:60]:60} [{src[:70]}]")
        if r["compare"]["debt_lines"]:
            lines.append("   debt lines: " + "; ".join(f"{lab[:50]}={fmt(v)}" for lab, v in r["compare"]["debt_lines"]))
    if "compare_error" in r:
        lines.append(f"   compare error: {r['compare_error']}")
    if r.get("years") is not None or "risk_profile" in r:
        lines.append(f"   profile: {r.get('risk_profile')} ({r.get('overall')}) | Z price {r.get('altman_price')} | Z float {r.get('altman_float')}")
        if r.get("warnings"):
            lines.append(f"   warnings: {r['warnings']}")
    return "\n".join(lines)


def main(tickers: list[str]) -> None:
    load_dotenv()
    client = EdgarClient()
    session = requests.Session()
    ciks = client.ticker_map()
    OUT.mkdir(parents=True, exist_ok=True)
    for t in tickers:
        t = t.upper()
        if t not in ciks:
            print(f"== {t}: not in SEC's ticker list")
            continue
        try:
            r = check(t, client, ciks, session)
        except Exception as e:  # noqa: BLE001
            print(f"== {t}: FAILED {type(e).__name__}: {e}")
            continue
        (OUT / f"{t}.json").write_text(json.dumps(r, indent=1, default=str))
        print(report(r), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
