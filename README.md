# ZScreen: Corporate Credit Screen

Scores the credit health of S&P 500 companies with the **Altman Z-score**, built directly from their annual reports (10-K filings) on SEC EDGAR. Each company gets a score, a zone (Safe / Grey / Distress), and a trail showing exactly which filing figures went into it.

> Status: work in progress. The maths, extraction logic and report are built and tested on sample data. Full-universe results will be added here after the first live run.

## Quick start

```bash
git clone https://github.com/tharunkrsh/zscreen && cd zscreen
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest                                      # all tests run offline

export ZSCREEN_USER_AGENT="ZScreen Your Name you@example.com"   # SEC requires a name + email
zscreen universe                            # snapshot S&P 500 constituents to data/universe.csv
zscreen company AAPL                        # one company, every input traced to its XBRL tag
zscreen run --limit 20                      # try a small batch first
zscreen run                                 # full universe -> output/scores.csv, output/report.md
zscreen sanity                              # known strong names and past bankruptcies
```

Score as at a past date (uses only filings published by then): `zscreen run --as-of 2019-12-31`.

## Method

**Original Z (1968)**, for public manufacturers:

Z = 1.2·X1 + 1.4·X2 + 3.3·X3 + 0.6·X4 + 1.0·X5

| | Ratio | Captures |
|---|---|---|
| X1 | Working capital / Total assets | Short-term liquidity |
| X2 | Retained earnings / Total assets | Accumulated profitability |
| X3 | EBIT / Total assets | Operating profitability |
| X4 | Market value of equity / Total liabilities | Market cushion before insolvency |
| X5 | Sales / Total assets | Asset efficiency |

Zones: Safe > 2.99, Grey 1.81–2.99, Distress < 1.81.

**Z'' (1995)**, for non-manufacturers: drops X5 (it varies too much by industry) and uses book equity in X4.

Z'' = 6.56·X1 + 3.26·X2 + 6.72·X3 + 1.05·X4(book)

Zones: Safe > 2.60, Grey 1.10–2.60, Distress < 1.10.

**Which one is primary:** SIC 2000–3999 (manufacturing) uses Z; everything else uses Z''. Both are always reported.

**Out of scope:** Financials and Real Estate. Altman Z isn't designed for banks, insurers or REITs.

## Data

| Need | Source |
|---|---|
| Constituents, GICS sector, CIK | Wikipedia S&P 500 table, snapshotted with its date |
| Financials | SEC EDGAR XBRL Company Facts API |
| SIC code | SEC EDGAR submissions API |
| Share price | yfinance (close on the fiscal year end) |

### Handling messy filings

- **Tag fallbacks.** Companies tag the same item differently. Each field has an ordered list of tags, and every score records the tag used. Examples: many companies don't tag total liabilities, so it's derived as `LiabilitiesAndStockholdersEquity − equity`; revenue may sit under any of four tags.
- **One fiscal year, point in time.** The latest 10-K filed on or before the as-of date sets the fiscal year end. Each figure is the latest value filed for that period by that date, so restatements are used once published but never before.
- **Full-year figures only.** EBIT and sales must cover 350–380 days (allowing for 52/53-week years). Quarterly figures inside a 10-K are ignored, and so are 10-Qs.
- **Market value.** Shares outstanding (10-K cover) × close on the fiscal year end. If there's no price, it falls back to the public float on the 10-K cover, and the report says so.
- **Checks, not patches.** Non-positive assets, sales or liabilities, or current items bigger than totals, exclude a company with the reason stated. A gap in assets = liabilities + equity is a warning, because non-controlling interests can cause it legitimately.

## Known limitations

- The coefficients were fitted on 1960s US manufacturers. Asset-light companies (software, services) distort X5 and often X2.
- Large buybacks can make retained earnings or book equity negative for healthy companies, which drags the score down. These are flagged in the report.
- Multi-class companies list one share count per class. They're summed and flagged for a manual check.
- The public float fallback leaves out affiliates' holdings and is measured mid-year.
- A Z-score is a distress signal. It is not a probability of default or a credit rating.

## Layout

```
zscreen/
  altman.py     formulas and zones (pure functions)
  edgar.py      SEC client: User-Agent, rate limit, disk cache
  extract.py    tag fallbacks, fiscal-year and point-in-time selection
  checks.py     data quality checks
  prices.py     share price on the balance sheet date
  pipeline.py   one company end to end
  universe.py   S&P 500 snapshot and sector filter
  sanity.py     known-names checks
  report.py     scores.csv and report.md
  cli.py        zscreen commands
data/known_names.csv   expected outcomes, written before running
tests/                 offline tests on hand-worked examples and sample filings
```

## Roadmap

- 5-year score history and a watchlist of the biggest decliners
- Ranking within GICS sector
- Stress test: EBIT −20%
- Wider back-test of past bankruptcies (hit rate and false alarms)
- FTSE 350 from Companies House filings
