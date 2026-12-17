"""S&P 500 universe: snapshot the constituents list and filter it.

Source: the Wikipedia "List of S&P 500 companies" table, which includes the
GICS sector and CIK. Snapshot it to CSV with the date, so every run is
reproducible and the list can be checked.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

WIKI_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
EXCLUDED_SECTORS = {"Financials", "Real Estate"}
COLUMNS = ["ticker", "name", "sector", "sub_industry", "cik"]


def fetch_snapshot(path: Path, user_agent: str) -> pd.DataFrame:
    """Download the current constituents and save them with today's date."""
    import io

    import requests

    html = requests.get(WIKI_URL, headers={"User-Agent": user_agent}, timeout=30).text
    table = pd.read_html(io.StringIO(html), attrs={"id": "constituents"})[0]
    df = pd.DataFrame(
        {
            "ticker": table["Symbol"].astype(str).str.upper(),
            "name": table["Security"],
            "sector": table["GICS Sector"],
            "sub_industry": table["GICS Sub-Industry"],
            "cik": table["CIK"].astype(int),
        }
    )
    df["snapshot_date"] = date.today().isoformat()
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return df


def load(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    missing = set(COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f"{path} is missing columns: {sorted(missing)}")
    return df


def screenable(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split into (in scope, excluded) by GICS sector."""
    mask = df["sector"].isin(EXCLUDED_SECTORS)
    return df[~mask].reset_index(drop=True), df[mask].reset_index(drop=True)
