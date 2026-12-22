import { renderToString } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import zqry from '../fixtures/zqry.json';
import { explain } from '../lib/glossary';
import type { CompanyProfile } from '../types';
import { coverageInWords } from './MetricDetail';
import { SummaryCard } from './SummaryCard';

const p = zqry as unknown as CompanyProfile;

describe('summary card', () => {
  it('shows the verdict, the sentence and the four rows with plain years', () => {
    const s = p.summary!;
    const html = renderToString(<SummaryCard profile={p} summary={s} />);
    expect(html).toContain('Weak');
    expect(html).toContain('credit profile');
    expect(html).toContain(s.sentence);
    for (const label of ['Debt', 'Interest cover', 'Liquidity', 'Direction']) expect(html).toContain(label);
    expect(html).not.toMatch(/FY\d{4}/);
  });

  it('explains interest cover per year, one click deeper', () => {
    const m = p.metrics.find((x) => x.key === 'ebit_interest')!;
    const text = coverageInWords(m, 2024)!;
    expect(text).toMatch(/^In 2024, operating profit of \$[\d.]+(bn|m) could pay 2024’s interest bill of \$[\d.]+(bn|m) [\d.]+ times\.$/);
    expect(explain('Interest cover')?.toLowerCase()).toContain('how many times a year’s operating profit could pay that year’s interest bill');
  });
});
