// Mock API used when VITE_MOCK=1. Loaded only through dynamic import, so the
// fixtures never reach the production bundle.
import { ApiError } from '../lib/api';
import type {
  Commentary,
  CommentaryRequest,
  CompanyProfile,
  FeaturedCompany,
  FeaturedResponse,
  Health,
  PracticeCase,
  PracticeIndex,
  ScreenFile,
  SearchResponse,
} from '../types';

const delay = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

const DEMO: FeaturedCompany[] = [
  { ticker: 'ZHAL', name: 'Halberd Industrial Corp', cik: 9900001, sector: 'Industrials', story: 'Steady, conservatively financed machinery maker.' },
  { ticker: 'ZCIR', name: 'Cirrus Cloudworks Inc', cik: 9900002, sector: 'Information Technology', story: 'Fast-growing software company that turned profitable; net cash.' },
  { ticker: 'ZMRL', name: 'Marlowe Department Stores Inc', cik: 9900003, sector: 'Consumer Discretionary', story: 'Thin-margin retailer carrying more debt as sales stall.' },
  { ticker: 'ZQRY', name: 'Quarry Ridge Materials Co', cik: 9900004, sector: 'Materials', story: 'Once-strong materials business in slow decline; margins halving.' },
  { ticker: 'ZOST', name: 'Ostrander Auto Parts Inc', cik: 9900005, sector: 'Consumer Discretionary', story: 'Distressed parts supplier: shrinking, loss-making, over-borrowed.' },
  { ticker: 'ZPIN', name: 'Pinecrest Brands Inc', cik: 9900006, sector: 'Consumer Staples', story: 'Highly profitable brand owner whose buybacks pushed book equity negative.' },
  { ticker: 'ZLRK', name: 'Larkspur Medical Devices Inc', cik: 9900007, sector: 'Health Care', story: 'Healthy device maker with awkward XBRL tagging (fallbacks, restatement, two share classes).' },
  { ticker: 'ZGVB', name: 'Granite Valley Bancorp', cik: 9900008, sector: 'Financials', story: 'Regional bank: shown to illustrate the financial-company caveat.' },
];

/** Mock-only tickers for checking the REIT note and the no-risk-profile fallback. */
const EXTRA: FeaturedCompany[] = [
  { ticker: 'ZREIT', name: 'Redwood Harbor Realty Trust', cik: 9900091, sector: 'Real Estate', story: 'Mock REIT (materials figures) to show the sector note.' },
  { ticker: 'ZNOPROF', name: 'Quarry Ridge (no risk profile)', cik: 9900092, sector: 'Materials', story: 'Mock of the older strong/adequate/weak fallback.' },
];

export async function mockHealth(): Promise<Health> {
  await delay(100);
  return { mode: 'demo', offline: false, ai: { available: true, model: 'mock-model' }, user_agent_set: true, version: 'mock' };
}

export async function mockSearch(q: string, limit: number): Promise<SearchResponse> {
  await delay(120);
  const needle = q.trim().toLowerCase();
  const results = [...DEMO, ...EXTRA].filter((c) => c.ticker.toLowerCase().startsWith(needle) || c.name.toLowerCase().includes(needle))
    .slice(0, limit)
    .map(({ ticker, name, cik }) => ({ ticker, name, cik, demo: true }));
  return { results };
}

export async function mockFeatured(): Promise<FeaturedResponse> {
  await delay(200);
  return { companies: DEMO };
}

export async function mockCompany(ticker: string, asOf?: string): Promise<CompanyProfile> {
  await delay(500);
  const t = ticker.toUpperCase();
  // Handy tickers for checking the error states.
  if (t === 'NOPE') throw new ApiError('not_found', `No SEC registrant found for ticker ${t}.`, 404);
  if (t === 'NOUA') throw new ApiError('user_agent_missing', 'Live mode needs a contact User-Agent for SEC EDGAR.', 400);
  const mod = t === 'ZGVB' ? await import('../fixtures/zgvb.json') : await import('../fixtures/zqry.json');
  const profile = structuredClone(mod.default) as unknown as CompanyProfile;
  if (asOf) profile.as_of = asOf;
  if (t === 'ZREIT') return asReit(profile);
  if (t === 'ZNOPROF') return withoutRiskProfile(profile);
  return profile;
}

/** No demo REIT exists, so dress the materials sample up as one to show the sector note. */
export function asReit(p: CompanyProfile): CompanyProfile {
  return {
    ...p,
    ticker: 'ZREIT',
    name: 'Redwood Harbor Realty Trust',
    sic: 6798,
    sic_description: 'Real estate investment trusts',
    sector: 'Real Estate',
    reit: true,
    sector_note:
      'This is a REIT. REITs pay out most of their income and fund growth with debt, so leverage runs higher than for other companies. Funds from operations (FFO) is not tagged in 10-K data, so it is not used here.',
  };
}

/** The older fallback: no risk profile (e.g. no debt tag), rated strong/adequate/weak directly. */
export function withoutRiskProfile(p: CompanyProfile): CompanyProfile {
  return {
    ...p,
    ticker: 'ZNOPROF',
    snapshot: {
      ...p.snapshot,
      risk_profile: null,
      headline: 'Weak credit profile: high leverage, adequate interest cover, tight liquidity, moderate profitability.',
    },
  };
}

let draftCount = 0;

export async function mockCommentary(ticker: string, body: CommentaryRequest): Promise<Commentary> {
  await delay(1500);
  draftCount += 1;
  const t = ticker.toUpperCase();
  if (t === 'ZGVB') {
    return {
      source: 'rules',
      model: null,
      generated_at: new Date().toISOString(),
      cached: false,
      summary: 'Granite Valley Bancorp is a financial company, so operating-company ratios are shown for reference only.',
      strengths: ['Free cash flow is 28.1% of debt: could repay debt quickly, improving over 3 years.'],
      risks: ['EBIT covers interest 1.9x: thin interest cover, stable over 3 years.'],
      trend: 'Revenue grew 8.4% on the prior year, a steady pace.',
      questions: ['What is the deposit mix and how rate-sensitive is it?', 'How are capital ratios trending against regulatory minimums?'],
      notice: 'AI commentary is off because no ANTHROPIC_API_KEY is set. This note is assembled from the ratio readings.',
      error: null,
      review_note: 'Drafted from the filing figures above. Review before use.',
      figure_check: null,
    };
  }
  return {
    source: 'claude',
    model: 'mock-model',
    generated_at: new Date().toISOString(),
    cached: !body.refresh && draftCount > 1,
    summary:
      'Quarry Ridge Materials is a once-solid materials producer whose credit profile has weakened steadily over the past decade. Revenue has fallen for six straight years and EBITDA margin has compressed from 27.0% to 17.0%, while total debt rose to $3.2bn. Leverage of 4.1x EBITDA and cash covering only 0.7x of near-term maturities point to rising refinancing risk.',
    strengths: [
      'Still profitable at the operating level, with a 9.0% operating margin.',
      'EBITDA covers interest 4.0x, adequate for now.',
      'Current ratio of 1.3x shows no immediate working-capital squeeze.',
    ],
    risks: [
      'Debt / EBITDA of 4.1x is above the 4.0x weak threshold and still rising.',
      'Cash of $318m covers only 0.7x of the $484m due within a year.',
      'Free cash flow has fallen to 6.8% of debt, leaving little room to deleverage.',
    ],
    trend: 'Every core ratio has deteriorated for at least three years; Altman Z\'\' has slipped from Safe into the Grey zone (2.17).',
    questions: [
      'What is the maturity profile of the $3.2bn debt, and are refinancing terms agreed?',
      'Is the revenue decline volume- or price-driven, and is it expected to stabilise?',
      'Are there plans to cut capex or dividends to protect cash flow?',
    ],
    notice: null,
    error: null,
    review_note: 'Drafted from the filing figures above. Review before use.',
    figure_check: body.refresh ? { checked: 14, unmatched: ['9.7', '-$2,135m'] } : { checked: 14, unmatched: [] },
  };
}

export async function mockCases(): Promise<PracticeIndex> {
  await delay(200);
  return (await import('../fixtures/cases-index.json')).default as PracticeIndex;
}

/** Every id opens the same fixture case (c1), renamed, so the list can be clicked through. */
export async function mockCase(id: string): Promise<PracticeCase> {
  await delay(300);
  const index = await mockCases();
  const row = index.cases.find((c) => c.id === id);
  if (!row) throw new ApiError('not_found', `There is no practice case ${id}.`, 404);
  const c = structuredClone((await import('../fixtures/case-c1.json')).default) as unknown as PracticeCase;
  return { ...c, ...row };
}

export async function mockScreen(): Promise<ScreenFile> {
  await delay(200);
  return (await import('../fixtures/screen.json')).default as ScreenFile;
}
