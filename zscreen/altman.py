"""Altman Z-score formulas and distress zones.

Pure functions only: no I/O, no pandas. Every input is a plain float so the
maths can be tested against hand-worked examples.

References
----------
- Altman (1968), original Z for public manufacturers.
- Altman (1983), Z' for manufacturers without a market value: book equity in X4,
  re-estimated weights, sales/assets kept.
- Altman (1995 / 2000), Z'' for non-manufacturers, which drops sales/assets
  and uses book equity in X4.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .classify import MANUFACTURING_SIC  # noqa: F401  (SIC rules live in classify)


class Zone(str, Enum):
    SAFE = "Safe"
    GREY = "Grey"
    DISTRESS = "Distress"


# (distress_below, safe_above)
Z_CUTOFFS = (1.81, 2.99)
Z1_CUTOFFS = (1.23, 2.90)
Z2_CUTOFFS = (1.10, 2.60)
CUTOFFS = {"Z": Z_CUTOFFS, "Z'": Z1_CUTOFFS, "Z''": Z2_CUTOFFS}
# Which per-year score field holds each model's score.
SCORE_FIELD = {"Z": "z", "Z'": "z1", "Z''": "z2"}


@dataclass(frozen=True)
class Financials:
    """The figures the Altman formulas need, in one currency unit."""

    current_assets: float
    current_liabilities: float
    total_assets: float
    total_liabilities: float
    retained_earnings: float
    ebit: float
    sales: float
    book_equity: float
    market_equity: float | None = None  # None when no share price is available


@dataclass(frozen=True)
class Ratios:
    x1: float  # working capital / total assets
    x2: float  # retained earnings / total assets
    x3: float  # EBIT / total assets
    x4_market: float | None  # market equity / total liabilities
    x4_book: float  # book equity / total liabilities
    x5: float  # sales / total assets


def ratios(f: Financials) -> Ratios:
    if f.total_assets <= 0:
        raise ValueError("total_assets must be positive")
    if f.total_liabilities <= 0:
        raise ValueError("total_liabilities must be positive")
    ta, tl = f.total_assets, f.total_liabilities
    return Ratios(
        x1=(f.current_assets - f.current_liabilities) / ta,
        x2=f.retained_earnings / ta,
        x3=f.ebit / ta,
        x4_market=None if f.market_equity is None else f.market_equity / tl,
        x4_book=f.book_equity / tl,
        x5=f.sales / ta,
    )


def z_score(r: Ratios) -> float | None:
    """Original Altman Z (1968). Needs market equity, so None without a price."""
    if r.x4_market is None:
        return None
    return 1.2 * r.x1 + 1.4 * r.x2 + 3.3 * r.x3 + 0.6 * r.x4_market + 1.0 * r.x5


def z1_score(r: Ratios) -> float:
    """Altman Z' (1983) for manufacturers without a market value: book equity in X4."""
    return 0.717 * r.x1 + 0.847 * r.x2 + 3.107 * r.x3 + 0.420 * r.x4_book + 0.998 * r.x5


def z2_score(r: Ratios) -> float:
    """Altman Z'' for non-manufacturers: no sales/assets, book equity in X4."""
    return 6.56 * r.x1 + 3.26 * r.x2 + 6.72 * r.x3 + 1.05 * r.x4_book


def zone(score: float, cutoffs: tuple[float, float]) -> Zone:
    distress_below, safe_above = cutoffs
    if score < distress_below:
        return Zone.DISTRESS
    if score > safe_above:
        return Zone.SAFE
    return Zone.GREY


def is_manufacturer(sic: int | None) -> bool:
    return sic is not None and sic in MANUFACTURING_SIC


@dataclass(frozen=True)
class Score:
    ratios: Ratios
    z: float | None
    z_zone: Zone | None
    z2: float
    z2_zone: Zone
    primary_model: str  # "Z", "Z'" or "Z''"
    primary_score: float
    primary_zone: Zone
    z1: float | None = None
    z1_zone: Zone | None = None


def score(f: Financials, sic: int | None) -> Score:
    """Compute both models and pick the primary one by SIC code.

    Manufacturers use the original Z when a market value is available and Z' when not;
    everyone else uses Z''. Z' is only computed for manufacturers: its weights were
    estimated on manufacturing firms.
    """
    r = ratios(f)
    z = z_score(r)
    z2 = z2_score(r)
    z_z = None if z is None else zone(z, Z_CUTOFFS)
    z2_z = zone(z2, Z2_CUTOFFS)
    if is_manufacturer(sic):
        z1 = z1_score(r)
        z1_z = zone(z1, Z1_CUTOFFS)
        if z is not None:
            return Score(r, z, z_z, z2, z2_z, "Z", z, z_z, z1, z1_z)
        return Score(r, z, z_z, z2, z2_z, "Z'", z1, z1_z, z1, z1_z)
    return Score(r, z, z_z, z2, z2_z, "Z''", z2, z2_z)
