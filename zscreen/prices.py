"""Share price on (or just before) a balance-sheet date, via yfinance.

Kept behind a small function so tests and offline runs can pass their own.
"""

from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache
from typing import Callable

# price_fn(ticker, on) -> close on `on`. A price function may also accept
# basis=<date>: the date the share count is measured at, so the price is put on
# the same split basis as the shares (see pipeline.score_extraction).
PriceFn = Callable[..., "float | None"]


def yahoo_symbol(ticker: str) -> str:
    """Wikipedia/SEC style BRK.B -> Yahoo style BRK-B."""
    return ticker.replace(".", "-").upper()


@lru_cache(maxsize=256)
def _history(symbol: str):
    """Full daily history and split record for one symbol, fetched once per process.

    A 10-year company profile needs ten year-end prices; one download beats ten.
    Raises on a failed download, so failures are not cached and a later call retries.
    """
    import yfinance as yf

    t = yf.Ticker(symbol)
    hist = t.history(period="max", auto_adjust=False)
    try:
        splits = t.splits
    except Exception:
        splits = None
    return hist, splits


def yfinance_close(ticker: str, on: date, basis: date | None = None) -> float | None:
    """Last close on or before `on` (looking back up to 10 days for holidays),
    on the share basis of `basis` (default: `on`)."""
    try:
        hist, splits = _history(yahoo_symbol(ticker))
    except Exception:
        return None
    if hist is None or hist.empty:
        return None
    window = [(ts, c) for ts, c in hist["Close"].items()
              if on - timedelta(days=10) <= ts.date() <= on and c == c]
    if not window:
        return None
    close = float(window[-1][1])
    return unadjust_for_splits(close, basis or on, splits)


def unadjust_for_splits(close: float, on: date, splits) -> float:
    """Undo split adjustment for splits after `on`.

    yfinance's 'Close' is split-adjusted even with auto_adjust=False. `on` is the
    date the share count is measured at (the 10-K cover date, which can be weeks
    after the year end): multiply back by every split after it so price and share
    count are on the same basis.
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
