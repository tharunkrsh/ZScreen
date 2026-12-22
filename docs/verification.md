# Checks against real filings (10-K, 20-F)

Each company's latest-year figures in ZScreen are compared with the statements in its 10-K on
sec.gov: revenue, operating income, total assets, total debt, cash, interest expense and operating
cash flow. The risk profile and ratings are read for sense. Both market-value paths are checked:
the Yahoo price (local app) and the 10-K public float (public site).

Status: **all 100 checked (18 Dec 2026).** 96 pass (16 after fixes) and 4 are known issues listed in
[KNOWN_ISSUES.md](../KNOWN_ISSUES.md) (Ford, Paccar, Deere, Realty Income); the limit was 10. Run the checker with `python scripts/verify_filings.py TICKER ...`.

Figures compared for each company: revenue, operating income (EBIT), total assets, cash,
operating cash flow, interest expense, total debt, current assets and liabilities, total
liabilities and equity. "Pass" means every figure matched a line in the 10-K statements or
the difference is explained in the notes. Overall view and Altman Z are as the public site
shows them (market value from 10-K public float).

## First 30

| # | Ticker | Year | Result | Overall view | Altman (site) | Notes |
|---|---|---|---|---|---|---|
| 1 | AAPL | FY2026 | Pass | Minimal | Z 10.01 Safe | No interest expense tagged: interest cover shows n/a |
| 2 | MSFT | FY2026 | Pass | Minimal | Z'' 4.59 Safe |  |
| 3 | WMT | FY2026 | Pass | Modest | Z'' 1.97 Grey | Total liabilities worked out (no total line in the filing) |
| 4 | XOM | FY2025 | Pass after fix | Minimal | Z 4.10 Safe | Ticker moved to a new holding company with no 10-K yet; reads Exxon Mobil Corp's 10-Ks with a note |
| 5 | F | FY2025 | Known issue | weak | Z 0.79 Distress | Debt is tagged only by segment (Ford Credit / company excl. Ford Credit): debt ratios n/a, page says why |
| 6 | GM | FY2025 | Pass after fix | Highly leveraged | Z 1.14 Distress | Debt from its all-in debt tag ($131.6bn vs $130.3bn on the balance sheet; the tag includes finance leases). Interest from cash interest paid |
| 7 | BA | FY2025 | Pass after fix | Highly leveraged | Z 1.49 Distress | Interest tagged as 'interest and debt expense' |
| 8 | CAT | FY2025 | Pass after fix | Significant | Z 3.59 Safe | Current long-term debt only in the maturity table ($7,120m = $35m + $7,085m on the balance sheet). Interest from cash interest paid |
| 9 | T | FY2025 | Pass | Aggressive | Z'' 0.88 Distress | Total liabilities worked out |
| 10 | VZ | FY2025 | Pass | Aggressive | Z'' 1.53 Grey | Total liabilities worked out |
| 11 | DAL | FY2025 | Pass | Aggressive | Z'' 0.03 Distress | Debt excludes finance leases ($0.8bn), as for every company |
| 12 | AAL | FY2025 | Pass | Highly leveraged | Z'' -1.56 Distress |  |
| 13 | CCL | FY2025 | Pass | Aggressive | Z'' 0.09 Distress | November year end |
| 14 | M | FY2025 | Pass | Intermediate | Z'' 3.15 Safe | 52/53-week year; interest only in the notes |
| 15 | KSS | FY2025 | Pass | Modest | Z'' 1.64 Grey | Debt excludes operating leases, so leverage reads low for a retailer |
| 16 | KO | FY2025 | Pass | Aggressive | Z 4.63 Safe |  |
| 17 | PG | FY2026 | Pass | Intermediate | Z 5.35 Safe | June year end |
| 18 | JNJ | FY2025 | Pass | Modest | Z 4.10 Safe | No operating-income line: EBIT from pre-tax income + interest |
| 19 | PFE | FY2025 | Pass | Aggressive | Z 1.95 Grey | EBIT from pre-tax income + interest |
| 20 | NKE | FY2026 | Pass | Intermediate | Z 3.99 Safe | May year end; EBIT from pre-tax income + interest |
| 21 | INTC | FY2025 | Pass | Significant | Z 1.42 Distress |  |
| 22 | NFLX | FY2025 | Pass | Minimal | Z'' 5.29 Safe |  |
| 23 | CHTR | FY2025 | Pass | Highly leveraged | Z'' 0.23 Distress |  |
| 24 | HCA | FY2025 | Pass | Aggressive | Z'' 0.87 Distress | Debt from its own combined debt tag, exact |
| 25 | MCD | FY2025 | Pass after fix | Aggressive | Z'' 5.20 Safe | Current maturities and commercial paper are classified inside long-term debt; were double counted ($1.5bn) |
| 26 | SBUX | FY2026 | Pass | Aggressive | Z'' -0.90 Distress | Negative equity |
| 27 | O | FY2025 | Known issue | Highly leveraged | n/a | REIT: rated with the REIT note. Debt from notes payable + secured debt + commercial paper ($25.6bn); term loans and revolver use company-specific tags, so about 11% low; page warns. No Altman (unclassified balance sheet) |
| 28 | JPM | FY2025 | Pass | Not rated | n/a | Bank: not rated, as designed |
| 29 | GOOGL | FY2025 | Pass | Minimal | Z'' 6.79 Safe | Several share classes; current debt sits inside accrued liabilities |
| 30 | NVDA | FY2026 | Pass | Minimal | Z 53.14 Safe | January year end |

### Fixes these checks led to
- Interest tagged as "interest and debt expense" is read (Boeing).
- Cash interest paid stands in, labelled, when no interest expense is tagged (Caterpillar, GM, Realty Income); EBIT from pre-tax income adds it back.
- The current portion of long-term debt comes from the maturity table when the balance sheet doesn't tag it (Caterpillar).
- All-in debt totals are read when the parts aren't tagged (GM, HCA).
- No double counting when short-term debt is classified inside long-term debt (McDonald's).
- Debt from separate instruments for companies without a long-term debt total (Realty Income).
- A company with no debt tag is never described as having no borrowings (Ford).
- A new holding company reads its predecessor's 10-Ks until it files its own (Exxon).

## Next 70

Weighted toward the patterns the first 30 exposed: manufacturers with finance arms, REITs,
utilities, airlines and cruise lines, retailers, telecoms, plus foreign filers, an insurer and a
business development company to test the "not covered" and "not rated" pages.

| Group | Companies | Result |
|---|---|---|
| Pass | HOG, CMCSA, LUV, JBLU, RCL, NCLH, TGT, COST, HD, LOW, BBY, GAP, DLTR, MGM, WBD, OXY, SLB, UNH, CVS, CI, ABBV, BMY, MRK, LLY, CZR, EQIX, SPG, PLD, VICI, META, ORCL, CSCO, DELL, HPQ, PEP, PM, MO, KHC, GIS, CL, GE, HON, MMM, LMT, RTX, UPS, FDX, DOW, URI, HTZ | Every figure matched, or the difference is explained (interest only in the notes; EBIT worked out where there is no operating-income line; REITs and Hertz have no Altman score because their balance sheets aren't split into current and non-current) |
| Pass after fix | CVX, DUK, NEE, SO, COP, IBM, TSLA, DIS, AMZN, TMUS, UAL, AMT, DG | See fixes below. Amazon, T-Mobile, American Tower and Dollar General were already right; the checker's word list or a duplicated breakdown hid the match. United and Tesla differ only by finance leases (excluded by design) |
| Not covered | TM, TSM, BABA | Foreign filers (20-F): searchable, open to "not covered yet" |
| Not rated | AIG, ARCC | Insurer and business development company: financial companies, no overall view |
| Known issue | DE, PCAR | Debt under company-specific or segment-only tags: debt ratios n/a with the reason (see KNOWN_ISSUES.md) |

### Fixes these checks led to
- Utilities' total revenue is read from their regulated-and-unregulated revenue tag (Duke, NextEra).
- Short-term debt moved into long-term debt because it will be refinanced is not counted twice (Chevron, $9.9bn).
- One balance-sheet line tagged twice is counted once (IBM, $6.4bn).
- A long-term debt tag that leaves out the current part is detected against the tagged total of debt instruments (Tesla).
- Negative interest expense is read as a cost (Disney).
- Debt pieced together from partial tags is dropped, with the reason, when interest implies a rate above 12% (Deere: $20.6bn found against $61.2bn on the balance sheet).

## Full build on real data (18 Dec 2026)

`zscreen build-site` on SEC's bulk files: 7,941 companies processed in about 4 minutes on 8
cores, 0 errors. 8,056 pages (5,020 US companies with full pages, 1,235 foreign filers marked not
covered, extra tickers for share classes), 8,085 files in all (Cloudflare's free limit is
20,000), 224 MB. Of the 4,019 non-financial companies, 2,399 have a risk profile; 1,614 have no
tagged debt figure, mostly small companies with no borrowings, and show the strong / adequate /
weak view instead. 1,001 financial companies are not rated.

## Foreign filers, 20-F and 40-F (22 Dec 2026)

Companies that file a 20-F (or a Canadian 40-F) are now read from the same SEC data: 580 tag
their accounts with US GAAP labels and 591 with IFRS labels. Figures stay in the currency each
company reports in (USD 861 pages, CAD 199, CNY 152, EUR 95, GBP 44, JPY 38, and others); nothing
is converted. Foreign filers get no market value, so their Altman score uses book equity (Z' or
Z''): a US-listed ADR can stand for several ordinary shares, and prices are in dollars when the
accounts may not be. Companies reporting in another currency are placed against their sector
peers but not counted as peers, because the peer revenue floor is in dollars.

Twelve companies were checked against the statements in their latest 20-F with
`scripts/verify_filings.py` (AstraZeneca, BP, Shell, GSK, Unilever, Diageo, Rio Tinto, SAP,
Toyota, Sony, Honda, TSMC). Revenue, operating profit, total assets, cash, operating cash flow,
current assets and liabilities, total liabilities and shareholders' equity match a statement line
or, where the label differs (turnover, sales revenues), the reported figure. Total debt matches
the borrowing lines on the balance sheet, leases excluded.

### Fixes these checks led to

- Debt is the balance-sheet borrowing lines (non-current plus current), not the company's own
  "Borrowings" total, which some tag as net debt (GSK) or with leases included (AstraZeneca).
  The total is used only when nothing else is tagged, with a note.
- One current figure tagged as both short-term borrowings and the current portion of long-term
  borrowings is counted once (Novo Nordisk). Sony shows the Borrowings total can't decide this:
  it covers long-term debt only.
- Interest is the total interest line, then finance costs. SAP's finance costs are nearly three
  times its interest (fair-value losses); TSMC's "interest on borrowings" leaves out its bonds.
- D&A is never taken from a figure that includes impairments; it is added up from depreciation
  and amortisation when no total is tagged (AstraZeneca).

### Known gaps

- 110 IFRS filers don't tag retained earnings (BP, Unilever, Novartis, TotalEnergies, Sanofi):
  no Altman score, with the reason shown. Their ratios and risk profile are unaffected.
- IFRS filers have no debt maturity table in the SEC data (the maturity analysis is tagged by
  dimension, which company facts don't carry).
- Carmakers with a finance arm (Toyota, Honda, as with Ford and GM) carry the finance arm's debt
  in total debt, so leverage reads high; rating agencies look at the industrial business alone.
- 102 foreign filers have no balance sheet in a form ZScreen can read and still open to "not
  covered".

## Depreciation and amortization in two parts (22 Dec 2026)

Many large US companies (Microsoft, AbbVie, Intel) tag depreciation and amortization of intangibles
separately, with no total, so EBITDA was missing for them.

- With both parts tagged, they are added up. Of 756 companies among the largest 3,000 that tag the
  total as well, EBITDA from the parts is within 5% for 85% and within 10% for 91%.
- With only depreciation tagged, it is used when intangibles are under 1% of assets (Alphabet,
  Tesla), with a note that EBITDA may be a little low. Of 109 such companies that also tag the
  total, 83% are within 10%, and most of the rest come out low. Otherwise it stays n/a (ITW).
- 739 companies gained EBITDA; no existing figure changed. 33 verdicts moved. The largest moves were
  companies with little or no operating profit that had shown as strong because debt / EBITDA was
  missing (XPeng, Elastic, AtriCure).
