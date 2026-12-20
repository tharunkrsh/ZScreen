# Glossary

Domain terms used in ZScreen's code and pages. Code names in brackets.

**Profile** (`build_profile`): everything a company page shows, built from one company's 10-K
history: yearly figures, ratios with ratings, Altman Z, risk profile, talking points.

**Rating**: strong / adequate / weak on one ratio, from fixed rules of thumb (`metrics.py`
thresholds). Never a credit rating. Financial companies get none.

**Risk profile**: the six-level overall view from leverage and cash flow (`verdicts.risk_profile`),
modelled on agency leverage tables. Not a credit rating, never a lend/don't-lend verdict.

**Classification** (`classify.py`): what kind of company this is, from its SIC code: financial
company (not rated), REIT (rated, with a note), manufacturer (original Altman Z), and its peer
groups.

**Peer group** (`PeerGroup`): companies a ratio is compared with. Three levels, narrow to broad:
industry (4-digit SIC), major group (2-digit SIC), division. REITs only meet REITs. Financial
companies have none.

**Sector stats** (`peers.build_stats`, `data/sectors.json`): the median and quartile boundaries of
each ratio in each peer group with at least 10 companies, from latest 10-Ks no older than about
18 months. Only companies with at least $100m of revenue count as peers; smaller companies are
still placed against them.

**Placement** (`peers.place`, `metric.sector`): where one company's ratio sits in its narrowest
peer group with enough companies: median, quartile, group size. Context only: never changes a
rating.

**Quartile**: one quarter of a peer group, ranked by quality, not size. The top quartile is the
best quarter for that ratio (for debt / EBITDA, the least debt). A ratio forced weak with no value
(negative EBITDA) ranks as the worst; net cash ranks as the best on net debt / EBITDA.

**Maturity wall** (`maturity_wall`): principal due in each of the next five fiscal years and
after, from the 10-K debt note's maturity table.

**Not covered** (`status: "not_covered"`): a foreign filer (20-F / 40-F). Searchable, but its page
says it isn't covered yet.
