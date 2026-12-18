"""Commentary with a fake Anthropic client: no network, no key needed."""

from datetime import date
from types import SimpleNamespace

import pytest

from zscreen import commentary
from zscreen.commentary import Note, check_figures, generate, payload, rules_note
from zscreen.demo import DemoClient
from zscreen.pipeline import build_profile


@pytest.fixture(scope="module")
def prof():
    c = DemoClient()
    co = next(x for x in c.companies if x.ticker == "ZQRY")
    return build_profile(c, co.ticker, co.cik, c.price, as_of=date(2025, 6, 30), name=co.name, demo=True)


@pytest.fixture(autouse=True)
def no_real_key(monkeypatch, tmp_path):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    monkeypatch.setattr(commentary, "CACHE_DIR", tmp_path / "cache")


class FakeClaude:
    def __init__(self, note=None, stop_reason="end_turn", exc=None):
        self.calls = []
        self.note, self.stop_reason, self.exc = note, stop_reason, exc
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self._parse))

    def _parse(self, **kw):
        self.calls.append(kw)
        if self.exc:
            raise self.exc
        return SimpleNamespace(stop_reason=self.stop_reason, parsed_output=self.note)


def _good_note(prof):
    lev = next(m for m in prof["metrics"] if m["key"] == "debt_to_ebitda")["display"]
    return Note(summary=f"Leverage is high at {lev} EBITDA.", strengths=["Margins hold up."],
                risks=[f"Debt is {lev} EBITDA."], trend="Worsening for 3 years.",
                questions=["What is the refinancing plan?"])


def test_payload_is_compact_and_preformatted(prof):
    p = payload(prof)
    assert p["company"] == "Quarry Ridge Materials Co"
    assert len(next(iter(p["financials_usd_millions"].values()))) == 5
    assert all("by_year" in m and "latest" in m for m in p["metrics"])
    assert p["financials_usd_millions"]["Sales"]["FY2024"].startswith("$")


def test_no_key_gives_rules_note_with_notice(prof):
    out = generate(prof)
    assert out["source"] == "rules" and out["notice"] and "ANTHROPIC_API_KEY" in out["notice"]
    assert out["summary"].startswith(prof["snapshot"]["headline"])
    assert out["risks"] and out["questions"]


def test_claude_call_shape_and_grounding(prof):
    fake = FakeClaude(_good_note(prof))
    out = generate(prof, client=fake)
    assert out["source"] == "claude" and out["model"] == "claude-opus-5-5"
    kw = fake.calls[0]
    assert kw["output_format"] is Note
    assert kw["fallbacks"] == "default" and "server-side-fallback-2026-07-01" in kw["betas"]
    assert "Use only figures that appear in the JSON" in kw["system"]
    assert "Quarry Ridge" in kw["messages"][0]["content"]
    assert out["figure_check"]["checked"] >= 1 and out["figure_check"]["unmatched"] == []


def test_invented_figure_is_flagged(prof):
    note = _good_note(prof)
    note.risks.append("Debt will reach 9.7x next year.")
    assert check_figures(note, payload(prof))["unmatched"] == ["9.7x"]


def test_second_call_is_cached_and_refresh_bypasses(prof):
    fake = FakeClaude(_good_note(prof))
    generate(prof, client=fake)
    again = generate(prof, client=fake)
    assert again["cached"] is True and len(fake.calls) == 1
    generate(prof, client=fake, refresh=True)
    assert len(fake.calls) == 2


def test_refusal_falls_back_to_rules(prof):
    out = generate(prof, client=FakeClaude(None, stop_reason="refusal"))
    assert out["source"] == "rules" and "declined" in out["error"]


def test_api_error_falls_back_with_plain_message(prof):
    out = generate(prof, client=FakeClaude(exc=ConnectionError("boom")))
    assert out["source"] == "rules" and "ConnectionError" in out["error"]


def test_rules_note_for_financial_company():
    c = DemoClient()
    p = build_profile(c, "ZGVB", 9900008, c.price, as_of=date(2025, 6, 30), demo=True)
    note = rules_note(p)
    assert "financial company" in note.summary
