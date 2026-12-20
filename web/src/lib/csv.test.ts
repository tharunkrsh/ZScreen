import { describe, expect, it } from 'vitest';
import zqry from '../fixtures/zqry.json';
import { ROWS } from '../components/FinancialsTable';
import type { CompanyProfile } from '../types';
import { financialsCsv } from './csv';

const qry = zqry as unknown as CompanyProfile;

describe('financialsCsv', () => {
  const csv = financialsCsv(qry, ROWS);
  const lines = csv.split('\r\n');

  it('has a column per fiscal year and figures in millions', () => {
    const head = lines.find((l) => l.startsWith('Financials (USD millions)'))!;
    expect(head.split(',')).toHaveLength(qry.years.length + 1);
    const sales = lines.find((l) => l.startsWith('Revenue,'))!.split(',');
    const latest = qry.years[qry.years.length - 1]!.values.sales!;
    expect(Number(sales[sales.length - 1])).toBeCloseTo(latest / 1e6, 2);
  });

  it('quotes fields with commas and includes ratios and the maturity table', () => {
    expect(lines[0]).toMatch(/^"?Quarry Ridge/);
    expect(csv).toContain('Ratios,');
    expect(csv).toContain('Debt due by year (USD millions)');
  });

  it('leaves missing values empty, not "null"', () => {
    expect(csv).not.toContain('null');
    expect(csv).not.toContain('undefined');
  });

  it('writes percentage ratios as percentages, not fractions', () => {
    const m = qry.metrics.find((x) => x.unit === '%' && x.value !== null)!;
    const cells = lines.find((l) => l.startsWith(`${m.label} (%),`))!.split(',');
    const last = qry.years[qry.years.length - 1]!.metrics[m.key]!;
    expect(Number(cells[cells.length - 1])).toBeCloseTo(last * 100, 1);
  });
});
