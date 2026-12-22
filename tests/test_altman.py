"""Altman formulas checked against examples worked out by hand.

Example A (healthy manufacturer), figures in $m:
  CA 500, CL 300, TA 1000, TL 400, RE 400, EBIT 150, Sales 1200,
  book equity 600, market equity 1600
  X1 = 200/1000 = 0.20      X2 = 400/1000 = 0.40   X3 = 150/1000 = 0.15
  X4m = 1600/400 = 4.00     X4b = 600/400 = 1.50   X5 = 1200/1000 = 1.20
  Z   = 1.2*0.20 + 1.4*0.40 + 3.3*0.15 + 0.6*4.00 + 1.0*1.20
      = 0.24 + 0.56 + 0.495 + 2.40 + 1.20 = 4.895   -> Safe
  Z'' = 6.56*0.20 + 3.26*0.40 + 6.72*0.15 + 1.05*1.50
      = 1.312 + 1.304 + 1.008 + 1.575 = 5.199       -> Safe
  Z'  = 0.717*0.20 + 0.847*0.40 + 3.107*0.15 + 0.420*1.50 + 0.998*1.20
      = 0.1434 + 0.3388 + 0.46605 + 0.63 + 1.1976 = 2.77585   -> Grey (1.23 to 2.90)

Example B (distressed), figures in $m:
  CA 200, CL 350, TA 1000, TL 950, RE -300, EBIT -20, Sales 600,
  book equity 50, market equity 100
  X1 = -0.15  X2 = -0.30  X3 = -0.02  X4m = 100/950  X4b = 50/950  X5 = 0.60
  Z   = -0.18 - 0.42 - 0.066 + 0.6*(100/950) + 0.60 = -0.002842...  -> Distress
  Z'' = -0.984 - 0.978 - 0.1344 + 1.05*(50/950) = -2.040136...    -> Distress
"""

import pytest

from zscreen.altman import (
    Financials,
    Zone,
    Z_CUTOFFS,
    Z2_CUTOFFS,
    ratios,
    score,
    z2_score,
    z_score,
    zone,
)

A = Financials(500, 300, 1000, 400, 400, 150, 1200, 600, 1600)
B = Financials(200, 350, 1000, 950, -300, -20, 600, 50, 100)


def test_ratios_example_a():
    r = ratios(A)
    assert (r.x1, r.x2, r.x3, r.x4_market, r.x4_book, r.x5) == pytest.approx(
        (0.20, 0.40, 0.15, 4.00, 1.50, 1.20)
    )


def test_z_example_a():
    assert z_score(ratios(A)) == pytest.approx(4.895)


def test_z2_example_a():
    assert z2_score(ratios(A)) == pytest.approx(5.199)


def test_z_example_b():
    expected = -0.18 - 0.42 - 0.066 + 0.6 * (100 / 950) + 0.60
    assert z_score(ratios(B)) == pytest.approx(expected)


def test_z2_example_b():
    expected = -0.984 - 0.978 - 0.1344 + 1.05 * (50 / 950)
    assert z2_score(ratios(B)) == pytest.approx(expected)


@pytest.mark.parametrize(
    "value, cutoffs, expected",
    [
        (1.80, Z_CUTOFFS, Zone.DISTRESS),
        (1.81, Z_CUTOFFS, Zone.GREY),
        (2.99, Z_CUTOFFS, Zone.GREY),
        (3.00, Z_CUTOFFS, Zone.SAFE),
        (1.09, Z2_CUTOFFS, Zone.DISTRESS),
        (1.10, Z2_CUTOFFS, Zone.GREY),
        (2.60, Z2_CUTOFFS, Zone.GREY),
        (2.61, Z2_CUTOFFS, Zone.SAFE),
    ],
)
def test_zone_boundaries(value, cutoffs, expected):
    assert zone(value, cutoffs) is expected


def test_manufacturer_uses_original_z():
    s = score(A, sic=3571)
    assert s.primary_model == "Z"
    assert s.primary_score == pytest.approx(4.895)
    assert s.primary_zone is Zone.SAFE


def test_non_manufacturer_uses_z2():
    s = score(A, sic=7372)
    assert s.primary_model == "Z''"
    assert s.primary_score == pytest.approx(5.199)


def test_manufacturer_without_price_uses_z_prime():
    no_price = Financials(500, 300, 1000, 400, 400, 150, 1200, 600, None)
    s = score(no_price, sic=3571)
    assert s.z is None and s.z_zone is None
    assert s.primary_model == "Z'"
    assert s.primary_score == pytest.approx(2.77585)
    assert s.primary_zone is Zone.GREY


def test_z_prime_only_for_manufacturers():
    assert score(A, sic=7372).z1 is None
    assert score(A, sic=3571).z1 == pytest.approx(2.77585)


def test_distressed_example_lands_in_distress():
    s = score(B, sic=3711)
    assert s.z_zone is Zone.DISTRESS and s.z2_zone is Zone.DISTRESS


def test_rejects_non_positive_assets():
    with pytest.raises(ValueError):
        ratios(Financials(1, 1, 0, 1, 0, 0, 0, 0))
