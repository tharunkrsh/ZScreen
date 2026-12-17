"""Share price on (or just before) a balance-sheet date, via yfinance.

Kept behind a small function so tests and offline runs can pass their own.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Callable

PriceFn = Callable[[str, date], "float | None"]


def yahoo_symbol(ticker: str) -> str:
    """Wikipedia/SEC style BRK.B -> Yahoo style BRK-B."""
    return ticker.replace(".", "-").upper()


def yfinance_close(ticker: str, on: date) -> float | None:
    """Last close on or before `on`, looking back up to 10 days for holidays."""
    try:
        import yfinance as yf
    except ImportError:  # pragma: no cover
        return None
    try:
        hist = yf.Ticker(yahoo_symbol(ticker)).history(
            start=on - timedelta(days=10), end=on + timedelta(days=1), auto_adjust=False
        )
    except Exception:
        return None
    if hist is None or hist.empty:
        return None
    close = float(hist["Close"].iloc[-1])
    try:
        splits = yf.Ticker(yahoo_symbol(ticker)).splits
    except Exception:
        splits = None
    return unadjust_for_splits(close, on, splits)


def unadjust_for_splits(close: float, on: date, splits) -> float:
    """Undo split adjustment for splits after `on`.

    yfinance's 'Close' is split-adjusted even with auto_adjust=False, but the
    share count comes from the 10-K cover as of that date. Multiply back by every
    split ratio after `on` so price and share count are on the same basis.
    """
    if splits is None or len(splits) == 0:
        return close
    factor = 1.0
    for when, ratio in splits.items():
        if when.date() > on and ratio:
            factor *= float(ratio)
    return close * factor


def no_prices(ticker: str, on: date) -> float | None:
    return None
