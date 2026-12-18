# Checks against real 10-K filings

Each company's latest-year figures in ZScreen are compared with the statements in its 10-K on
sec.gov: revenue, operating income, total assets, total debt, cash, interest expense and operating
cash flow. The risk profile and ratings are read for sense. Both market-value paths are checked:
the Yahoo price (local app) and the 10-K public float (public site).

Status: **first 30 checked (19 Dec 2026).** 28 pass (6 after fixes), 2 known issues listed in
[KNOWN_ISSUES.md](../KNOWN_ISSUES.md). Run the checker with `python scripts/verify_filings.py TICKER ...`.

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

Chosen after the first 30, weighted toward the sectors and tagging patterns that caused problems.
