import { renderToString } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import zgvb from '../fixtures/zgvb.json';
import zqry from '../fixtures/zqry.json';
import { asReit, withoutRiskProfile } from '../mock/mockApi';
import type { CompanyProfile } from '../types';
import { CompanyNotices } from './CompanyNotices';
import { SnapshotCard } from './SnapshotCard';
import { WaitlistPanel } from './WaitlistPanel';

const qry = zqry as unknown as CompanyProfile;
const gvb = zgvb as unknown as CompanyProfile;

const snapshot = (p: CompanyProfile) =>
  renderToString(
    <MemoryRouter>
      <SnapshotCard profile={p} />
    </MemoryRouter>,
  );

describe('financial risk profile card', () => {
  it('leads with the profile label, the six-step scale and its basis', () => {
    const html = snapshot(qry);
    expect(html).toContain('>Financial risk profile</p>');
    expect(html).toContain('Highly leveraged');
    // Scale is one accessible image naming the level, and the pre-adjustment level.
    expect(html).toMatch(/role="img" aria-label="Financial risk profile: level 6 of 6, Highly leveraged\. Level 5, Aggressive, before adjustments\./);
    expect(html).toContain('Debt / EBITDA');
    expect(html).toContain('Operating cash flow / debt');
    expect(html).toContain('17%');
    expect(html).toContain('One level weaker: tight liquidity.');
    expect(html).toContain('not a credit rating');
    // Colour follows overall (weak).
    expect(html).toContain('text-weak');
  });

  it('falls back to strong / adequate / weak when there is no profile', () => {
    const html = snapshot(withoutRiskProfile(qry));
    expect(html).not.toContain('>Financial risk profile</p>');
    expect(html).toMatch(/>Weak</);
  });

  it('leaves financial companies not rated', () => {
    const html = snapshot(gvb);
    expect(html).not.toContain('>Financial risk profile</p>');
    expect(html).toContain('Not rated');
  });
});

describe('company notices', () => {
  it('shows the REIT sector note as information, not a warning', () => {
    const p = asReit(qry);
    const html = renderToString(<CompanyNotices profile={p} />);
    expect(html).toContain('Sector note: REIT');
    expect(html).toContain(p.sector_note);
    expect(html).toContain('bg-surface-2');
    expect(html).not.toContain('bg-adequate-soft');
    expect(html).not.toContain('Financial company');
  });

  it('shows the caveat for financial companies', () => {
    const html = renderToString(<CompanyNotices profile={gvb} />);
    expect(html).toContain('Financial company');
    expect(html).not.toContain('Sector note');
  });

  it('renders nothing for an ordinary company', () => {
    expect(renderToString(<CompanyNotices profile={qry} />)).toBe('');
  });
});

describe('waitlist panel', () => {
  it('links out when a URL is set and is empty otherwise', () => {
    const html = renderToString(<WaitlistPanel url="https://example.com/w" />);
    expect(html).toContain('AI credit notes are coming.');
    expect(html).toContain('rel="noopener noreferrer"');
    expect(renderToString(<WaitlistPanel url={null} />)).toBe('');
  });
});
