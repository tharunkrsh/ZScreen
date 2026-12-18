# Checks against real 10-K filings

Each company's latest-year figures in ZScreen are compared with the statements in its 10-K on
sec.gov: revenue, operating income, total assets, total debt, cash, interest expense and operating
cash flow. The risk profile and ratings are read for sense. Both market-value paths are checked:
the Yahoo price (local app) and the 10-K public float (public site).

Status: **not started.** Needs `ZSCREEN_USER_AGENT` in `.env` to download from SEC.

## First 30 (site goes live when these pass)

| # | Ticker | Why it's in the set | Result | Fix |
|---|---|---|---|---|
| 1 | AAPL | Large cap; buybacks push retained earnings down | | |
| 2 | MSFT | Large cap, net cash | | |
| 3 | WMT | Retailer, 52/53-week year, leases | | |
| 4 | XOM | Energy major, cyclical | | |
| 5 | F | Manufacturer with a captive finance arm (debt reads very high) | | |
| 6 | GM | Same captive-finance question as Ford | | |
| 7 | BA | Negative equity, heavy debt, losses | | |
| 8 | CAT | Manufacturer with a finance arm | | |
| 9 | T | Telecom, heavy debt | | |
| 10 | VZ | Telecom, heavy debt | | |
| 11 | DAL | Airline, leases and cyclical losses | | |
| 12 | AAL | Airline, highly leveraged | | |
| 13 | CCL | Cruise line, November year end, stressed through 2020-23 | | |
| 14 | M | Department store, 52/53-week year | | |
| 15 | KSS | Department store, stressed | | |
| 16 | KO | Steady but leveraged consumer name | | |
| 17 | PG | Consumer staples, June year end | | |
| 18 | JNJ | Pharma, litigation provisions | | |
| 19 | PFE | Pharma, debt-funded acquisitions | | |
| 20 | NKE | May year end | | |
| 21 | INTC | Former strong credit under pressure | | |
| 22 | NFLX | Asset-light media with content spending | | |
| 23 | CHTR | Cable, highly leveraged | | |
| 24 | HCA | Hospitals, negative equity, leveraged buyout history | | |
| 25 | MCD | Negative equity from buybacks | | |
| 26 | SBUX | Negative equity, September year end | | |
| 27 | O | REIT: must be rated with the REIT note | | |
| 28 | JPM | Bank: must show "not rated" | | |
| 29 | GOOGL | Several share classes: share count must be summed | | |
| 30 | NVDA | January year end, fast growth | | |

## Next 70

Chosen after the first 30, weighted toward the sectors and tagging patterns that caused problems.
