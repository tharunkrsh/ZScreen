import { renderToString } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import zqry from '../fixtures/zqry.json';
import { explain, explainAccounts, explainFiling } from '../lib/glossary';
import type { CompanyProfile } from '../types';
import { coverageInWords } from './MetricDetail';
import { niceTicks, SummaryCard } from './SummaryCard';
import { DownsideCard } from './DownsideCard';
import { AltmanSection } from './AltmanSection';
import { OneOffCard } from './OneOffCard';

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

describe('header explanations', () => {
  it('says what the accounting rules and the currency are', () => {
    const gsk = explainAccounts('IFRS', 'GBP');
    expect(gsk).toContain('accounting rules used in the UK');
    expect(gsk).toContain('(GBP)');
    expect(explainAccounts('US GAAP', 'CNY')).toMatch(/^US GAAP is the set of accounting rules US companies use/);
  });

  it('says what each annual report form is', () => {
    expect(explainFiling('20-F')).toContain('based outside the US');
    expect(explainFiling('40-F')).toContain('Canadian');
    expect(explainFiling('10-K')).toMatch(/^The 10-K is the annual report/);
  });
});

describe('downside card', () => {
  it('shows the latest year and the three falls with the headroom lines', () => {
    const d = p.downside!;
    const html = renderToString(<DownsideCard downside={d} />);
    expect(html).toContain('If operating profit falls');
    for (const pct of ['−10%', '−20%', '−30%']) expect(html).toContain(pct);
    expect(html).toContain(String(d.year));
    for (const line of d.lines) expect(html).toContain(line);
  });
});

describe('one-off items card', () => {
  it('shows profit and the ratios with and without the item, and says the ratings use reported figures', () => {
    const html = renderToString(
      <OneOffCard
        oneOffs={{
          year: 2025,
          headline: 'The 2025 operating profit includes a $9.7bn gain from selling assets.',
          meaning: ['A sale happens once.'],
          repeats: ['Large sale gains also appeared in 2022 and 2023.'],
          rows: [
            { key: 'ebit', label: 'Operating profit', reported: { display: '$4.3bn', rating: 'n/a' }, without: { display: '-$5.4bn', rating: 'n/a' } },
            { key: 'ebit_interest', label: 'Interest cover', reported: { display: '1.5x', rating: 'weak' }, without: { display: 'Not covered', rating: 'weak' } },
          ],
        }}
      />,
    );
    for (const text of ['One-off items in profit', '$9.7bn gain', 'As reported', 'Without', '1.5×', 'Not covered', 'A sale happens once.', '2022 and 2023', 'use the reported figures'])
      expect(html).toContain(text);
  });
});

describe('chart ticks', () => {
  it('uses round steps that cover the data', () => {
    expect(niceTicks(0.3, 1.25)).toEqual([0.25, 0.5, 0.75, 1, 1.25]);
    expect(niceTicks(-9.2, 10)).toEqual([-10, -5, 0, 5, 10]);
    expect(niceTicks(1, 1)).toEqual([0, 0.5, 1, 1.5, 2]);
  });
});

describe('altman check next', () => {
  it('lists the figures to look at next for a grey-zone score', () => {
    const html = renderToString(<AltmanSection profile={p} />);
    expect(html).toContain('Check next');
    for (const c of p.altman!.check_next!) expect(html).toContain(c.label);
  });
});
