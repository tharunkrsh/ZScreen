"""Write scores.csv and a Markdown report a reader can check line by line."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd


def _md_table(df: pd.DataFrame, floatfmt: str = "{:.2f}") -> str:
    if df.empty:
        return "_none_\n"

    def cell(v):
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return ""
        if isinstance(v, float):
            return floatfmt.format(v)
        return str(v).replace("|", "/")

    head = "| " + " | ".join(df.columns) + " |"
    sep = "|" + "|".join("---" for _ in df.columns) + "|"
    rows = ["| " + " | ".join(cell(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join([head, sep, *rows]) + "\n"


def write(
    rows: list[dict],
    out_dir: Path,
    as_of: date,
    excluded_by_sector: pd.DataFrame | None = None,
    sanity: pd.DataFrame | None = None,
) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    csv_path = out_dir / "scores.csv"
    df.to_csv(csv_path, index=False)

    scored = df[df["status"].isin(["scored", "partial"])] if not df.empty else df
    n, n_scored = len(df), len(scored)
    lines = [
        "# ZScreen report",
        "",
        f"As of {as_of.isoformat()}. Companies attempted: {n}. "
        f"Scored: {n_scored} ({(n_scored / n if n else 0):.1%} coverage).",
        "",
        "Primary model: original Altman Z for manufacturers (SIC 2000-3999) with a market value; "
        "Z'' for everyone else. Zones: Z safe > 2.99, distress < 1.81; Z'' safe > 2.60, distress < 1.10.",
        "",
    ]

    if n_scored:
        lines += ["## Zone counts by sector", ""]
        pivot = (
            scored.pivot_table(index="sector", columns="primary_zone", values="ticker", aggfunc="count", fill_value=0)
            .reindex(columns=["Safe", "Grey", "Distress"], fill_value=0)
            .reset_index()
        )
        lines += [_md_table(pivot, "{:.0f}"), ""]

        lines += ["## 20 weakest by primary score", ""]
        weak = scored.nsmallest(20, "primary_score")[
            ["ticker", "name", "sector", "primary_model", "primary_score", "primary_zone", "warnings"]
        ]
        lines += [_md_table(weak), ""]

    if sanity is not None:
        lines += ["## Sanity checks against known names", ""]
        hits = (sanity["result"] == "as expected").sum()
        lines += [f"{hits} of {len(sanity)} landed where expected.", "", _md_table(sanity), ""]

    not_scored = df[~df["status"].isin(["scored", "partial"])] if not df.empty else df
    lines += ["## Not scored, and why", ""]
    lines += [_md_table(not_scored[["ticker", "name", "reason"]] if len(not_scored) else not_scored), ""]

    if excluded_by_sector is not None and len(excluded_by_sector):
        lines += [
            f"## Out of scope by design ({len(excluded_by_sector)} companies)",
            "",
            "Financials and Real Estate are excluded: Altman Z is not designed for banks, insurers or REITs.",
            "",
        ]

    md_path = out_dir / "report.md"
    md_path.write_text("\n".join(lines))
    return csv_path, md_path
