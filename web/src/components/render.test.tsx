import { renderToString } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import zgvb from '../fixtures/zgvb.json';
import zqry from '../fixtures/zqry.json';
import type { CompanyProfile } from '../types';
import { AltmanSection } from './AltmanSection';
import { CommentaryCard } from './CommentaryCard';
import { CompanyHeader } from './CompanyHeader';
import { FinancialsTable } from './FinancialsTable';
import { MetricsSection } from './MetricsSection';
import { SnapshotCard } from './SnapshotCard';
import { WarningsList } from './WarningsList';

// Smoke test: every company-page section renders both sample profiles without throwing.
function renderAll(p: CompanyProfile): string {
  return renderToString(
    <MemoryRouter>
      <CompanyHeader profile={p} asOfParam={null} onAsOfChange={() => undefined} />
      <SnapshotCard profile={p} />
      <CommentaryCard ticker={p.ticker} companyName={p.name} asOf={null} />
      <MetricsSection profile={p} />
      <AltmanSection profile={p} />
      <FinancialsTable years={p.years} />
      <WarningsList profile={p} />
    </MemoryRouter>,
  );
}

describe('company page sections', () => {
  it('renders an operating company', () => {
    const html = renderAll(zqry as unknown as CompanyProfile);
    expect(html).toContain('Quarry Ridge Materials Co');
    expect(html).toContain('Grey zone');
    expect(html).toContain('4.1x');
    expect(html).toContain('Working capital / total assets');
  });
  it('renders a financial company without Altman', () => {
    const html = renderAll(zgvb as unknown as CompanyProfile);
    expect(html).toContain('Granite Valley Bancorp');
    expect(html).toContain('Not rated');
    expect(html).not.toContain('over time');
  });
});
