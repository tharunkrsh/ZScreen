"""Command line: zscreen serve | universe | run | company | sanity"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import click

from . import report, sanity, universe
from .edgar import EdgarClient
from .pipeline import score_company
from .prices import no_prices, yfinance_close

UNIVERSE_CSV = Path("data/universe.csv")
KNOWN_CSV = Path("data/known_names.csv")
OUT = Path("output")


def _date(_ctx, _param, value):
    return date.fromisoformat(value) if value else None


def _client(offline: bool) -> EdgarClient:
    return EdgarClient(offline=offline)


@click.group()
def main():
    """ZScreen: credit analysis from SEC EDGAR filings."""
    try:  # API key and SEC User-Agent can live in a .env file in the working folder
        from dotenv import load_dotenv

        load_dotenv(Path(".env"))
    except ImportError:  # pragma: no cover
        pass


@main.command("universe")
@click.option("--path", type=click.Path(path_type=Path), default=UNIVERSE_CSV, show_default=True)
def universe_cmd(path):
    """Snapshot today's S&P 500 constituents to CSV."""
    ua = os.environ.get("ZSCREEN_USER_AGENT", "ZScreen")
    df = universe.fetch_snapshot(path, ua)
    keep, drop = universe.screenable(df)
    click.echo(f"Saved {len(df)} companies to {path} ({len(keep)} in scope, {len(drop)} financials/real estate).")


@main.command()
@click.option("--as-of", callback=_date, help="Score with filings known on this date (YYYY-MM-DD).")
@click.option("--limit", type=int, help="Only the first N companies (for testing).")
@click.option("--no-prices", "no_prices_flag", is_flag=True,
              help="Skip yfinance; use 10-K public float for market value.")
@click.option("--offline", is_flag=True, help="Use cached EDGAR files only.")
@click.option("--with-sanity/--no-sanity", default=True, show_default=True)
def run(as_of, limit, no_prices_flag, offline, with_sanity):
    """Score the whole in-scope universe and write output/scores.csv + report.md."""
    as_of = as_of or date.today()
    keep, drop = universe.screenable(universe.load(UNIVERSE_CSV))
    if limit:
        keep = keep.head(limit)
    client = _client(offline)
    price_fn = no_prices if no_prices_flag else yfinance_close
    rows = []
    with click.progressbar(list(keep.itertuples(index=False)), label="Scoring") as bar:
        for c in bar:
            res = score_company(client, c.ticker, int(c.cik), price_fn, as_of=as_of, name=c.name, sector=c.sector)
            rows.append(res.row())
    sane = sanity.run(KNOWN_CSV, client, price_fn) if with_sanity and KNOWN_CSV.exists() else None
    csv_path, md_path = report.write(rows, OUT, as_of, drop, sane)
    n_ok = sum(r["status"] in ("scored", "partial") for r in rows)
    click.echo(f"Scored {n_ok}/{len(rows)}. Wrote {csv_path} and {md_path}.")


@main.command()
@click.argument("ticker")
@click.option("--cik", type=int, help="CIK, if the ticker isn't in SEC's current list (e.g. delisted).")
@click.option("--as-of", callback=_date)
@click.option("--no-prices", "no_prices_flag", is_flag=True)
@click.option("--offline", is_flag=True)
def company(ticker, cik, as_of, no_prices_flag, offline):
    """Show one company's inputs, ratios and scores, with the tags used."""
    client = _client(offline)
    ticker = ticker.upper()
    if cik is None:
        cik = client.ticker_map().get(ticker)
        if cik is None:
            raise click.ClickException(f"{ticker} not in SEC ticker list; pass --cik")
    res = score_company(client, ticker, cik, no_prices if no_prices_flag else yfinance_close, as_of=as_of)
    ex = res.extraction
    click.echo(f"{res.name} ({ticker}, CIK {cik}, SIC {res.sic})")
    if ex and ex.period_end:
        click.echo(f"Fiscal year end {ex.period_end}, 10-K filed {ex.filed}, accession {ex.accession}")
        for k, v in ex.values.items():
            click.echo(f"  {k:<20} {v:>20,.0f}   <- {ex.sources.get(k, '')}")
        if ex.shares_outstanding:
            click.echo(f"  {'shares outstanding':<20} {ex.shares_outstanding:>20,.0f}")
        if res.price is not None:
            click.echo(f"  {'price':<20} {res.price:>20,.2f}")
    if res.score:
        r, s = res.score.ratios, res.score
        click.echo(f"X1 {r.x1:.3f}  X2 {r.x2:.3f}  X3 {r.x3:.3f}  X4(mkt) "
                   f"{'' if r.x4_market is None else f'{r.x4_market:.3f}'}  X4(book) {r.x4_book:.3f}  X5 {r.x5:.3f}")
        if s.z is not None:
            click.echo(f"Z   = {s.z:.2f} ({s.z_zone.value})")
        click.echo(f"Z'' = {s.z2:.2f} ({s.z2_zone.value})")
        click.echo(f"Primary: {s.primary_model} -> {s.primary_zone.value}  [market value: {res.market_equity_source}]")
    if res.reason:
        click.echo(f"Status: {res.status} ({res.reason})")
    for w in res.warnings:
        click.echo(f"Warning: {w}")


@main.command()
@click.option("--demo", is_flag=True, help="Fictional demo companies; no network needed.")
@click.option("--offline", is_flag=True, help="Live mode, but use cached EDGAR files only.")
@click.option("--host", default="127.0.0.1", show_default=True)
@click.option("--port", type=int, default=8000, show_default=True)
@click.option("--no-browser", is_flag=True, help="Don't open a browser tab.")
def serve(demo, offline, host, port, no_browser):
    """Start the web app (http://127.0.0.1:8000)."""
    import threading
    import webbrowser

    import uvicorn

    from .api import create_app

    app = create_app(demo=demo, offline=offline)
    url = f"http://{host}:{port}"
    mode = "demo data (fictional companies)" if demo else ("cached SEC data only" if offline else "live SEC data")
    click.echo(f"ZScreen on {url}  [{mode}]  Ctrl+C to stop.")
    if not demo and "@" not in os.environ.get("ZSCREEN_USER_AGENT", ""):
        click.echo('Note: set ZSCREEN_USER_AGENT="ZScreen Your Name you@example.com" in .env to fetch from SEC.')
    if not no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host=host, port=port, log_level="warning")


@main.command("build-site")
@click.argument("out", type=click.Path(path_type=Path))
@click.option("--demo", is_flag=True, help="Build from the fictional demo companies (no SEC files needed).")
@click.option("--facts-zip", type=click.Path(exists=True, path_type=Path),
              help="SEC companyfacts.zip (bulk XBRL facts).")
@click.option("--submissions-zip", type=click.Path(exists=True, path_type=Path),
              help="SEC submissions.zip (company details, SIC).")
@click.option("--tickers-json", type=click.Path(exists=True, path_type=Path),
              help="SEC company_tickers.json (ticker list).")
@click.option("--web", "web_dir", type=click.Path(exists=True, file_okay=False, path_type=Path),
              help="Static frontend build to copy in (web/dist-static).")
@click.option("--limit", type=int, help="Only the first N companies (for testing).")
@click.option("--workers", type=int, default=None, help="Worker processes (default: CPUs - 1, max 8).")
def build_site_cmd(out, demo, facts_zip, submissions_zip, tickers_json, web_dir, limit, workers):
    """Build the static website (no server) into OUT."""
    from . import site

    if demo:
        client, rows, featured = site.demo_inputs()
        workers = 1
    else:
        if not (facts_zip and submissions_zip and tickers_json):
            raise click.UsageError("Live builds need --facts-zip, --submissions-zip and --tickers-json (or use --demo).")
        client = site.BulkClient(facts_zip, submissions_zip, tickers_json)
        rows = client.company_list()  # companies without XBRL facts are kept only if they file 20-F/40-F
        featured = site.live_featured(client, rows)
    if limit:
        keep = {r["cik"] for r in rows[:limit]}
        rows = [r for r in rows if r["cik"] in keep]
    workers = workers or site.default_workers()

    def progress(i, n):
        if i == n or i % 250 == 0:
            click.echo(f"  {i}/{n} companies", err=True)

    stats = site.build_site(out, client, rows, featured, demo=demo, web_dir=web_dir,
                            workers=workers, progress=progress)
    click.echo(f"Wrote {stats.written} company pages to {out} ({stats.not_covered} of them foreign filers "
               f"marked not covered; {stats.skipped} skipped, {len(stats.errors)} errors). "
               f"Sector comparison: {stats.compared} companies across {stats.sector_groups} peer groups.")
    for e in stats.errors[:20]:
        click.echo(f"  error: {e}", err=True)
    # A few damaged or odd filings are skipped; many errors mean a broken download or a bug, and
    # a half-built site must not be deployed.
    limit = max(5, len(rows) // 100)
    if len(stats.errors) > limit:
        raise click.ClickException(f"{len(stats.errors)} companies failed (limit {limit}): not deploying.")


@main.command("sanity")
@click.option("--no-prices", "no_prices_flag", is_flag=True)
@click.option("--offline", is_flag=True)
def sanity_cmd(no_prices_flag, offline):
    """Score data/known_names.csv and show hits and misses."""
    df = sanity.run(KNOWN_CSV, _client(offline), no_prices if no_prices_flag else yfinance_close)
    click.echo(df.to_string(index=False))
    click.echo(f"\n{(df['result'] == 'as expected').sum()} of {len(df)} as expected.")
