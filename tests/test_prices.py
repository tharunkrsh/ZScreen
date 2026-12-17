from datetime import date

import pandas as pd

from zscreen.prices import unadjust_for_splits, yahoo_symbol


def _splits(*pairs):
    idx = pd.DatetimeIndex([pd.Timestamp(d, tz="America/New_York") for d, _ in pairs])
    return pd.Series([r for _, r in pairs], index=idx, dtype=float)


def test_close_restored_for_later_splits():
    # yfinance 'Close' is split-adjusted: AAPL's 2020-08-28 close shows as ~124.81,
    # but the real close was ~499.23 before the 4:1 split on 2020-08-31.
    splits = _splits(("2014-06-09", 7.0), ("2020-08-31", 4.0))
    assert unadjust_for_splits(124.8075, date(2020, 8, 28), splits) == 124.8075 * 4


def test_splits_on_or_before_the_date_are_ignored():
    splits = _splits(("2014-06-09", 7.0), ("2020-08-31", 4.0))
    assert unadjust_for_splits(130.0, date(2020, 8, 31), splits) == 130.0


def test_reverse_split_and_compounding():
    splits = _splits(("2021-01-04", 2.0), ("2022-01-03", 0.1))
    assert abs(unadjust_for_splits(50.0, date(2020, 12, 31), splits) - 10.0) < 1e-9


def test_no_split_history():
    assert unadjust_for_splits(42.0, date(2020, 1, 1), None) == 42.0
    assert unadjust_for_splits(42.0, date(2020, 1, 1), pd.Series(dtype=float)) == 42.0


def test_yahoo_symbol():
    assert yahoo_symbol("brk.b") == "BRK-B"
