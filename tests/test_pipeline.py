from datetime import date

import pytest

from conftest import FakeClient, acme
from zscreen.pipeline import score_company
from zscreen.prices import no_prices


def price_16(ticker, on):
    return 16.0  # 100 shares x 16 = 1600 market equity, as in test_altman Example A


def test_end_to_end_matches_hand_worked_example():
    client = FakeClient({1234: acme()}, {1234: 3711})
    res = score_company(client, "ACME", 1234, price_16, as_of=date(2024, 6, 1))
    assert res.status == "scored"
    assert res.score.primary_model == "Z"
    assert res.score.z == pytest.approx(4.895)
    assert res.score.z2 == pytest.approx(5.199)
    assert res.market_equity_source.startswith("shares x close")


def test_falls_back_to_public_float_without_price():
    client = FakeClient({1234: acme()}, {1234: 3711})
    res = score_company(client, "ACME", 1234, no_prices, as_of=date(2024, 6, 1))
    assert res.status == "scored"
    assert res.market_equity_source.startswith("public float")
    assert "market value from public float" in res.warnings
    assert res.score.ratios.x4_market == pytest.approx(1400 / 400)


def test_non_manufacturer_primary_is_z2():
    client = FakeClient({1234: acme()}, {1234: 7372})
    res = score_company(client, "ACME", 1234, price_16, as_of=date(2024, 6, 1))
    assert res.score.primary_model == "Z''"


def test_unknown_cik_is_excluded_with_reason():
    res = score_company(FakeClient({}, {}), "NOPE", 999, price_16)
    assert res.status == "excluded" and res.reason.startswith("EDGAR")


def test_row_has_report_columns():
    client = FakeClient({1234: acme()}, {1234: 3711})
    row = score_company(client, "ACME", 1234, price_16, as_of=date(2024, 6, 1)).row()
    for col in ("ticker", "status", "x1", "z", "z2", "primary_zone", "tags_used", "period_end"):
        assert col in row
