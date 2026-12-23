# ZScreen

**Credit walkthroughs and timed practice cases for credit and finance interviews, completely free.**

Built for credit analyst, rating agency and leveraged finance interviews. Live at **https://zscreen-credit.pages.dev**.

<img src="docs/img/gsk-summary.png" width="375" alt="ZScreen on a phone: GSK plc's summary card. An adequate credit profile: moderate debt, interest cover of 11.3 times, tight liquidity at 0.8 times, and a mixed direction, with a chart of liquidity from 2018 to 2025.">

**The problem.** The standard credit interview question is "walk me through this company: would you lend to it?", often as a timed case study. Candidates prepare with spreadsheets built by hand from annual reports, or with terminals that cost about $32,000 a year. Neither explains, in plain words, what each number means.

**Who it's for.** Candidates for credit analyst, rating agency and leveraged finance roles, in the UK and the US.

**What it does.** Two modes:

- **Company walkthroughs.** Pick any company that files annual reports with the SEC: US companies, and UK, European and Asian companies listed in the US (20-F and 40-F filers, in their own currency). The top of the page gives a verdict in seconds: one sentence, then debt, interest cover, liquidity and direction, each with the figure behind it. If a large write-down or sale gain moved the year's profit, a table shows profit, interest cover and debt with and without it. A downside table shows what happens if operating profit falls 10, 20 or 30%. Below sit 14 credit ratios against sector peers, the Altman bankruptcy-risk score, debt falling due by year, and talking points. Every number traces back to the line in the filing it came from.
- **Practice cases.** Ten made-up companies, each a different credit story (such as a buyout-loaded retailer, a refinancing wall, profit flattered by a one-off gain, and a takeover paid for with debt), with UK or US accounts and a 45-minute timer. You make a lending call and tick the risks you see; the reveal grades both and shows the twist, the full analysis and a one-page model credit memo beside your own notes.

**What was built.** A Python pipeline reads SEC's bulk XBRL filings (over 10 GB, US GAAP and IFRS) every night, extracts and checks each company's figures, and publishes a static React site to Cloudflare Pages: no servers, no running cost, no sign-up.

**The numbers.** 7,950 companies covered, across 115 peer groups, rebuilt nightly with 0 errors. Checked against the annual reports of 112 real companies ([docs/verification.md](docs/verification.md)): of 100 10-Ks, 96 match and 4 are [known issues](KNOWN_ISSUES.md) shown with a warning on their pages; 12 20-F filers were checked against their statements.

<!-- What I learned from users: to add after the outreach conversations (docs/outreach.md). -->

## Quick start

```bash
git clone https://github.com/tharunkrsh/zscreen && cd zscreen
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
cd web && npm install && npm run build && cd ..         # builds the web app into zscreen/static

zscreen serve --demo        # fictional companies, no network or keys needed
```

Open http://127.0.0.1:8000 (it opens by itself).

For real companies, copy `.env.example` to `.env` and fill it in:

```
ZSCREEN_USER_AGENT="ZScreen Your Name you@example.com"   # SEC requires a name and email
ANTHROPIC_API_KEY=sk-ant-...                             # optional: AI commentary
```

then run `zscreen serve`. Any company that files 10-K, 20-F or 40-F annual reports with the SEC works, by ticker. `zscreen serve --demo` also serves the practice cases at `/practice`.

## What you see

| Section | What it tells you |
|---|---|
| Credit snapshot | Financial risk profile on a six-level scale (minimal to highly leveraged), a one-line headline, the three points that matter most, and the Altman zone |
| Interview talking points | Points for and against lending, the trend and questions to ask management, from the ratings (no AI, never a verdict). Copy as text |
| Commentary | Local app only: a Claude-drafted credit note: summary, strengths, risks, trend, questions for management. Claude only sees the computed figures, and every figure it quotes is checked against them |
| Leverage | Debt / EBITDA, net debt / EBITDA, debt / capital |
| Coverage | EBITDA / interest, EBIT / interest |
| Liquidity | Current ratio, quick ratio, cash / short-term debt |
| Profitability | EBITDA margin, operating margin, return on assets, revenue growth |
| Cash flow | FCF / debt, FCF margin |
| Altman Z | Z, Z' or Z'' over 10 years against the zone bands, and what each ratio contributes |
| Financials | 10 years of the underlying figures; hover any cell for its XBRL tag |

Click any metric for its formula, inputs, source tags, thresholds and 10-year chart. Pick an "as of" date to see the company as it looked then, using only filings published by that date. The page prints as a clean summary.

**How the ratings work.** Each metric is rated strong / adequate / weak against fixed rules of thumb for a non-financial company (for example Debt / EBITDA: strong at or below 2.0x, weak above 4.0x). The overall view is a **financial risk profile** on a six-level scale modelled on the leverage tables rating agencies publish: debt / EBITDA and operating cash flow / debt each place the company on the scale, the profile is their average rounded to the weaker level, it moves one level weaker for thin interest cover or tight liquidity, operating profit below the interest bill means no better than intermediate, and an Altman Distress zone means no better than aggressive. It covers financial risk only: business risk (industry, market position, scale) is left to the analyst, and it is not a credit rating. Banks and insurers get a caveat and no overall view, because these ratios aren't built for them. REITs are rated, with a note to compare them with other REITs.

## Hosted version (static site)

The public version has no server. A nightly GitHub Actions job (`.github/workflows/site.yml`) downloads SEC's bulk archives, works out every company's profile with the same code, and deploys the result to Cloudflare Pages as plain files:

```bash
cd web && npm run build:static && cd ..
zscreen build-site site --demo --web web/dist-static          # demo companies, no network
zscreen build-site site --facts-zip companyfacts.zip \
    --submissions-zip submissions.zip --tickers-json company_tickers.json --web web/dist-static
```

Differences from the local app: figures refresh daily, there is no "as of" date picker, AI commentary is off (a waitlist link shows instead when `VITE_WAITLIST_URL` is set), foreign filers (Form 20-F or 40-F) whose annual figures aren't tagged in the SEC data open to a "not covered" page, and market value for Altman X4 comes from the public float on the 10-K cover rather than a share price, because no free price feed allows redistribution. Public float leaves out shares held by insiders and is measured mid-year, so X4 reads slightly low; the page says so.

## Command line

```bash
zscreen serve [--demo] [--offline] [--port 8000]   # web app
zscreen build-site OUT [--demo]                    # static website (see above)
zscreen company AAPL                               # one company in the terminal, every input traced to its tag
zscreen universe                                   # snapshot S&P 500 constituents to data/universe.csv
zscreen run [--limit 20] [--as-of 2019-12-31]      # score the S&P 500 -> output/scores.csv, output/report.md
zscreen sanity                                     # known strong names and past bankruptcies
```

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

**Z'' (1995)**, for non-manufacturers: drops X5 and uses book equity in X4.
Z'' = 6.56·X1 + 3.26·X2 + 6.72·X3 + 1.05·X4(book). Zones: Safe > 2.60, Grey 1.10–2.60, Distress < 1.10.

**Z' (1983)**, for manufacturers without a market value (including foreign filers, whose US-listed shares can stand for several ordinary shares): the original formula refitted with book equity in X4.
Z' = 0.717·X1 + 0.847·X2 + 3.107·X3 + 0.420·X4(book) + 0.998·X5. Zones: Safe > 2.90, Grey 1.23–2.90, Distress < 1.23. Shown for reference; it doesn't move the risk profile.

SIC 2000–3999 with a market value uses Z, without one Z'; everything else uses Z''.

## Data

| Need | Source |
|---|---|
| Financials | SEC EDGAR XBRL Company Facts (US GAAP and IFRS) |
| SIC code, company name | SEC EDGAR submissions API |
| Ticker → CIK | SEC company tickers list |
| Share price | yfinance (close on the fiscal year end), local app only; the hosted site uses 10-K public float |
| S&P 500 constituents, GICS sector | Wikipedia, snapshotted with its date |

### Handling messy filings

- **Tag fallbacks.** Each field has an ordered list of XBRL tags, and the tag used is recorded. Total liabilities falls back to `LiabilitiesAndStockholdersEquity − equity`; EBIT to pre-tax income + interest; debt is assembled from current and non-current parts, or from `LongTermDebt` + short-term borrowings.
- **Point in time.** Each fiscal year uses the latest value filed for it on or before the as-of date, so restatements are used once published but never before.
- **Full-year figures only.** Flow items must cover 350–380 days (52/53-week years allowed). Quarterly figures inside a 10-K and all 10-Qs are ignored.
- **Market value.** Cover-page shares × close on the fiscal year end, split-adjustment undone; falls back to the 10-K public float with a warning.
- **Checks, not patches.** Impossible figures exclude the Altman score with the reason stated; a balance-sheet gap is a warning. Missing optional tags show the metric as n/a with the reason, never a guess.

## Known limitations

- Altman's coefficients were fitted on 1960s US manufacturers; asset-light companies distort X5 and often X2.
- Buybacks can make book equity negative for healthy companies, which distorts debt / capital and Z''. These are flagged.
- Operating leases are not counted as debt.
- EBITDA needs D&A. With no total tagged, depreciation and amortization of intangibles are added up; depreciation alone is used only when intangibles are under 1% of assets. Otherwise EBITDA-based ratios show n/a.
- Multi-class share counts are summed and flagged; the public-float fallback excludes affiliates and is measured mid-year.
- Ratings and Z-scores are screening signals, not credit ratings or default probabilities. The AI commentary is a draft for an analyst to review.

## Layout

```
zscreen/
  extract.py     XBRL tag fallbacks, 10-year history, point-in-time selection
  metrics.py     the 14 credit ratios (pure functions)
  oneoffs.py     large write-downs and sale gains inside operating profit
  verdicts.py    ratings, trends, plain-English readings, overall snapshot
  altman.py      Altman formulas and zones (pure functions)
  checks.py      data-quality checks
  pipeline.py    one company end to end; build_profile() feeds the web app
  commentary.py  Claude commentary, figure check, rule-based fallback
  api.py         FastAPI app serving /api/* and the built frontend
  demo.py        fictional demo companies (and the FactsBuilder used by tests)
  edgar.py       SEC client: User-Agent, rate limit, disk cache
  prices.py      share price on the balance sheet date
  universe.py, sanity.py, report.py, cli.py
web/             React + TypeScript frontend (Vite, Tailwind, Recharts)
tests/           offline tests: hand-worked examples, sample filings, API, mocked Claude
```

## Development

```bash
pytest                                   # all offline
zscreen serve --demo --no-browser        # API on :8000
cd web && npm run dev                    # frontend with hot reload on :5173, proxied to the API
```
