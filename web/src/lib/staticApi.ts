// Data access for the static site build: pre-built JSON files under /data instead of the API.
import type {
  CompanyProfile,
  FeaturedResponse,
  Health,
  SearchResponse,
  SearchResult,
  PracticeCase,
  PracticeIndex,
  ScreenFile,
  StaticMeta,
  StaticSearchIndex,
} from '../types';
import { ApiError } from './apiError';

const ROOT = `${import.meta.env.BASE_URL ?? '/'}data/`;

/**
 * Read a static JSON response. Missing files come back as 404, or as the host's
 * index.html with status 200, so anything that isn't JSON counts as not found.
 */
export async function readStaticJson<T>(res: Response, notFoundMessage: string): Promise<T> {
  if (res.status === 404 || res.status === 410) throw new ApiError('not_found', notFoundMessage, 404);
  if (!res.ok) throw new ApiError('http_error', `The data file could not be loaded (${res.status}).`, res.status);
  const type = res.headers.get('content-type') ?? '';
  const text = await res.text();
  const trimmed = text.trimStart();
  if (/html/i.test(type) || trimmed.startsWith('<')) throw new ApiError('not_found', notFoundMessage, 404);
  try {
    return JSON.parse(text) as T;
  } catch {
    throw new ApiError('not_found', notFoundMessage, 404);
  }
}

async function getStatic<T>(path: string, notFoundMessage: string): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${ROOT}${path}`, { headers: { Accept: 'application/json' } });
  } catch {
    throw new ApiError('network', 'Could not load ZScreen data. Check your connection and try again.', 0);
  }
  return readStaticJson<T>(res, notFoundMessage);
}

// Fetched once per page load, then kept in memory. A failed fetch is retried next time.
let metaPromise: Promise<StaticMeta> | null = null;
let indexPromise: Promise<StaticSearchIndex> | null = null;

function loadMeta(): Promise<StaticMeta> {
  metaPromise ??= getStatic<StaticMeta>('meta.json', 'The site data is missing (meta.json).').catch((err: unknown) => {
    metaPromise = null;
    throw err;
  });
  return metaPromise;
}

function loadIndex(): Promise<StaticSearchIndex> {
  indexPromise ??= getStatic<StaticSearchIndex>('search.json', 'The search index is missing (search.json).').catch((err: unknown) => {
    indexPromise = null;
    throw err;
  });
  return indexPromise;
}

/**
 * Same ranking as the server's /api/search: exact ticker, then ticker prefixes (shorter first),
 * then names containing the query (names starting with it first, then shorter names).
 * Deduplicated by CIK and capped at `limit`.
 */
export function rankSearch(rows: StaticSearchIndex['companies'], q: string, limit: number, demo = false): SearchResult[] {
  const query = q.trim();
  if (!query) return [];
  const qu = query.toUpperCase();
  const ql = query.toLowerCase();
  const exact: StaticSearchIndex['companies'] = [];
  const prefix: StaticSearchIndex['companies'] = [];
  const nameHit: StaticSearchIndex['companies'] = [];
  for (const row of rows) {
    const [ticker, name] = row;
    if (ticker === qu) exact.push(row);
    else if (ticker.startsWith(qu)) prefix.push(row);
    else if (name.toLowerCase().includes(ql)) nameHit.push(row);
  }
  prefix.sort((a, b) => a[0].length - b[0].length);
  nameHit.sort((a, b) => {
    const sa = a[1].toLowerCase().startsWith(ql) ? 0 : 1;
    const sb = b[1].toLowerCase().startsWith(ql) ? 0 : 1;
    return sa - sb || a[1].length - b[1].length;
  });
  const seen = new Set<number>();
  const out: SearchResult[] = [];
  for (const [ticker, name, cik] of [...exact, ...prefix, ...nameHit]) {
    if (seen.has(cik)) continue;
    seen.add(cik);
    out.push({ ticker, name, cik, demo });
    if (out.length >= limit) break;
  }
  return out;
}

export async function staticHealth(): Promise<Health> {
  const meta = await loadMeta();
  return {
    mode: meta.demo ? 'demo' : 'live',
    offline: false,
    ai: { available: false, model: null },
    user_agent_set: true,
    version: meta.version,
    static: true,
    built_at: meta.built_at,
  };
}

export async function staticSearch(q: string, limit: number): Promise<SearchResponse> {
  const [index, meta] = await Promise.all([loadIndex(), loadMeta().catch(() => null)]);
  return { results: rankSearch(index.companies, q, limit, meta?.demo ?? false) };
}

export function staticFeatured(): Promise<FeaturedResponse> {
  return getStatic<FeaturedResponse>('featured.json', 'No featured companies are available.');
}

export async function staticCompany(ticker: string): Promise<CompanyProfile> {
  const t = ticker.trim().toUpperCase();
  const p = await getStatic<CompanyProfile>(
    `company/${encodeURIComponent(t)}.json`,
    `ZScreen has no data for ${t}. It may not file 10-Ks with the SEC, or it isn't in this build yet.`,
  );
  // Foreign filers (20-F / 40-F) have a small page so search finds them; it says why there's no data.
  if (p.status === 'not_covered') throw new ApiError('not_covered', p.reason, 404);
  return p;
}

export function staticCases(): Promise<PracticeIndex> {
  return getStatic<PracticeIndex>('cases/index.json', 'No practice cases are available.');
}

export function staticCase(id: string): Promise<PracticeCase> {
  return getStatic<PracticeCase>(`cases/${encodeURIComponent(id)}.json`, `There is no practice case ${id}.`);
}

let screenPromise: Promise<ScreenFile> | null = null;

/** Fetched once per page load, so going back to the results is instant. */
export function staticScreen(): Promise<ScreenFile> {
  screenPromise ??= getStatic<ScreenFile>('screen.json', 'The company list is missing (screen.json).').catch((err: unknown) => {
    screenPromise = null;
    throw err;
  });
  return screenPromise;
}
