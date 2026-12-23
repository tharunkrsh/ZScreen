"""Draft a credit commentary from a company profile.

Claude sees only the figures ZScreen computed (never raw filings or the web),
and is told to quote nothing else. Every number in the draft is then checked
against those figures, and the result says which, if any, it couldn't find.

Without an API key (or if the call fails) a rule-based note is built from the
verdicts instead, so the page always has something to show.

The key is read from ANTHROPIC_API_KEY (load .env before calling). It is
never logged or returned.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

DEFAULT_MODEL = "claude-opus-5-5"
PROMPT_VERSION = "1"
CACHE_DIR = Path("data/cache/commentary")
NO_KEY_NOTICE = (
    "No Anthropic API key found, so this is a rule-based summary. Add "
    "ANTHROPIC_API_KEY=... to the .env file in the project folder and restart "
    "`zscreen serve` for an AI-drafted note."
)
REVIEW_NOTE = "Drafted from the filing figures above. Review before use."


class Note(BaseModel):
    summary: str = Field(description="2-4 sentences: the overall credit view and why.")
    strengths: list[str] = Field(description="2-4 bullet points, each one sentence with its figure.")
    risks: list[str] = Field(description="2-4 bullet points, each one sentence with its figure.")
    trend: str = Field(description="2-3 sentences on how the credit profile has moved over the years shown.")
    questions: list[str] = Field(description="3-5 questions an analyst should ask management or check next.")


SYSTEM = """You are a senior corporate credit analyst writing the commentary section of an \
internal credit review for a bank's lending team.

You receive a JSON summary of one company that has already been computed from its SEC 10-K \
filings: credit ratios with ratings and trends, an Altman Z-score, a short multi-year history \
of key figures, and data-quality warnings.

Rules:
- Use only figures that appear in the JSON. Quote them as they appear there (for example \
"3.1x", "12.4%", "$1,250m"). Never compute new figures, estimate, or bring in outside facts, \
news or market data. Compare with peers only through the "sector" entries given (median and \
quartile in the named peer group), and name the peer group when you do.
- Plain, direct English for a busy credit officer. No hedging boilerplate, no marketing tone.
- Weigh what matters for a lender: ability to service and repay debt (leverage, coverage, \
cash flow), liquidity and refinancing risk, and the direction of travel.
- If the data has gaps or warnings (missing tags, negative equity from buybacks, a \
financial-company caveat), say how they limit the view.
- The ratings come from generic rules of thumb, not a rating agency. Do not give an agency-style \
rating, a probability of default, or any buy/sell/hold or lend/don't-lend recommendation.
- Questions should be specific to this company's figures, not generic."""


def _money_m(v: float | None) -> str | None:
    if v is None:
        return None
    return f"{'-' if v < 0 else ''}${abs(v) / 1e6:,.0f}m"


FIN_FIELDS = [
    ("sales", "Sales"), ("ebit", "EBIT"), ("ebitda", "EBITDA"), ("net_income", "Net income"),
    ("operating_cash_flow", "Operating cash flow"), ("capex", "Capex"), ("fcf", "Free cash flow"),
    ("total_debt", "Total debt"), ("cash", "Cash"), ("net_debt", "Net debt"),
    ("book_equity", "Book equity"), ("total_assets", "Total assets"),
    ("interest_expense", "Interest expense"),
]


def payload(profile: dict[str, Any], years: int = 5) -> dict[str, Any]:
    """The compact, pre-formatted view of a profile that Claude is given."""
    recent = profile["years"][-years:]
    fy = [str(y['fiscal_year']) for y in recent]
    if len(set(fy)) < len(fy):  # labels must be unique dict keys; fall back to year-end dates
        fy = [y["period_end"] for y in recent]
    financials = {}
    for key, label in FIN_FIELDS:
        row = {f: _money_m(y["values"].get(key)) for f, y in zip(fy, recent)}
        if any(v is not None for v in row.values()):
            financials[label] = row
    mets = []
    for m in profile["metrics"]:
        hist = {f: None for f in fy}
        for h, f in zip(m["history"][-years:], fy):
            if h["value"] is not None:
                hist[f] = f"{h['value'] * 100:.1f}%" if m["unit"] == "%" else f"{h['value']:.1f}x"
        mets.append({"metric": m["label"], "group": m["group"], "latest": m["display"],
                     "rating": m["rating"], "trend": m["trend"], "reading": m["reading"],
                     "by_year": hist, "sector": (m.get("sector") or {}).get("summary")})
    a = profile.get("altman")
    altman = None
    if a:
        altman = {"model": a["primary_model"], "score": f"{a['primary_score']:.2f}", "zone": a["primary_zone"],
                  "reading": a["reading"]}
    s = profile.get("snapshot") or {}
    return {
        "company": profile["name"],
        "ticker": profile["ticker"],
        "industry": profile.get("sic_description") or profile.get("sector") or "",
        "latest_fiscal_year_end": (profile.get("latest") or {}).get("period_end"),
        "financial_company_caveat": profile.get("caveat"),
        "overall_view": s.get("overall"),
        "headline": s.get("headline"),
        "group_ratings": s.get("group_ratings"),
        "altman": altman,
        "metrics": mets,
        "financials_usd_millions": financials,
        "data_warnings": profile.get("warnings", []),
        **({"one_off_items": o["headline"]} if (o := profile.get("one_offs")) else {}),
    }


# -- grounding check ------------------------------------------------------
# A figure: optional sign, optional $, number, optional unit.
_FIG = re.compile(
    r"(?<![\w.,])([-−–]\s?)?(\$)?(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s?(bn|m|x|%)?(?![\w])", re.I)
# "24 months", "3 years", "a 12-month view": spans of time, not figures from the filings
_DURATION = re.compile(r"\d+\s*(?:-\s*)?(?:month|year|day|week|quarter)s?\b", re.I)


def _figures(text: str) -> list[tuple[str, float, str, bool]]:
    """(as written, value, unit, explicitly negative) for each figure in the text."""
    out = []
    for m in _FIG.finditer(text):
        sign, dollar, num, unit = m.groups()
        unit = (unit or "").lower()
        if dollar and not unit:
            unit = "$"
        out.append((m.group(0).strip(), float(num.replace(",", "")), unit, bool(sign)))
    return out


def check_figures(note: Note, source: dict[str, Any]) -> dict[str, Any]:
    """Every figure in the draft should be one in the payload, with the same unit.

    Skipped: calendar years (four digits, no comma, no unit), durations
    ("24 months") and bare counts up to 10 with no unit ("three of five").
    A negative figure must be negative in the payload too; an unsigned one may
    describe a negative payload figure in words ("a loss of $40m").
    """
    known: dict[tuple[float, str], set[bool]] = {}
    for _, val, unit, neg in _figures(json.dumps(source, ensure_ascii=False)):
        known.setdefault((val, unit), set()).add(neg)
        known.setdefault((val, ""), set()).add(neg)
    text = " ".join([note.summary, note.trend, *note.strengths, *note.risks, *note.questions])
    text = _DURATION.sub(" ", text)
    checked, unmatched = 0, []
    for raw, val, unit, neg in _figures(text):
        digits = raw.lstrip("-−– $")
        if not unit and "," not in digits and "." not in digits and (val <= 10 or 1990 <= val <= 2100):
            continue
        checked += 1
        signs = known.get((val, unit))
        if signs is None or (neg and True not in signs):
            unmatched.append(raw)
    return {"checked": checked, "unmatched": sorted(set(unmatched))}


# -- rule-based fallback --------------------------------------------------
_QUESTIONS = {
    "Leverage": "What is the plan to bring leverage down, and what debt is due in the next two years?",
    "Coverage": "How would interest cover hold up if rates on floating or refinanced debt rose further?",
    "Liquidity": "What committed undrawn facilities are available, and how much headroom is there under covenants?",
    "Profitability": "What is driving the change in margins, and is it structural or cyclical?",
    "Cash flow": "How much of capex is discretionary, and what are the priorities for free cash flow?",
}


def rules_note(profile: dict[str, Any]) -> Note:
    s = profile.get("snapshot") or {}
    a = profile.get("altman")
    mets = profile.get("metrics", [])
    summary = s.get("headline") or "Not enough tagged data for a credit view."
    if a:
        summary += " " + a["reading"]
    if profile.get("caveat"):
        summary += " " + profile["caveat"]
    strong = [m["reading"] for m in mets if m["rating"] == "strong"][:3]
    weak = sorted((m for m in mets if m["rating"] == "weak"),
                  key=lambda m: m["trend"] != "deteriorating")
    risks = [m["reading"] for m in weak][:4]
    if not risks and s.get("overall") == "weak" and (rp := s.get("risk_profile")):
        # No single ratio is weak, so say what the overall view rests on instead of "nothing".
        shown = " and ".join(f"{b['label']} ({b['display']})" for b in rp["basis"])
        risks = [f"Financial risk is {rp['label'].lower()}, from {shown}."]
        risks += [a for a in rp["adjustments"]]
    imp = sum(m["trend"] == "improving" for m in mets)
    det = sum(m["trend"] == "deteriorating" for m in mets)
    if imp or det:
        trend = (f"Over the last three years {imp} of {len(mets)} metrics improved and {det} worsened. "
                 + ("The direction of travel is negative." if det > imp + 2 else
                    "The direction of travel is positive." if imp > det + 2 else "The picture is mixed."))
    else:
        trend = "Not enough history to judge the trend."
    groups = [g for g, r in (s.get("group_ratings") or {}).items() if r == "weak"]
    questions = [_QUESTIONS[g] for g in groups][:4] or [
        "What would change the current picture over the next two years?",
        "Are there off-balance-sheet obligations (leases, guarantees, pensions) not captured in these figures?",
    ]
    if profile.get("warnings"):
        questions.append("Can the flagged data-quality points be confirmed against the annual report itself?")
    return Note(summary=summary, strengths=strong or ["No metric rates as strong."],
                risks=risks or ["No metric rates as weak."], trend=trend, questions=questions)


# -- main entry -----------------------------------------------------------
def _cache_path(src: dict[str, Any], model: str) -> Path:
    h = hashlib.sha256(json.dumps([PROMPT_VERSION, model, SYSTEM, src], sort_keys=True).encode()).hexdigest()
    return CACHE_DIR / f"{h[:32]}.json"


def _result(note: Note, source: str, model: str | None, **extra: Any) -> dict[str, Any]:
    return {
        "source": source,
        "model": model,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "cached": False,
        **note.model_dump(),
        "notice": None,
        "error": None,
        "review_note": REVIEW_NOTE,
        "figure_check": None,
        **extra,
    }


def ai_available() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))


def model_name() -> str:
    return os.environ.get("ZSCREEN_MODEL", DEFAULT_MODEL)


def generate(profile: dict[str, Any], refresh: bool = False, client: Any = None,
             cache_dir: Path | None = None) -> dict[str, Any]:
    """Commentary for a profile: Claude if a key is set, else (or on failure) rule-based."""
    if client is None and not ai_available():
        return _result(rules_note(profile), "rules", None, notice=NO_KEY_NOTICE)

    model = model_name()
    src = payload(profile)
    path = _cache_path(src, model) if cache_dir is None else cache_dir / _cache_path(src, model).name
    if not refresh and path.exists():
        cached = json.loads(path.read_text())
        cached["cached"] = True
        return cached

    try:
        note, served_by = _ask_claude(src, model, client)
    except Exception as e:  # noqa: BLE001 - any failure falls back to the rule-based note
        return _result(rules_note(profile), "rules", None, error=_explain(e),
                       notice="The AI draft failed, so this is a rule-based summary.")
    out = _result(note, "claude", served_by, figure_check=check_figures(note, src))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(out, indent=1))
    os.replace(tmp, path)
    return out


class Refused(RuntimeError):
    pass


def _ask_claude(src: dict[str, Any], model: str, client: Any = None) -> tuple[Note, str]:
    """The note, and the model that actually wrote it (a refusal fallback may switch models)."""
    import anthropic

    client = client or anthropic.Anthropic(timeout=120.0)
    response = client.beta.messages.parse(
        model=model,
        max_tokens=16000,
        system=SYSTEM,
        output_config={"effort": "medium"},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{
            "role": "user",
            "content": "Write the credit commentary for this company.\n\n" + json.dumps(src, indent=1),
        }],
        output_format=Note,
    )
    if response.stop_reason == "refusal":
        raise Refused("the model declined to write this note")
    if response.stop_reason == "max_tokens" or response.parsed_output is None:
        raise RuntimeError("the response was cut off or could not be parsed")
    served_by = getattr(response, "model", None)
    return response.parsed_output, served_by if isinstance(served_by, str) else model


def _explain(e: Exception) -> str:
    try:
        import anthropic
    except ImportError:  # pragma: no cover
        return str(e)
    if isinstance(e, anthropic.AuthenticationError):
        return "The Anthropic API key was rejected. Check ANTHROPIC_API_KEY in .env."
    if isinstance(e, anthropic.PermissionDeniedError):
        return "The API key doesn't have access to this model."
    if isinstance(e, anthropic.RateLimitError):
        return "Rate limited by the Anthropic API. Try again in a minute."
    if isinstance(e, anthropic.BadRequestError):
        msg = getattr(e, "message", str(e))
        if "credit balance" in msg.lower():
            return "The Anthropic account has no API credits left. Add credits under Billing in the Claude Console."
        return f"The API rejected the request: {msg}"
    if isinstance(e, anthropic.APIStatusError):
        return f"Anthropic API error ({e.status_code}). Try again later."
    if isinstance(e, anthropic.APIConnectionError):
        return "Couldn't reach the Anthropic API. Check the internet connection."
    if isinstance(e, Refused):
        return "The model declined to write this note."
    return f"{type(e).__name__}: {e}"
