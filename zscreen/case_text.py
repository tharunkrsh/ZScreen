"""Small helpers shared by the practice cases and their model answers."""

from __future__ import annotations

from math import floor, log10


def m(v: float) -> str:
    """A money token, formatted in the reader's currency by the browser."""
    return f"{{m:{round(v)}}}"


def nice(v: float) -> float:
    """A round amount for a loan request: two significant figures (71.4m -> 71m, 1.27bn -> 1.3bn)."""
    step = 10 ** (floor(log10(abs(v))) - 1)
    return round(v / step) * step
