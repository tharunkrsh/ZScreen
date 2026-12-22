"""Static site builder: demo build, and the bulk-archive client on a small fake archive."""

import json
import zipfile
from datetime import date

from click.testing import CliRunner

from zscreen import site
from zscreen.cli import main
from zscreen.demo import DemoClient


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_demo_build_writes_every_file(tmp_path):
    client, rows, featured = site.demo_inputs()
    stats = site.build_site(tmp_path, client, rows, featured, demo=True)
    data = tmp_path / "data"
    assert stats.written == 8 and not stats.errors
    search = _read(data / "search.json")["companies"]
    assert [s[0] for s in search] == sorted(s[0] for s in search)
    assert {s[0] for s in search} == {p.stem for p in (data / "company").iterdir()}
    meta = _read(data / "meta.json")
    assert meta["demo"] is True and meta["companies"] == 8
    assert len(_read(data / "featured.json")["companies"]) == 8
    screen = _read(data / "screen.json")
    assert any(r[screen["fields"].index("verdict")] for r in screen["rows"])
    assert len(screen["rows"]) == 8 and all(len(r) == len(screen["fields"]) for r in screen["rows"])
    cases_index = _read(data / "cases" / "index.json")
    assert len(cases_index["cases"]) == 10
    assert all((data / "cases" / f"{c['id']}.json").exists() for c in cases_index["cases"])


def test_static_profiles_use_public_float(tmp_path):
    client, rows, featured = site.demo_inputs()
    site.build_site(tmp_path, client, rows, featured, demo=True)
    p = _read(tmp_path / "data" / "company" / "ZHAL.json")
    assert p["altman"]["market_equity_source"].startswith("public float")
    assert p["years"][-1]["price"] is None and p["snapshot"]["risk_profile"]["label"]


def test_share_classes_get_own_files_and_bad_tickers_dropped(tmp_path):
    client, rows, featured = site.demo_inputs()
    zhal = next(r for r in rows if r["ticker"] == "ZHAL")
    rows += [{**zhal, "ticker": "ZHAL-B"}, {**zhal, "ticker": "../EVIL"}]
    site.build_site(tmp_path, client, rows, featured, demo=True)
    comp = tmp_path / "data" / "company"
    assert _read(comp / "ZHAL-B.json")["ticker"] == "ZHAL-B"
    assert not any("EVIL" in p.name for p in tmp_path.rglob("*"))


def test_web_dir_copied_and_required(tmp_path):
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("<html></html>")
    client, rows, featured = site.demo_inputs()
    site.build_site(tmp_path / "out", client, rows[:1], featured, demo=True, web_dir=web)
    assert (tmp_path / "out" / "index.html").exists()
    empty = tmp_path / "empty"
    empty.mkdir()
    try:
        site.build_site(tmp_path / "x", client, rows[:1], featured, demo=True, web_dir=empty)
    except FileNotFoundError as e:
        assert "build:static" in str(e)
    else:
        raise AssertionError("expected FileNotFoundError")


def _fake_bulk(tmp_path):
    demo = DemoClient()
    co = next(c for c in demo.companies if c.ticker == "ZQRY")
    facts, subs = tmp_path / "companyfacts.zip", tmp_path / "submissions.zip"
    with zipfile.ZipFile(facts, "w") as z:
        z.writestr(f"CIK{co.cik:010d}.json", json.dumps(demo.company_facts(co.cik)))
    with zipfile.ZipFile(subs, "w") as z:
        z.writestr(f"CIK{co.cik:010d}.json", json.dumps(demo.submissions(co.cik)))
    tickers = tmp_path / "company_tickers.json"
    tickers.write_text(json.dumps({
        "0": {"cik_str": co.cik, "ticker": "zqry", "title": co.name},
        "1": {"cik_str": 1234567, "ticker": "NOFX", "title": "No Facts Inc"},
    }))
    return facts, subs, tickers


def test_bulk_client_reads_archives(tmp_path):
    c = site.BulkClient(*_fake_bulk(tmp_path))
    rows = c.company_list()
    assert rows[0]["ticker"] == "ZQRY"
    assert c.has_facts(rows[0]["cik"]) and not c.has_facts(1234567)
    assert c.sic(rows[0]["cik"]) == 1400 and c.sic(1234567) is None


def test_cli_live_build_from_bulk_files(tmp_path):
    facts, subs, tickers = _fake_bulk(tmp_path)
    out = tmp_path / "site"
    res = CliRunner().invoke(main, ["build-site", str(out), "--facts-zip", str(facts), "--submissions-zip",
                                    str(subs), "--tickers-json", str(tickers), "--workers", "2"])
    assert res.exit_code == 0, res.output
    assert "Wrote 1 company pages" in res.output
    assert _read(out / "data" / "meta.json")["demo"] is False
    assert _read(out / "data" / "company" / "ZQRY.json")["name"]


def test_cli_live_build_needs_all_files(tmp_path):
    res = CliRunner().invoke(main, ["build-site", str(tmp_path / "s")])
    assert res.exit_code != 0 and "--facts-zip" in res.output


# --- foreign filers ---
from zscreen.pipeline import foreign_annual_form  # noqa: E402


def _sub(*forms):
    return {"filings": {"recent": {"form": list(forms)}}}


def test_foreign_annual_form():
    assert foreign_annual_form(_sub("6-K", "20-F", "20-F/A")) == "20-F"
    assert foreign_annual_form(_sub("40-F", "6-K")) == "40-F"
    assert foreign_annual_form(_sub("10-K", "20-F")) is None  # switched to 10-K: covered
    assert foreign_annual_form(_sub("10-Q", "8-K")) is None
    assert foreign_annual_form({}) is None


def test_foreign_filer_gets_searchable_not_covered_page(tmp_path):
    facts, subs, tickers = _fake_bulk(tmp_path)
    with zipfile.ZipFile(subs, "a") as z:
        z.writestr("CIK0001234567.json", json.dumps({"name": "No Facts Inc", **_sub("20-F", "6-K")}))
    out = tmp_path / "site"
    res = CliRunner().invoke(main, ["build-site", str(out), "--facts-zip", str(facts), "--submissions-zip",
                                    str(subs), "--tickers-json", str(tickers), "--workers", "1"])
    assert res.exit_code == 0, res.output
    assert "1 of them foreign filers" in res.output
    stub = _read(out / "data" / "company" / "NOFX.json")
    assert stub["status"] == "not_covered" and "20-F" in stub["reason"] and stub["years"] == []
    assert ["NOFX", "No Facts Inc", 1234567] in _read(out / "data" / "search.json")["companies"]


def _peers_client(n=12):
    from conftest import FakeClient, acme
    docs, sics = {}, {}
    for i in range(n):
        d = acme()
        for f in d["facts"]["us-gaap"]["AssetsCurrent"]["units"]["USD"]:
            f["val"] = 300 + 40 * i  # current ratio 1.0x .. 2.5x
        docs[100 + i], sics[100 + i] = d, 3571
    return FakeClient(docs, sics), [{"ticker": f"P{i}", "cik": 100 + i, "name": f"Peer {i}"} for i in range(n)]


def test_second_stage_writes_sector_stats_and_places_each_company(tmp_path, monkeypatch):
    monkeypatch.setattr(site.peers, "MIN_PEER_REVENUE", 0)  # the Acme test company is tiny
    client, rows = _peers_client()
    stats = site.build_site(tmp_path, client, rows, [], as_of=date(2024, 6, 1))
    assert stats.written == 12 and stats.compared == 12 and stats.sector_groups >= 1
    sectors = _read(tmp_path / "data" / "sectors.json")
    assert "sic4:3571" in sectors["groups"]
    best = _read(tmp_path / "data" / "company" / "P11.json")
    cr = next(m for m in best["metrics"] if m["key"] == "current_ratio")
    assert cr["sector"]["quartile_label"] == "top quartile" and cr["sector"]["n"] == 12
    worst = _read(tmp_path / "data" / "company" / "P0.json")
    cr0 = next(m for m in worst["metrics"] if m["key"] == "current_ratio")
    assert cr0["sector"]["quartile"] == 4


def test_too_few_peers_means_no_comparison(tmp_path, monkeypatch):
    monkeypatch.setattr(site.peers, "MIN_PEER_REVENUE", 0)
    client, rows = _peers_client(5)
    stats = site.build_site(tmp_path, client, rows, [], as_of=date(2024, 6, 1))
    assert stats.sector_groups == 0 and stats.compared == 0
    p = _read(tmp_path / "data" / "company" / "P0.json")
    assert all(m.get("sector") is None for m in p["metrics"])


def _corrupt(zip_path):
    """Flip bytes in the first entry's compressed data, as a bad download would."""
    with zipfile.ZipFile(zip_path) as z:
        info = z.infolist()[0]
    raw = bytearray(zip_path.read_bytes())
    start = info.header_offset + 30 + len(info.filename.encode()) + len(info.extra)
    for i in range(start + 5, start + 25):
        raw[i] ^= 0xFF
    zip_path.write_bytes(bytes(raw))


def test_damaged_zip_entry_skips_the_company_not_the_build(tmp_path):
    facts, subs, tickers = _fake_bulk(tmp_path)
    # Rewrite the facts archive deflated, then damage its one entry.
    data = zipfile.ZipFile(facts).read(zipfile.ZipFile(facts).namelist()[0])
    name = zipfile.ZipFile(facts).namelist()[0]
    with zipfile.ZipFile(facts, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(name, data)
    _corrupt(facts)
    c = site.BulkClient(facts, subs, tickers)
    stats = site.build_site(tmp_path / "out", c, c.company_list(), [])
    assert stats.written == 0 and len(stats.errors) == 1 and "damaged entry" in stats.errors[0]


def test_damaged_submissions_for_a_foreign_filer_is_reported_not_raised(tmp_path, monkeypatch):
    from zscreen.edgar import EdgarError
    facts, subs, tickers = _fake_bulk(tmp_path)
    c = site.BulkClient(facts, subs, tickers)

    def bad(cik):
        raise EdgarError(f"CIK {cik}: damaged entry in submissions.zip (Error -3)")

    monkeypatch.setattr(c, "submissions", bad)
    monkeypatch.setattr(site, "build_profile", lambda *a, **k: {"status": "not_covered", "years": [], "name": "X"})
    stats = site.build_site(tmp_path / "out", c, c.company_list(), [])
    assert stats.written == 0 and any("damaged entry" in e for e in stats.errors)


def test_bulk_client_opens_its_own_handle_in_each_process(tmp_path, monkeypatch):
    # Forked workers must not read through the parent's open zip handle (shared file position).
    c = site.BulkClient(*_fake_bulk(tmp_path))
    cik = c.company_list()[0]["cik"]
    c.submissions(cik)
    parent = dict(c._zips)
    monkeypatch.setattr(site.os, "getpid", lambda: -1)  # as if in a forked worker
    c.submissions(cik)
    assert len(c._zips) == len(parent) + 1
    assert all(k[1] == -1 for k in c._zips if k not in parent)
