"""Company classification: what kind of company this is, from its SIC code.

One place decides whether a company is a financial company (not rated), a REIT (rated, with a
note), a manufacturer (original Altman Z), and which peer groups it is compared with.

Peer groups go from narrow to broad: the 4-digit SIC industry, the 2-digit major group, then the
SIC division. The peers module uses the narrowest one with enough companies. REITs only meet
other REITs.
"""

from __future__ import annotations

from dataclasses import dataclass

REIT_SIC = 6798
# Banks, lenders, brokers, insurers (6000-6499) and holding / investment offices (6700-6799),
# whose operating-company ratios don't apply. REITs (6798) are rated, with a note.
FINANCIAL_SIC = set(range(6000, 6500)) | (set(range(6700, 6800)) - {REIT_SIC})
FINANCIAL_SECTORS = {"Financials"}
MANUFACTURING_SIC = range(2000, 4000)

# SIC divisions: (first 2-digit group, last 2-digit group, name)
DIVISIONS = [
    (1, 9, "Agriculture, forestry and fishing"),
    (10, 14, "Mining"),
    (15, 17, "Construction"),
    (20, 39, "Manufacturing"),
    (40, 49, "Transportation, communications and utilities"),
    (50, 51, "Wholesale trade"),
    (52, 59, "Retail trade"),
    (60, 67, "Finance, insurance and real estate"),
    (70, 89, "Services"),
    (91, 99, "Public administration and other"),
]

MAJOR_GROUPS = {
    1: "Crop farming", 2: "Livestock farming", 7: "Agricultural services", 8: "Forestry",
    9: "Fishing, hunting and trapping", 10: "Metal mining", 12: "Coal mining",
    13: "Oil and gas extraction", 14: "Non-metal mining and quarrying", 15: "Building construction",
    16: "Heavy construction", 17: "Specialty construction contractors", 20: "Food products",
    21: "Tobacco products", 22: "Textile mills", 23: "Apparel", 24: "Lumber and wood products",
    25: "Furniture and fixtures", 26: "Paper products", 27: "Printing and publishing",
    28: "Chemicals and pharmaceuticals", 29: "Petroleum refining", 30: "Rubber and plastics",
    31: "Leather products", 32: "Stone, clay, glass and concrete", 33: "Primary metals",
    34: "Fabricated metal products", 35: "Industrial machinery and computer equipment",
    36: "Electronic and electrical equipment", 37: "Transportation equipment",
    38: "Instruments and medical devices", 39: "Miscellaneous manufacturing", 40: "Railroads",
    41: "Local and suburban transit", 42: "Trucking and warehousing", 43: "Postal services",
    44: "Water transportation", 45: "Air transportation", 46: "Pipelines (except natural gas)",
    47: "Transportation services", 48: "Communications", 49: "Electric, gas and sanitary services",
    50: "Wholesale: durable goods", 51: "Wholesale: nondurable goods",
    52: "Building materials and garden retail", 53: "General merchandise stores", 54: "Food stores",
    55: "Auto dealers and gas stations", 56: "Apparel stores", 57: "Home furnishings stores",
    58: "Restaurants and bars", 59: "Miscellaneous retail", 60: "Banks", 61: "Non-bank lenders",
    62: "Brokers and exchanges", 63: "Insurance carriers", 64: "Insurance agents", 65: "Real estate",
    67: "Holding and investment offices", 70: "Hotels and lodging", 72: "Personal services",
    73: "Business services and software", 75: "Auto repair and services", 76: "Repair services",
    78: "Motion pictures", 79: "Amusement and recreation", 80: "Health services",
    81: "Legal services", 82: "Education", 83: "Social services", 84: "Museums and galleries",
    86: "Membership organizations", 87: "Engineering, research and management services",
    88: "Private households", 89: "Other services", 99: "Non-classifiable",
}


@dataclass(frozen=True)
class PeerGroup:
    level: str  # "industry" (4-digit SIC), "major group" (2-digit), "division"
    code: str  # unique across levels, e.g. "sic4:2834", "sic2:28", "div:20"
    label: str


@dataclass(frozen=True)
class Classification:
    sic: int | None
    financial: bool
    reit: bool
    manufacturer: bool
    peer_groups: tuple[PeerGroup, ...]  # narrowest first; empty when not compared

    @property
    def rated(self) -> bool:
        """Operating-company credit ratios and ratings apply."""
        return not self.financial


def _division(group: int) -> tuple[int, str] | None:
    for lo, hi, name in DIVISIONS:
        if lo <= group <= hi:
            return lo, name
    return None


def classify(sic: int | None, sector: str = "", sic_description: str = "") -> Classification:
    """Classify a company from its SIC code, falling back to its sector name when there's no SIC."""
    if sic is None:
        financial = sector in FINANCIAL_SECTORS
        return Classification(None, financial, sector == "Real Estate", False, ())
    financial = sic in FINANCIAL_SIC
    reit = sic == REIT_SIC
    industry = PeerGroup("industry", f"sic4:{sic:04d}", sic_description or f"SIC {sic:04d}")
    if financial:
        groups: tuple[PeerGroup, ...] = ()
    elif reit:
        groups = (PeerGroup("industry", f"sic4:{sic:04d}", "Real estate investment trusts"),)
    else:
        major = sic // 100
        groups = (industry,)
        groups += (PeerGroup("major group", f"sic2:{major:02d}", MAJOR_GROUPS.get(major, f"SIC {major:02d}xx")),)
        div = _division(major)
        if div:
            groups += (PeerGroup("division", f"div:{div[0]:02d}", div[1]),)
    return Classification(sic, financial, reit, sic in MANUFACTURING_SIC, groups)


# The well-known companies the home page offers as starting points, in this order. Companies whose
# figures have a known gap (Ford's debt is tagged only by segment) are left out: they stay
# searchable, but a first visit should not open on an n/a.
FEATURED_LIVE = ["AAPL", "MSFT", "KO", "CCL", "BA", "INTC", "T", "NKE"]
