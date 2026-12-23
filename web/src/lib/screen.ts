import type { Rating, ScreenFile } from '../types';
import { DASH, formatMoney, MINUS } from './format';

/** Why a company has no figures to sort on. */
export type ScreenNote = '' | 'not_covered' | 'financial' | 'old';

export interface ScreenRow {
  tickers: string[];
  name: string;
  cik: number;
  industry: string;
  verdict: Rating | null;
  /** Six-level risk profile, 1 (minimal) to 6 (highly leveraged). */
  level: number | null;
  year: number | null;
  currency: string | null;
  revenue: number | null;
  ebitda: number | null;
  ebitda_margin: number | null;
  debt_to_ebitda: number | null;
  interest_cover: number | null;
  current_ratio: number | null;
  note: ScreenNote;
  /** Position in the SEC's list, which runs from the largest company to the smallest. */
  rank: number;
}

export function decodeScreen(file: ScreenFile): ScreenRow[] {
  return file.rows.map((r, rank) => {
    const row: Record<string, unknown> = { rank };
    file.fields.forEach((f, i) => {
      row[f] = f === 'industry' ? file.industries[r[i] as number] : r[i];
    });
    return row as unknown as ScreenRow;
  });
}

export type SortKey =
  | 'relevance'
  | 'credit_profile'
  | 'revenue'
  | 'ebitda'
  | 'ebitda_margin'
  | 'debt_to_ebitda'
  | 'interest_cover'
  | 'current_ratio';
export type Direction = 'asc' | 'desc';
type FigureKey = Exclude<SortKey, 'relevance' | 'credit_profile'>;

interface SortOption {
  key: SortKey;
  label: string;
  /** The order you get first: the stronger or larger end. */
  first: Direction;
  /** An amount of money, so only companies reporting in the same currency can be ranked. */
  money?: boolean;
}

export const SORTS: SortOption[] = [
  { key: 'relevance', label: 'Relevance', first: 'desc' },
  { key: 'credit_profile', label: 'Credit profile', first: 'desc' },
  { key: 'revenue', label: 'Revenue', first: 'desc', money: true },
  { key: 'ebitda', label: 'EBITDA', first: 'desc', money: true },
  { key: 'ebitda_margin', label: 'EBITDA margin', first: 'desc' },
  { key: 'debt_to_ebitda', label: 'Debt / EBITDA', first: 'asc' },
  { key: 'interest_cover', label: 'Interest cover', first: 'desc' },
  { key: 'current_ratio', label: 'Current ratio', first: 'desc' },
];

export function sortOption(key: string | null): SortOption {
  return SORTS.find((s) => s.key === key) ?? SORTS[0]!;
}

export function directionLabel(key: SortKey, dir: Direction): string {
  if (key === 'credit_profile') return dir === 'desc' ? 'Strongest first' : 'Weakest first';
  return dir === 'desc' ? 'High to low' : 'Low to high';
}

/**
 * How well a company matches what was typed: 0 is best, null is no match. A ticker typed in full
 * comes first, then names starting with the words, then words anywhere in the name, then tickers
 * that start with it, and last any part of the name.
 */
export function matchTier(row: Pick<ScreenRow, 'tickers' | 'name'>, query: string): number | null {
  const q = query.trim().toLowerCase();
  if (!q) return 0;
  const tickers = row.tickers.map((t) => t.toLowerCase());
  if (tickers.includes(q)) return 0;
  const name = row.name.toLowerCase();
  if (name.startsWith(q)) return 1;
  const words = name.split(/[^\p{L}\p{N}&]+/u);
  if (q.split(/\s+/).every((part) => words.some((w) => w.startsWith(part)))) return 2;
  if (tickers.some((t) => t.startsWith(q))) return 3;
  return q.length >= 3 && name.includes(q) ? 4 : null;
}

/** Matching companies, best match first and larger companies first within that. */
export function searchScreen(rows: ScreenRow[], query: string): ScreenRow[] {
  const hits = rows.flatMap((row) => {
    const tier = matchTier(row, query);
    return tier === null ? [] : [{ row, tier }];
  });
  // Parts of words ("oil" in "foil") are only worth showing when nothing better matched.
  const good = hits.filter((h) => h.tier < 4);
  return (good.length ? good : hits).sort((a, b) => a.tier - b.tier || a.row.rank - b.row.rank).map((h) => h.row);
}

const VERDICT_SCORE: Partial<Record<Rating, number>> = { strong: 3, adequate: 2, weak: 1 };

/** Does this company have what the sort needs? Those that don't are listed last either way. */
export function hasFigure(row: ScreenRow, key: SortKey): boolean {
  if (key === 'relevance') return true;
  if (key === 'credit_profile') return row.verdict !== null && row.verdict in VERDICT_SCORE;
  return row[key] !== null;
}

/** Sort a list that is already in relevance order. Ties keep the larger company first. */
export function sortScreen(rows: ScreenRow[], key: SortKey, dir: Direction): ScreenRow[] {
  if (key === 'relevance') return rows;
  const way = dir === 'asc' ? 1 : -1;
  return [...rows].sort((a, b) => {
    const ha = hasFigure(a, key);
    const hb = hasFigure(b, key);
    if (ha !== hb) return ha ? -1 : 1;
    if (!ha) return a.rank - b.rank;
    if (key === 'credit_profile') {
      const byVerdict = VERDICT_SCORE[a.verdict!]! - VERDICT_SCORE[b.verdict!]!;
      if (byVerdict) return byVerdict * way;
      // Within a verdict, the six-level risk profile (1 is strongest); companies without one last.
      if ((a.level === null) !== (b.level === null)) return a.level === null ? 1 : -1;
      return ((b.level ?? 0) - (a.level ?? 0)) * way || a.rank - b.rank;
    }
    return (a[key]! - b[key]!) * way || a.rank - b.rank;
  });
}

export interface Filters {
  profile: string | null;
  industry: string | null;
  /** Keep the largest N companies by the SEC's list; null keeps all. */
  largest: number | null;
  currency: string | null;
}

export function filterScreen(rows: ScreenRow[], f: Filters): ScreenRow[] {
  return rows.filter(
    (r) =>
      (!f.profile || r.verdict === f.profile) &&
      (!f.industry || r.industry === f.industry) &&
      (f.largest === null || r.rank < f.largest) &&
      (!f.currency || r.currency === f.currency),
  );
}

/**
 * The list to show: filter, sort, then keep the first N. The cut comes after the sort, so
 * "first 10" by current ratio and by EBITDA are different companies.
 */
export function results(rows: ScreenRow[], f: Filters, key: SortKey, dir: Direction, first: number | null) {
  const sorted = sortScreen(filterScreen(rows, f), key, dir);
  return { rows: first === null ? sorted : sorted.slice(0, first), total: sorted.length };
}

/** Values of a column with how many companies have each, most common first. */
export function countBy(rows: ScreenRow[], key: 'industry' | 'currency'): Array<[string, number]> {
  const n = new Map<string, number>();
  for (const r of rows) {
    const v = r[key];
    if (v) n.set(v, (n.get(v) ?? 0) + 1);
  }
  return [...n].sort((a, b) => b[1] - a[1]);
}

export function formatFigure(row: ScreenRow, key: FigureKey): string {
  const v = row[key];
  if (v === null) return DASH;
  if (key === 'revenue' || key === 'ebitda') return formatMoney(v, row.currency ?? 'USD');
  const n = key === 'ebitda_margin' ? v * 100 : v;
  const text = Math.abs(n).toLocaleString('en-GB', {
    minimumFractionDigits: Math.abs(n) < 100 ? 1 : 0,
    maximumFractionDigits: Math.abs(n) < 100 ? 1 : 0,
  });
  return `${n < 0 && Number(text) !== 0 ? MINUS : ''}${text}${key === 'ebitda_margin' ? '%' : '×'}`;
}
