import { describe, expect, it } from 'vitest';
import index from '../fixtures/cases-index.json';
import c1 from '../fixtures/case-c1.json';
import type { PracticeAnswer, YearRecord } from '../types';
import { ACCOUNT_LABELS, caseRows, clock, fillMoney, grade } from './practice';

const answer = c1.answer as PracticeAnswer;

describe('practice cases', () => {
  it('formats money tokens in the chosen currency', () => {
    expect(fillMoney('a {m:71000000} facility', 'GBP')).toBe('a £71m facility');
    expect(fillMoney('a {m:71000000} facility', 'USD')).toBe('a $71m facility');
    expect(fillMoney('cash flow of {m:-1200000000}', 'GBP')).toBe('cash flow of −£1.2bn');
  });

  it('grades the call: right, close or different', () => {
    expect(answer.call).toBe('decline');
    expect(grade(answer, 'decline', []).call).toBe('right');
    expect(grade(answer, 'conditions', []).call).toBe('close');
    expect(grade(answer, 'lend', []).call).toBe('different');
    expect(grade(answer, null, []).call).toBe('none');
  });

  it('grades the risks against the key risks the figures show', () => {
    const g = grade(answer, 'decline', ['high_leverage', 'tight_liquidity']);
    expect(g.spotted).toEqual(['high_leverage']);
    expect(g.missed).toEqual(answer.key_risks.filter((r) => r !== 'high_leverage'));
    expect(g.extra).toEqual(['tight_liquidity']);
  });

  it('the checklist covers every finding, and the index has no answers', () => {
    expect(Object.keys(answer.findings).sort()).toEqual(index.risks.map((r) => r.id).sort());
    expect(JSON.stringify(index)).not.toContain('answer');
  });

  it('adds the lines needed to follow the cash, and only those with figures', () => {
    const years = c1.profiles.GBP.years as unknown as YearRecord[];
    expect(caseRows(['fcf', 'cash', 'current_assets'], years)).toEqual([
      'fcf',
      'dividends',
      'cash',
      'current_assets',
      'receivables',
      'inventory',
    ]);
    // A one-off gain and property sold show only in a case that has them.
    const sold = [{ ...years[0], values: { ...years[0].values, one_off_gain: 24e6, asset_sales: 56e6 } }];
    expect(caseRows(['ebit', 'fcf'], sold)).toEqual(['ebit', 'one_off_gain', 'fcf', 'asset_sales']);
  });

  it('has a UK and a US label for the main lines', () => {
    expect(ACCOUNT_LABELS.uk.sales).toBe('Turnover');
    expect(ACCOUNT_LABELS.us.sales).toBe('Revenue');
  });

  it('counts down in minutes and seconds, never below zero', () => {
    expect(clock(45 * 60_000)).toBe('45:00');
    expect(clock(61_500)).toBe('1:02');
    expect(clock(-5)).toBe('0:00');
  });
});
