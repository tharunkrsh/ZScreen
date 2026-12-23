import { describe, expect, it } from 'vitest';
import file from '../fixtures/screen.json';
import type { ScreenFile } from '../types';
import { decodeScreen, filterScreen, formatFigure, matchTier, results, searchScreen, sortScreen, type ScreenRow } from './screen';

let n = 0;
function row(over: Partial<ScreenRow>): ScreenRow {
  n += 1;
  return {
    tickers: [`T${n}`], name: `Company ${n}`, cik: n, industry: 'Other', verdict: null, level: null, year: 2025, currency: 'USD',
    revenue: null, ebitda: null, ebitda_margin: null, debt_to_ebitda: null, interest_cover: null, current_ratio: null, note: '', rank: n,
    ...over,
  };
}
const names = (rows: ScreenRow[]) => rows.map((r) => r.name);

describe('company list', () => {
  it('decodes the file, keeping its order as the size rank', () => {
    const rows = decodeScreen(file as ScreenFile);
    expect(rows).toHaveLength(8);
    expect(rows.map((r) => r.rank)).toEqual([0, 1, 2, 3, 4, 5, 6, 7]);
    expect(typeof rows[0]!.industry).toBe('string');
  });

  it('sorts by relevance: ticker, start of name, any word, then larger first', () => {
    const rows = [
      row({ name: 'Big Oil Corp', tickers: ['BIG'] }),
      row({ name: 'Tinfoil Ltd', tickers: ['TIN'] }),
      row({ name: 'Oil States', tickers: ['OIS'] }),
      row({ name: 'Something', tickers: ['OIL'] }),
      row({ name: 'Small Oil Corp', tickers: ['SML'] }),
    ];
    expect(names(searchScreen(rows, 'oil'))).toEqual(['Something', 'Oil States', 'Big Oil Corp', 'Small Oil Corp']);
    // Parts of words only when nothing better matched.
    expect(names(searchScreen(rows, 'infoil'))).toEqual(['Tinfoil Ltd']);
    expect(matchTier({ name: 'BANK OF AMERICA CORP', tickers: ['BAC'] }, 'america bank')).toBe(2);
    expect(matchTier({ name: 'Apple Inc.', tickers: ['AAPL'] }, 'zz')).toBeNull();
  });

  it('flips between high to low and low to high, with missing figures last both ways', () => {
    const rows = [row({ name: 'none' }), row({ name: 'low', interest_cover: 1 }), row({ name: 'high', interest_cover: 9 })];
    expect(names(sortScreen(rows, 'interest_cover', 'desc'))).toEqual(['high', 'low', 'none']);
    expect(names(sortScreen(rows, 'interest_cover', 'asc'))).toEqual(['low', 'high', 'none']);
  });

  it('orders the credit profile by verdict, then risk level, then size', () => {
    const rows = [
      row({ name: 'unrated' }),
      row({ name: 'weak 6', verdict: 'weak', level: 6 }),
      row({ name: 'strong 2', verdict: 'strong', level: 2 }),
      row({ name: 'strong ?', verdict: 'strong' }),
      row({ name: 'strong 1', verdict: 'strong', level: 1 }),
      row({ name: 'weak 5', verdict: 'weak', level: 5 }),
      row({ name: 'strong 1, smaller', verdict: 'strong', level: 1 }),
    ];
    expect(names(sortScreen(rows, 'credit_profile', 'desc'))).toEqual([
      'strong 1', 'strong 1, smaller', 'strong 2', 'strong ?', 'weak 5', 'weak 6', 'unrated',
    ]);
    expect(names(sortScreen(rows, 'credit_profile', 'asc'))[0]).toBe('weak 6');
  });

  it('filters by profile, industry, size and currency together', () => {
    const rows = [
      row({ name: 'a', verdict: 'strong', rank: 5 }),
      row({ name: 'b', verdict: 'strong', rank: 500 }),
      row({ name: 'c', verdict: 'strong', rank: 6, currency: 'GBP' }),
      row({ name: 'd', verdict: 'weak', rank: 7 }),
    ];
    const f = { profile: 'strong', industry: 'Other', largest: 100, currency: 'USD' };
    expect(names(filterScreen(rows, f))).toEqual(['a']);
    expect(filterScreen(rows, { profile: null, industry: null, largest: null, currency: null })).toHaveLength(4);
  });

  it('keeps the first N after sorting, so each sort picks its own companies', () => {
    const rows = [
      row({ name: 'giant', rank: 0, ebitda: 900, current_ratio: 1 }),
      row({ name: 'large', rank: 1, ebitda: 500, current_ratio: 2 }),
      row({ name: 'small', rank: 2, ebitda: 5, current_ratio: 9 }),
      row({ name: 'tiny', rank: 3, ebitda: 1, current_ratio: 50 }),
    ];
    const all = { profile: null, industry: null, largest: null, currency: null };
    expect(names(results(rows, all, 'ebitda', 'desc', 2).rows)).toEqual(['giant', 'large']);
    expect(names(results(rows, all, 'current_ratio', 'desc', 2).rows)).toEqual(['tiny', 'small']);
    expect(names(results(rows, all, 'ebitda', 'asc', 2).rows)).toEqual(['tiny', 'small']);
    // "Pick from" the largest three narrows the choice first.
    expect(names(results(rows, { ...all, largest: 3 }, 'current_ratio', 'desc', 2).rows)).toEqual(['small', 'large']);
    expect(results(rows, all, 'ebitda', 'desc', 2).total).toBe(4);
    expect(results(rows, all, 'ebitda', 'desc', null).rows).toHaveLength(4);
  });

  it('formats figures in the company’s own currency', () => {
    const r = row({ currency: 'GBP', ebitda: 10246000000, ebitda_margin: 0.3137, interest_cover: 1234.5, current_ratio: 0.818, debt_to_ebitda: -0.01 });
    expect(formatFigure(r, 'ebitda')).toBe('£10.2bn');
    expect(formatFigure(r, 'ebitda_margin')).toBe('31.4%');
    expect(formatFigure(r, 'interest_cover')).toBe('1,235×');
    expect(formatFigure(r, 'current_ratio')).toBe('0.8×');
    expect(formatFigure(r, 'debt_to_ebitda')).toBe('0.0×');
    expect(formatFigure(r, 'revenue')).toBe('—');
  });
});
