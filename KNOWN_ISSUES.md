# Known issues

Companies checked against their 10-K (see [docs/verification.md](docs/verification.md)) whose
figures ZScreen can't fully match. Each one shows a warning on its page. If more than 10 of the
100 checked companies end up here, the launch pauses for a rethink.

| Company | Issue | What the page shows |
|---|---|---|
| Ford (F) | Debt is tagged only by business segment (Ford Credit and the rest of the company). SEC's company data carries only figures without segment labels, so there is no total. | Debt ratios n/a, with the reason; the risk profile falls back to the strong / adequate / weak view. |
| Deere (DE) | Long-term borrowings ($40.6bn) use a company-specific tag; only short-term and securitization debt are tagged, and interest shows that figure is incomplete. | Debt ratios n/a, with the reason. |
| Paccar (PCAR) | Debt and cash are tagged only by segment (trucks and financial services). | Debt ratios and cash n/a. |
| Realty Income (O) | Term loans and the revolving credit facility use company-specific tags that SEC's company data doesn't include. Debt reads about 11% low ($25.6bn vs $28.8bn). | A warning that total debt may be understated. |

## By design (not counted as issues)
- Debt excludes operating leases everywhere, and finance leases when they're tagged separately, so leverage at retailers and airlines reads lower than lease-adjusted figures.
- When no interest expense is tagged, cash interest paid is used and labelled. It can read lower than the expense (NextEra: $3.5bn paid against $4.6bn of expense), so interest cover can look better than it is.
