import type { FieldKey, Metric, MetricUnit } from '../types';

/** Typographic minus, so negatives line up with positives in tabular figures. */
export const MINUS = '−';
export const DASH = '—';

function isNum(v: number | null | undefined): v is number {
  return typeof v === 'number' && Number.isFinite(v);
}

function sign(v: number): string {
  return v < 0 ? MINUS : '';
}

const MONEY_UNITS: Array<[number, string]> = [
  [1e12, 'tn'],
  [1e9, 'bn'],
  [1e6, 'm'],
  [1e3, 'k'],
];

/** Symbols for the common reporting currencies; any other shows its ISO code (CAD 3.2bn). */
const CURRENCY_SYMBOLS: Record<string, string> = { USD: '$', GBP: '£', EUR: '€', JPY: '¥' };

/** The prefix for a currency: $, £, €, ¥, or the code and a space. */
export function currencySymbol(currency = 'USD'): string {
  return CURRENCY_SYMBOLS[currency] ?? `${currency} `;
}

/**
 * Money in the company's reporting currency, short: $5.0bn, £350m, €45.2m, $12k, −$1.2bn.
 * Never converted: figures stay in the currency the company reports in.
 */
export function formatMoney(v: number | null | undefined, currency = 'USD'): string {
  if (!isNum(v)) return DASH;
  const sym = currencySymbol(currency);
  const abs = Math.abs(v);
  const scaledText = (size: number, suffix: string): string => {
    const scaled = abs / size;
    // bn and tn keep one decimal ($5.0bn); m and k drop it from 10 up ($350m, $12k, $4.5m).
    const digits = suffix === 'bn' || suffix === 'tn' || scaled < 9.95 ? 1 : 0;
    return scaled.toFixed(digits);
  };
  const i = MONEY_UNITS.findIndex(([size]) => abs >= size);
  if (i === -1) {
    // Below 1k; rounding may still reach 1000.
    return abs.toFixed(0) === '1000' ? `${sign(v)}${sym}1.0k` : `${sign(v)}${sym}${abs.toFixed(0)}`;
  }
  const [size, suffix] = MONEY_UNITS[i]!;
  const text = scaledText(size, suffix);
  // Rounding 999.97m gives "1000": step up to the next unit instead ($1.0bn).
  if (Number(text) >= 1000 && i > 0) {
    const [bigSize, bigSuffix] = MONEY_UNITS[i - 1]!;
    return `${sign(v)}${sym}${scaledText(bigSize, bigSuffix)}${bigSuffix}`;
  }
  return `${sign(v)}${sym}${text}${suffix}`;
}

/** Full amount with thousands separators, for tooltips: $4,605,411,617. */
export function formatMoneyFull(v: number | null | undefined, currency = 'USD'): string {
  if (!isNum(v)) return DASH;
  return `${sign(v)}${currencySymbol(currency)}${Math.abs(v).toLocaleString('en-US', { maximumFractionDigits: 0 })}`;
}

/** Ratio value: unit "x" gives 2.4x, unit "%" treats the value as a fraction (0.123 gives 12.3%). */
export function formatRatio(v: number | null | undefined, unit: MetricUnit, digits = 1): string {
  if (!isNum(v)) return 'n/a';
  if (unit === '%') return `${sign(v)}${Math.abs(v * 100).toFixed(digits)}%`;
  return `${sign(v)}${Math.abs(v).toFixed(digits)}x`;
}

/** Plain number with fixed decimals and a real minus sign. */
export function formatNumber(v: number | null | undefined, digits = 2): string {
  if (!isNum(v)) return DASH;
  return `${sign(v)}${Math.abs(v).toFixed(digits)}`;
}

/** Server display strings use an ASCII hyphen for negatives; swap in a real minus. */
/** Show Altman's Z'' and Z' with real primes (Z″, Z′) instead of apostrophes. */
export function prettyZ(text: string): string {
  return text.replace(/Z(?:''|")/g, 'Z″').replace(/Z'/g, 'Z′');
}

export function tidyDisplay(display: string): string {
  return display.replace(/^-(?=\d)/, MINUS);
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/** "2024-12-31" to "31 Dec 2024", without timezone shifts. */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return DASH;
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
  if (!m) return iso;
  const month = MONTHS[Number(m[2]) - 1];
  if (!month) return iso;
  return `${Number(m[3])} ${month} ${m[1]}`;
}

/** "2024-12-31" to "2024". */
/** The plain year of a history point: its fiscal year, or the year it ended in older data. */
export function pointYear(p: { period_end: string; fiscal_year?: number }): string {
  return p.fiscal_year !== undefined ? String(p.fiscal_year) : yearOf(p.period_end);
}

export function yearOf(iso: string): string {
  return iso.slice(0, 4);
}

/** Thresholds in words, e.g. "Strong at or below 2.0x, weak above 4.0x." */
export function thresholdsInWords(m: Pick<Metric, 'thresholds' | 'unit' | 'higher_is_better'>): string {
  const s = formatRatio(m.thresholds.strong, m.unit);
  const w = formatRatio(m.thresholds.weak, m.unit);
  return m.higher_is_better
    ? `Strong at or above ${s}, weak below ${w}. In between is adequate.`
    : `Strong at or below ${s}, weak above ${w}. In between is adequate.`;
}

export const FIELD_LABELS: Record<FieldKey, string> = {
  sales: 'Revenue',
  gross_profit: 'Gross profit',
  ebit: 'EBIT (operating income)',
  ebitda: 'EBITDA',
  d_and_a: 'Depreciation & amortisation',
  net_income: 'Net income',
  interest_expense: 'Interest expense',
  operating_cash_flow: 'Operating cash flow',
  capex: 'Capital expenditure',
  fcf: 'Free cash flow',
  total_assets: 'Total assets',
  total_liabilities: 'Total liabilities',
  book_equity: 'Shareholders’ equity',
  retained_earnings: 'Retained earnings',
  current_assets: 'Current assets',
  current_liabilities: 'Current liabilities',
  cash: 'Cash & equivalents',
  short_term_investments: 'Short-term investments',
  receivables: 'Receivables',
  inventory: 'Inventory',
  total_debt: 'Total debt',
  debt_current: 'Debt due within a year',
  net_debt: 'Net debt',
  dividends: 'Dividends paid',
  equity_raised: 'New shares sold',
  one_off_gain: 'Of which, gain on property sold',
  asset_sales: 'Cash from property sold',
};

export function fieldLabel(key: string): string {
  return (FIELD_LABELS as Record<string, string>)[key] ?? key.replace(/_/g, ' ');
}

/** How derived fields are computed, for when there's no XBRL tag. */
export const DERIVED_FIELDS: Partial<Record<FieldKey, string>> = {
  ebitda: 'Derived: EBIT + D&A',
  fcf: 'Derived: operating cash flow − capex',
  net_debt: 'Derived: total debt − cash − short-term investments',
};

export function pluralise(n: number, one: string, many = `${one}s`): string {
  return `${n} ${n === 1 ? one : many}`;
}

/** Turn server reasons such as "missing current_assets, current_liabilities" into plain words. */
export function humaniseReason(reason: string): string {
  const text = reason.replace(/\b[a-z]+(?:_[a-z]+)+\b/g, (m) => fieldLabel(m).toLowerCase());
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function capitalise(s: string): string {
  return s.charAt(0).toUpperCase() + s.slice(1);
}
