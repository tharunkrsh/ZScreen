// Types for the ZScreen API. Shapes follow the frozen samples in src/fixtures.

export type Rating = 'strong' | 'adequate' | 'weak' | 'n/a';
export type Trend = 'improving' | 'stable' | 'deteriorating' | 'n/a';
export type Zone = 'Safe' | 'Grey' | 'Distress';
export type AltmanModel = 'Z' | "Z'" | "Z''";
export type MetricUnit = 'x' | '%';

export const METRIC_GROUPS = ['Leverage', 'Coverage', 'Liquidity', 'Profitability', 'Cash flow'] as const;
export type MetricGroup = (typeof METRIC_GROUPS)[number];

export type MetricKey =
  | 'debt_to_ebitda'
  | 'net_debt_to_ebitda'
  | 'debt_to_capital'
  | 'ebitda_interest'
  | 'ebit_interest'
  | 'current_ratio'
  | 'quick_ratio'
  | 'cash_to_st_debt'
  | 'ebitda_margin'
  | 'operating_margin'
  | 'roa'
  | 'revenue_growth'
  | 'fcf_to_debt'
  | 'fcf_margin';

/** Financial statement fields. Derived ones (ebitda, fcf, net_debt) have no XBRL source. */
export type FieldKey =
  | 'sales'
  | 'gross_profit'
  | 'ebit'
  | 'ebitda'
  | 'd_and_a'
  | 'net_income'
  | 'interest_expense'
  | 'operating_cash_flow'
  | 'capex'
  | 'fcf'
  | 'total_assets'
  | 'total_liabilities'
  | 'book_equity'
  | 'retained_earnings'
  | 'current_assets'
  | 'current_liabilities'
  | 'cash'
  | 'short_term_investments'
  | 'receivables'
  | 'inventory'
  | 'total_debt'
  | 'debt_current'
  | 'net_debt'
  /** Practice cases only: not read from real filings. */
  | 'dividends'
  | 'equity_raised'
  | 'one_off_gain'
  | 'asset_sales';

/** Values present for a year. Missing fields are simply absent. */
export type FieldValues = Partial<Record<FieldKey, number>>;
/** XBRL tag (or tag formula such as "A + (B)") for each field that came from the filing. */
export type FieldSources = Partial<Record<FieldKey, string>>;

export type AltmanTerm = 'x1' | 'x2' | 'x3' | 'x4' | 'x5';

export interface AltmanRatios {
  x1: number | null;
  x2: number | null;
  x3: number | null;
  x4_market: number | null;
  x4_book: number | null;
  x5: number | null;
}

/** Altman scores for one fiscal year. Z needs a market value, so it may be missing. */
export interface AltmanScores {
  z: number | null;
  z_zone: Zone | null;
  /** Z' for manufacturers (absent in older data and for non-manufacturers). */
  z1?: number | null;
  z1_zone?: Zone | null;
  z2: number | null;
  z2_zone: Zone | null;
  primary_model: AltmanModel;
  primary_score: number;
  primary_zone: Zone;
  ratios: AltmanRatios;
  /** Weighted contribution of each ratio to each model's score. Z'' has no x5. */
  contributions: Partial<Record<AltmanModel, Partial<Record<AltmanTerm, number>>>>;
}

/** Latest-year Altman plus explanation. */
export interface AltmanLatest extends AltmanScores {
  reading: string;
  /** [distress_below, safe_above] for each model. */
  cutoffs: Record<AltmanModel, [number, number]>;
  market_equity_source: string;
  why_model: string;
  /** False for Z' (a stand-in for a missing market value): shown, but it doesn't move the verdict. */
  moves_verdict?: boolean;
  /** Where the score sits among peers scored on the same version. Optional: older data has none. */
  sector?: SectorPlacement | null;
  /** In the grey or distress zone: the figures to look at next. */
  check_next?: { label: string; text: string }[] | null;
}

export type MetricValues = Record<MetricKey, number | null>;

export interface YearRecord {
  period_end: string;
  fiscal_year: number;
  filed: string;
  accession: string;
  filing_url: string | null;
  values: FieldValues;
  sources: FieldSources;
  shares_outstanding: number | null;
  price: number | null;
  market_equity: number | null;
  market_equity_source: string;
  altman: AltmanScores | null;
  /** "scored" or "excluded" in the samples. */
  altman_status: string;
  altman_reason: string;
  metrics: MetricValues;
  warnings: string[];
}

export interface HistoryPoint {
  period_end: string;
  /** Plain year label. Optional: older static data has none. */
  fiscal_year?: number;
  value: number | null;
}

export interface Metric {
  key: MetricKey;
  label: string;
  group: MetricGroup;
  unit: MetricUnit;
  value: number | null;
  display: string;
  note: string;
  rating: Rating;
  trend: Trend;
  reading: string;
  formula: string;
  higher_is_better: boolean;
  thresholds: { strong: number; weak: number };
  inputs: Partial<Record<FieldKey, number | null>>;
  sources: FieldSources;
  /** Oldest first. */
  history: HistoryPoint[];
  /** Where the ratio sits among sector peers. Context only: never changes the rating. */
  sector?: SectorPlacement | null;
}

/** A ratio placed in the narrowest peer group with enough companies (see zscreen/peers.py). */
export interface SectorPlacement {
  group: string;
  level: 'industry' | 'major group' | 'division';
  n: number;
  median: number | null;
  /** Boundary of the best quarter, and of the worst quarter, in the ratio's own units. */
  top: number | null;
  bottom: number | null;
  median_display: string;
  top_display: string;
  bottom_display: string;
  /** 1 = top (best) quartile, 4 = bottom (worst). By quality: for debt, top means the least debt. */
  quartile: 1 | 2 | 3 | 4;
  quartile_label: string;
  summary: string;
}

/** Six-level financial risk profile, modelled on agency leverage tables. Not a credit rating. */
export type RiskLevel = 1 | 2 | 3 | 4 | 5 | 6;
export type RiskKey = 'minimal' | 'modest' | 'intermediate' | 'significant' | 'aggressive' | 'highly_leveraged';

export interface RiskBasis {
  /** "Debt / EBITDA" or "Operating cash flow / debt". */
  label: string;
  /** e.g. "4.1x", "17%", "no debt", "negative EBITDA". */
  display: string;
  level: RiskLevel;
  key: RiskKey;
}

export interface RiskProfile {
  level: RiskLevel;
  key: RiskKey;
  label: string;
  /** Level before adjustments. */
  base_level: RiskLevel;
  basis: RiskBasis[];
  adjustments: string[];
  method: string;
}

export interface Snapshot {
  /** Derived from the risk level when there is one: 1-2 strong, 3-4 adequate, 5-6 weak. */
  overall: Rating;
  headline: string;
  key_points: string[];
  /** Groups with no rateable metric may be absent. */
  group_ratings: Partial<Record<MetricGroup, Rating>>;
  counts: Record<Rating, number>;
  /** Equals risk_profile.method when a profile exists. */
  method: string;
  /** Null for financial companies and when no debt figure is tagged. */
  risk_profile: RiskProfile | null;
}

export interface FilingRef {
  period_end: string;
  filed: string;
  accession: string;
  filing_url: string | null;
}

export interface CompanyProfile {
  ticker: string;
  cik: number;
  name: string;
  sic: number | null;
  sic_description: string;
  sector: string;
  exchange: string;
  as_of: string;
  demo: boolean;
  financial_company: boolean;
  caveat: string | null;
  reit: boolean;
  /** Informational note for REITs; the company is still rated. */
  sector_note: string | null;
  /** Oldest first. */
  years: YearRecord[];
  metrics: Metric[];
  altman: AltmanLatest | null;
  snapshot: Snapshot;
  warnings: string[];
  status: string;
  reason: string;
  latest: FilingRef;
  /** Rule-based interview talking points; null for financial companies and excluded filers. */
  talking_points: TalkingPoints | null;
  /** Debt due by fiscal year from the 10-K debt note. Optional: older static data has none. */
  maturities?: MaturityWall | null;
  /** Peer groups from the SIC code, narrowest first; empty for financial companies. */
  peer_groups?: { level: string; code: string; label: string }[];
  /** Date of the sector statistics the placements use; null when there's no comparison. */
  sector_stats_as_of?: string | null;
  /** Plain-English summary for the top of the page; null for financial companies. Optional: older static data has none. */
  summary?: Summary | null;
  /** Reporting currency (ISO code); figures are never converted. Older data has none: USD. */
  currency?: string;
  /** "US GAAP" or "IFRS". */
  accounting?: string;
  /** Annual report form of the latest year: 10-K, 20-F or 40-F. */
  form?: string;
  /** Debt and interest cover if operating profit falls 10/20/30%. Optional: older static data has none. */
  downside?: Downside | null;
  /** Large one-off items in the latest operating profit; null when there are none. Optional: older static data has none. */
  one_offs?: OneOffs | null;
}

export interface DownsideCell {
  value: number | null;
  display: string;
  rating: Rating;
  note: string;
}

export interface Downside {
  year: number;
  period_end: string;
  ebit: number;
  /** Fractions: 0 (the latest year as reported), then 0.1, 0.2, 0.3. */
  falls: number[];
  rows: { key: string; label: string; cells: DownsideCell[]; thresholds: { strong: number; weak: number } }[];
  lines: string[];
}

export interface OneOffCell {
  display: string;
  rating: Rating;
}

export interface OneOffs {
  year: number;
  headline: string;
  /** What this kind of item means, in plain words. */
  meaning: string[];
  /** Set when earlier years had items of the same kind. */
  repeats: string[];
  rows: { key: string; label: string; reported: OneOffCell; without: OneOffCell }[];
}

/** One row of the plain summary: a bold result and grey evidence. */
export interface SummaryRow {
  key: 'debt' | 'interest_cover' | 'liquidity' | 'direction';
  label: string;
  rating: Rating;
  result: string;
  evidence: string;
}

/** The ratio behind the summary's verdict, with the latest year marked. */
export interface SummaryChart {
  row: string;
  title: string;
  unit: 'x';
  points: { year: number; period_end: string; value: number | null }[];
  reference: { value: number; label: string } | null;
  marked: { year: number; note: string };
  rating: Rating;
}

export interface Summary {
  verdict: string;
  rating: Rating;
  year: number;
  period_end: string;
  sentence: string;
  rows: SummaryRow[];
  chart: SummaryChart | null;
}

/** Points for and against lending, from the rule-based note. Never a verdict. */
export interface TalkingPoints {
  for: string[];
  against: string[];
  trend: string;
  questions: string[];
}

export interface MaturityBucket {
  key: string;
  label: string;
  amount: number | null;
}

/** Principal due by year from the debt note's maturity table, beside cash and operating cash flow. */
export interface MaturityWall {
  period_end: string;
  fiscal_year: number;
  buckets: MaturityBucket[];
  scheduled_total: number | null;
  due_2y: number | null;
  share_2y: number | null;
  /** What share_2y is a share of: "scheduled debt", or "total debt" when the table has gaps. */
  share_of?: string | null;
  /** Cash plus short-term investments; cash_label says which. */
  cash: number | null;
  cash_label?: string;
  operating_cash_flow: number | null;
  complete: boolean;
  source: string;
}

// ---- Other endpoints ----

export interface Health {
  mode: 'demo' | 'live';
  offline: boolean;
  ai: { available: boolean; model: string | null };
  user_agent_set: boolean;
  version: string;
  /** Set by the static site build. */
  static?: boolean;
  /** When the static site data was built (ISO datetime). */
  built_at?: string;
}

/** /data/meta.json in the static site. */
export interface StaticMeta {
  built_at: string;
  companies: number;
  demo: boolean;
  version: string;
}

/** /data/search.json in the static site: [ticker, name, cik] rows. */
export interface StaticSearchIndex {
  companies: Array<[string, string, number]>;
}

export interface SearchResult {
  ticker: string;
  name: string;
  cik: number;
  demo: boolean;
}

export interface SearchResponse {
  results: SearchResult[];
}

export interface FeaturedCompany {
  ticker: string;
  name: string;
  cik: number;
  sector: string;
  story: string;
}

export interface FeaturedResponse {
  companies: FeaturedCompany[];
}

export interface CommentaryRequest {
  as_of?: string;
  refresh?: boolean;
}

export interface Commentary {
  source: 'claude' | 'rules';
  model: string | null;
  generated_at: string;
  cached: boolean;
  summary: string;
  strengths: string[];
  risks: string[];
  trend: string;
  questions: string[];
  notice: string | null;
  error: string | null;
  /** Short reminder shown under the draft, e.g. "Drafted from the filing figures above. Review before use." */
  review_note: string;
  /** Figures quoted in the draft checked against the filing data. Null for rule-based notes. */
  figure_check: FigureCheck | null;
}

export interface FigureCheck {
  checked: number;
  unmatched: string[];
}

export type ApiErrorCode = 'not_found' | 'not_covered' | 'offline_not_cached' | 'user_agent_missing' | 'edgar_error' | (string & {});

export interface ApiErrorBody {
  detail: { code: ApiErrorCode; message: string } | string;
}

/* ---------- Practice cases ---------- */

export interface PracticeCaseSummary {
  id: string;
  name: string;
  industry: string;
  years: number;
  first_year: number;
  last_year: number;
}

export interface PracticeChoice {
  id: string;
  text: string;
}

export interface PracticeIndex {
  cases: PracticeCaseSummary[];
  /** The same risk checklist for every case. */
  risks: PracticeChoice[];
  /** lend, conditions, decline. */
  calls: PracticeChoice[];
}

export interface PracticeAnswer {
  pattern: string;
  call: string;
  /** Calls that are close enough to count as partly right. */
  acceptable: string[];
  why: string;
  twist: string;
  /** Risks the figures show, worked out from the accounts. */
  key_risks: string[];
  /** A one-page credit memo to compare your own with. Missing in older data. */
  model?: { title: string; points: string[] }[];
  /** For every risk on the checklist: the figures that show it, or show it isn't there. */
  findings: Record<string, string>;
}

/** Text in a case carries money as {m:VALUE} tokens, formatted in the reader's currency. */
export interface PracticeCase extends PracticeCaseSummary {
  description: string;
  ask: string;
  answer: PracticeAnswer;
  profiles: Record<'GBP' | 'USD', CompanyProfile>;
}

/* ---------- Results page ---------- */

/** data/screen.json: column names once, then one plain list per company, largest company first. */
export interface ScreenFile {
  as_of: string;
  fields: string[];
  industries: string[];
  rows: Array<Array<string | number | string[] | null>>;
}
