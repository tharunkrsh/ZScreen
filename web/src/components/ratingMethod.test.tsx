import { renderToString } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import zqry from '../fixtures/zqry.json';
import { withoutRiskProfile } from '../mock/mockApi';
import type { CompanyProfile } from '../types';
import RatingMethod from './RatingMethod';

const qry = zqry as unknown as CompanyProfile;
const show = (p: CompanyProfile) => renderToString(<RatingMethod profile={p} />).replace(/<!-- -->/g, '');
/** The LaTeX source KaTeX keeps beside each formula. */
const formulas = (html: string) => [...html.matchAll(/<annotation encoding="application\/x-tex">(.*?)<\/annotation>/g)].map((m) => m[1]);

describe('how the rating is worked out', () => {
  it('fills the formulas with this company’s figures', () => {
    const html = show(qry);
    const risk = qry.snapshot.risk_profile!;
    const [debt, cash, level] = formulas(html);
    expect(debt).toContain(`= ${risk.basis[0]!.display.replace('x', '')}\\times`);
    expect(cash).toContain('= 17\\%');
    expect(level).toContain(`\\frac{${risk.basis[0]!.level} + ${risk.basis[1]!.level}}{2} \\right\\rceil = ${risk.base_level}`);
    expect(html).not.toContain('katex-error');
    expect(html).toContain('This company: level 6, Weak.');
  });

  it('lists the six bands', () => {
    const html = show(qry);
    for (const band of ['below 1.5×', '1.5–2×', '4–5×', 'above 5×', 'above 60%', '45–60%', '12–20%', 'below 12%']) expect(html).toContain(band);
  });

  it('leaves words such as "no debt" out of the formulas', () => {
    const risk = qry.snapshot.risk_profile!;
    const p = { ...qry, snapshot: { ...qry.snapshot, risk_profile: { ...risk, basis: [{ ...risk.basis[0]!, display: 'negative EBITDA' }] } } };
    const html = show(p);
    expect(formulas(html)[0]).toBe('\\frac{\\text{Debt}}{\\text{EBITDA}}');
    expect(html).toContain('Here: negative EBITDA, so level');
    expect(html).toContain('Only one ratio could be measured');
  });

  it('explains the average when debt isn’t reported', () => {
    expect(formulas(show(withoutRiskProfile(qry)))).toEqual(['\\text{Score} = \\frac{1.5L + 1.5C + Q + P + F}{6}']);
  });
});
