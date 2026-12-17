"""Builders for EDGAR companyfacts-shaped test documents.

The shape matches https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json:
facts -> taxonomy -> tag -> units -> unit -> [fact, ...]
"""

from __future__ import annotations

from typing import Any

import pytest


class FactsBuilder:
    def __init__(self, cik: int = 1, name: str = "Acme Corp") -> None:
        self.doc: dict[str, Any] = {"cik": cik, "entityName": name, "facts": {"us-gaap": {}, "dei": {}}}

    def add(self, tag, val, end, filed, form="10-K", accn="A", start=None, unit="USD", taxonomy="us-gaap"):
        fact = {"end": end, "val": val, "accn": accn, "form": form, "filed": filed}
        if start:
            fact["start"] = start
        units = self.doc["facts"][taxonomy].setdefault(tag, {"units": {}})["units"]
        units.setdefault(unit, []).append(fact)
        return self


def acme() -> dict[str, Any]:
    """Manufacturer with two 10-Ks and a 10-Q. FY2023 figures equal test_altman's Example A.

    Awkward cases built in:
    - no `Liabilities` tag (must fall back to L&SE - equity)
    - revenue under RevenueFromContractWithCustomerExcludingAssessedTax
    - FY2022 assets restated from 880 to 900 in the FY2023 10-K
    - a Q4 (90-day) revenue figure inside the FY2023 10-K, to be ignored
    - a 10-Q balance sheet, to be ignored
    """
    b = FactsBuilder(cik=1234, name="Acme Corp")
    fy23 = dict(filed="2024-02-20", accn="A2")
    fy22 = dict(filed="2023-02-21", accn="A1")
    # FY2023 10-K (current year + comparatives)
    b.add("Assets", 1000, "2023-12-31", **fy23).add("Assets", 900, "2022-12-31", **fy23)
    b.add("AssetsCurrent", 500, "2023-12-31", **fy23)
    b.add("LiabilitiesCurrent", 300, "2023-12-31", **fy23)
    b.add("LiabilitiesAndStockholdersEquity", 1000, "2023-12-31", **fy23)
    b.add("StockholdersEquity", 600, "2023-12-31", **fy23)
    b.add("RetainedEarningsAccumulatedDeficit", 400, "2023-12-31", **fy23)
    b.add("OperatingIncomeLoss", 150, "2023-12-31", start="2023-01-01", **fy23)
    rev = "RevenueFromContractWithCustomerExcludingAssessedTax"
    b.add(rev, 1200, "2023-12-31", start="2023-01-01", **fy23)
    b.add(rev, 330, "2023-12-31", start="2023-10-01", **fy23)  # Q4 only
    b.add(rev, 1000, "2022-12-31", start="2022-01-01", **fy23)
    b.add("EntityCommonStockSharesOutstanding", 100, "2024-02-10", unit="shares", taxonomy="dei", **fy23)
    b.add("EntityPublicFloat", 1400, "2023-06-30", taxonomy="dei", **fy23)
    # FY2022 10-K
    b.add("Assets", 880, "2022-12-31", **fy22).add("Assets", 800, "2021-12-31", **fy22)
    b.add("AssetsCurrent", 420, "2022-12-31", **fy22)
    b.add("LiabilitiesCurrent", 280, "2022-12-31", **fy22)
    b.add("Liabilities", 380, "2022-12-31", **fy22)
    b.add("StockholdersEquity", 500, "2022-12-31", **fy22)
    b.add("RetainedEarningsAccumulatedDeficit", 320, "2022-12-31", **fy22)
    b.add("OperatingIncomeLoss", 120, "2022-12-31", start="2022-01-01", **fy22)
    b.add(rev, 1000, "2022-12-31", start="2022-01-01", **fy22)
    b.add("EntityCommonStockSharesOutstanding", 98, "2023-02-10", unit="shares", taxonomy="dei", **fy22)
    # 10-Q, must never be used
    b.add("Assets", 950, "2023-03-31", form="10-Q", filed="2023-05-05", accn="Q1")
    return b.doc


@pytest.fixture
def acme_doc():
    return acme()


class FakeClient:
    """Stands in for EdgarClient with in-memory documents."""

    def __init__(self, docs: dict[int, dict], sics: dict[int, int | None]):
        self.docs, self.sics = docs, sics

    def company_facts(self, cik):
        from zscreen.edgar import EdgarError

        if cik not in self.docs:
            raise EdgarError(f"404 Not Found: CIK {cik}")
        return self.docs[cik]

    def sic(self, cik):
        return self.sics.get(cik)
