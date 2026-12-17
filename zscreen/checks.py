"""Data quality checks. They report problems; they never patch numbers."""

from __future__ import annotations

from .extract import Extraction

BALANCE_TOLERANCE = 0.01  # 1% of total assets


def run_checks(ex: Extraction) -> list[str]:
    """Return a list of failed-check messages (empty means clean)."""
    v = ex.values
    fails: list[str] = []

    ta = v.get("total_assets")
    if ta is not None and ta <= 0:
        fails.append("total assets not positive")
    if v.get("sales") is not None and v["sales"] <= 0:
        fails.append("sales not positive")
    if v.get("total_liabilities") is not None and v["total_liabilities"] <= 0:
        fails.append("total liabilities not positive")
    if ta and v.get("current_assets") is not None and v["current_assets"] > ta * (1 + BALANCE_TOLERANCE):
        fails.append("current assets exceed total assets")
    if (
        v.get("total_liabilities") is not None
        and v.get("current_liabilities") is not None
        and v["current_liabilities"] > v["total_liabilities"] * (1 + BALANCE_TOLERANCE)
    ):
        fails.append("current liabilities exceed total liabilities")

    # Accounting identity, only meaningful when liabilities were tagged directly
    # (the fallback derives liabilities from this identity, so it would always pass).
    derived = " - " in ex.sources.get("total_liabilities", "")
    if ta and not derived and "total_liabilities" in v and "book_equity" in v:
        gap = abs(ta - v["total_liabilities"] - v["book_equity"]) / ta
        if gap > BALANCE_TOLERANCE:
            # Non-controlling interests sit between liabilities and parent equity,
            # so a gap is a flag to look at, not proof of an error.
            fails.append(f"assets != liabilities + equity (gap {gap:.1%}; could be non-controlling interest)")
    return fails


def is_hard_fail(message: str) -> bool:
    """Failures that make the score meaningless (vs. warnings worth a look)."""
    return not message.startswith("assets != liabilities + equity")
