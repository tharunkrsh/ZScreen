import pytest
from fastapi.testclient import TestClient

from conftest import FakeClient, acme
from zscreen import commentary
from zscreen.api import create_app


@pytest.fixture
def demo(monkeypatch, tmp_path):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    monkeypatch.setattr(commentary, "CACHE_DIR", tmp_path)
    return TestClient(create_app(demo=True))


def test_health(demo):
    h = demo.get("/api/health").json()
    assert h["mode"] == "demo" and h["ai"]["available"] is False


def test_search_ticker_prefix_then_name(demo):
    r = demo.get("/api/search", params={"q": "zh"}).json()["results"]
    assert r[0]["ticker"] == "ZHAL"
    r = demo.get("/api/search", params={"q": "bancorp"}).json()["results"]
    assert [x["ticker"] for x in r] == ["ZGVB"]
    assert demo.get("/api/search", params={"q": ""}).json() == {"results": []}


def test_featured_lists_demo_companies(demo):
    f = demo.get("/api/featured").json()["companies"]
    assert len(f) == 8 and all(c["story"] for c in f)


def test_company_profile(demo):
    r = demo.get("/api/company/zost", params={"as_of": "2025-06-30"})
    assert r.status_code == 200
    p = r.json()
    assert p["ticker"] == "ZOST" and p["altman"]["primary_zone"] == "Distress"


def test_point_in_time(demo):
    p = demo.get("/api/company/ZHAL", params={"as_of": "2019-06-30"}).json()
    assert p["latest"]["period_end"] == "2018-12-31" and len(p["years"]) == 4


def test_errors_have_code_and_message(demo):
    r = demo.get("/api/company/NOPE")
    assert r.status_code == 404 and r.json()["detail"]["code"] == "not_found"
    r = demo.get("/api/company/ZHAL", params={"as_of": "yesterday"})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "bad_date"
    r = demo.get("/api/company/ZHAL", params={"as_of": "2001-01-01"})
    assert r.status_code == 404
    assert demo.get("/api/nothing").status_code == 404


def test_commentary_without_key_is_rule_based(demo):
    r = demo.post("/api/company/ZQRY/commentary", json={})
    assert r.status_code == 200
    c = r.json()
    assert c["source"] == "rules" and c["summary"] and c["notice"]


def test_frontend_fallback_page(demo):
    r = demo.get("/company/ZHAL")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]


def test_live_mode_offline_error_is_explained(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    from zscreen.edgar import EdgarClient

    app = create_app(client=EdgarClient(cache_dir=tmp_path, offline=True), offline=True)
    r = TestClient(app).get("/api/company/AAPL", params={"cik": 320193})
    assert r.status_code == 503 and r.json()["detail"]["code"] == "offline_not_cached"


def test_live_mode_with_injected_client():
    app = create_app(client=FakeClient({1234: acme()}, {1234: 3711}), price_fn=lambda t, d: 16.0)
    r = TestClient(app).get("/api/company/ACME", params={"cik": 1234, "as_of": "2024-06-01"})
    assert r.status_code == 200 and r.json()["altman"]["primary_model"] == "Z"


def test_foreign_filer_is_not_covered(monkeypatch):
    from zscreen import api as api_mod

    class Foreign:
        user_agent = "Z z@example.com"

        def company_facts(self, cik):
            return {"entityName": "Abroad SA", "facts": {}}

        def sic(self, cik):
            return 3711

        def submissions(self, cik):
            return {"name": "Abroad SA", "filings": {"recent": {"form": ["20-F", "6-K"]}}}

        def company_list(self):
            return [{"ticker": "ABRD", "cik": 77, "name": "Abroad SA"}]

    from fastapi.testclient import TestClient

    app = api_mod.create_app(demo=False, client=Foreign(), price_fn=lambda t, d: None)
    r = TestClient(app).get("/api/company/ABRD")
    assert r.status_code == 404
    assert r.json()["detail"]["code"] == "not_covered" and "20-F" in r.json()["detail"]["message"]


def test_sector_comparison_on_latest_view_only():
    from datetime import date

    from zscreen import peers
    from zscreen.demo import DemoClient
    from zscreen.pipeline import build_profile

    dc = DemoClient()
    base = build_profile(dc, "ZQRY", 9900004, dc.price, as_of=date.today(), demo=True)
    # Make ZQRY's own peer group big enough by repeating its row with small differences.
    row = peers.peer_row(base)
    rows = [{**row, "goodness": {k: v + i * 0.01 for k, v in row["goodness"].items()}} for i in range(12)]
    stats = peers.build_stats(rows, date.fromisoformat(row["period_end"]))
    c = TestClient(create_app(demo=True))
    c.app.state.zs.sector_stats = stats
    latest = c.get("/api/company/ZQRY").json()
    assert any(m["sector"] for m in latest["metrics"])
    past = c.get("/api/company/ZQRY", params={"as_of": "2024-06-30"}).json()
    assert all(m["sector"] is None for m in past["metrics"])


def test_screen_lists_the_demo_companies(demo):
    s = demo.get("/api/screen").json()
    assert len(s["rows"]) == 8 and all(len(r) == len(s["fields"]) for r in s["rows"])


def test_practice_cases(demo):
    index = demo.get("/api/cases").json()
    assert len(index["cases"]) == 10 and "answer" not in index["cases"][0]
    case = demo.get(f"/api/cases/{index['cases'][0]['id']}").json()
    assert case["answer"]["call"] in {c["id"] for c in index["calls"]}
    assert set(case["profiles"]) == {"GBP", "USD"}
    r = demo.get("/api/cases/nope")
    assert r.status_code == 404 and r.json()["detail"]["code"] == "not_found"
