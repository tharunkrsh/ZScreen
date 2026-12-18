import { renderToString } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import zgvb from '../fixtures/zgvb.json';
import zqry from '../fixtures/zqry.json';
import type { CompanyProfile } from '../types';
import { TalkingPointsCard, talkingPointsText } from './TalkingPointsCard';

const qry = zqry as unknown as CompanyProfile;
const gvb = zgvb as unknown as CompanyProfile;

describe('interview talking points', () => {
  it('shows both sides, the trend and questions, but no verdict', () => {
    const html = renderToString(<TalkingPointsCard profile={qry} />);
    expect(html).toContain('Interview talking points');
    expect(html).toContain('For lending');
    expect(html).toContain('Against lending');
    expect(html).toContain('Questions to ask management');
    expect(html).toContain('the call is yours');
    expect(html).toContain(qry.talking_points!.against[0].slice(0, 20));
  });

  it('is hidden for financial companies', () => {
    expect(gvb.talking_points).toBeNull();
    expect(renderToString(<TalkingPointsCard profile={gvb} />)).toBe('');
  });

  it('copies as plain text with every section and the caveat', () => {
    const text = talkingPointsText(qry.talking_points!, qry.name, qry.ticker);
    expect(text.split('\n')[0]).toBe('Quarry Ridge Materials Co (ZQRY): interview talking points');
    for (const h of ['For lending', 'Against lending', 'Trend', 'Questions to ask management']) expect(text).toContain(h);
    expect(text).toContain('not a credit rating');
  });
});
