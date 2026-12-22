import type {
  ApiErrorBody,
  Commentary,
  CommentaryRequest,
  CompanyProfile,
  FeaturedResponse,
  Health,
  PracticeCase,
  PracticeIndex,
  ScreenFile,
  SearchResponse,
} from '../types';

import { ApiError } from './apiError';
import { IS_MOCK as MOCK, IS_STATIC as STATIC } from './env';

export { ApiError };

function isErrorBody(x: unknown): x is ApiErrorBody {
  return typeof x === 'object' && x !== null && 'detail' in x;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, {
      ...init,
      headers: { Accept: 'application/json', ...(init?.body ? { 'Content-Type': 'application/json' } : {}) },
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err;
    throw new ApiError('network', 'Could not reach the ZScreen server. Check that it is running, then try again.', 0);
  }
  if (res.ok) return (await res.json()) as T;

  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    // Non-JSON error page; fall through to a generic message.
  }
  if (isErrorBody(body)) {
    const d = body.detail;
    if (typeof d === 'string') throw new ApiError(res.status === 404 ? 'not_found' : 'http_error', d, res.status);
    if (d && typeof d === 'object' && 'message' in d) throw new ApiError(d.code, d.message, res.status);
  }
  throw new ApiError('http_error', `The server answered ${res.status} ${res.statusText}.`.trim(), res.status);
}

function staticData() {
  // Static site: pre-built JSON under /data. Loaded on demand so the server build stays lean.
  return import('./staticApi');
}

function mock() {
  // Dynamic import keeps fixtures out of the production bundle.
  return import('../mock/mockApi');
}

export async function getHealth(): Promise<Health> {
  if (STATIC) return (await staticData()).staticHealth();
  if (MOCK) return (await mock()).mockHealth();
  return request<Health>('/api/health');
}

export async function searchCompanies(q: string, limit = 8, signal?: AbortSignal): Promise<SearchResponse> {
  if (STATIC) return (await staticData()).staticSearch(q, limit);
  if (MOCK) return (await mock()).mockSearch(q, limit);
  const params = new URLSearchParams({ q, limit: String(limit) });
  return request<SearchResponse>(`/api/search?${params.toString()}`, signal ? { signal } : undefined);
}

export async function getFeatured(): Promise<FeaturedResponse> {
  if (STATIC) return (await staticData()).staticFeatured();
  if (MOCK) return (await mock()).mockFeatured();
  return request<FeaturedResponse>('/api/featured');
}

export async function getCompany(ticker: string, asOf?: string): Promise<CompanyProfile> {
  // The static site has one snapshot per company, so as_of is ignored there.
  if (STATIC) return (await staticData()).staticCompany(ticker);
  if (MOCK) return (await mock()).mockCompany(ticker, asOf);
  const qs = asOf ? `?${new URLSearchParams({ as_of: asOf }).toString()}` : '';
  return request<CompanyProfile>(`/api/company/${encodeURIComponent(ticker)}${qs}`);
}

export async function getScreen(): Promise<ScreenFile> {
  if (STATIC) return (await staticData()).staticScreen();
  if (MOCK) return (await mock()).mockScreen();
  return request<ScreenFile>('/api/screen');
}

export async function getCases(): Promise<PracticeIndex> {
  if (STATIC) return (await staticData()).staticCases();
  if (MOCK) return (await mock()).mockCases();
  return request<PracticeIndex>('/api/cases');
}

export async function getCase(id: string): Promise<PracticeCase> {
  if (STATIC) return (await staticData()).staticCase(id);
  if (MOCK) return (await mock()).mockCase(id);
  return request<PracticeCase>(`/api/cases/${encodeURIComponent(id)}`);
}

export async function draftCommentary(ticker: string, body: CommentaryRequest): Promise<Commentary> {
  if (STATIC) throw new ApiError('unavailable', 'AI commentary is not available on this site.', 0);
  if (MOCK) return (await mock()).mockCommentary(ticker, body);
  return request<Commentary>(`/api/company/${encodeURIComponent(ticker)}/commentary`, {
    method: 'POST',
    body: JSON.stringify(body),
  });
}

/** Friendly title and guidance for each error code. */
export function describeError(err: unknown): { title: string; message: string; hint?: string } {
  if (err instanceof ApiError) {
    switch (err.code) {
      case 'not_found':
        return {
          title: 'Company not found',
          message: err.message,
          hint: 'Check the ticker, or search by company name instead.',
        };
      case 'not_covered':
        return {
          title: 'Not covered yet',
          message: err.message,
          hint: 'Search for another company.',
        };
      case 'offline_not_cached':
        return {
          title: 'Not available offline',
          message: err.message,
          hint: 'ZScreen is running offline and has no saved copy of this company. Go online and open it once to cache it.',
        };
      case 'user_agent_missing':
        return {
          title: 'SEC contact details needed',
          message: err.message,
          hint: 'The SEC asks every client to identify itself. Add a line such as ZSCREEN_USER_AGENT="Your Name your.email@example.com" to the .env file in the ZScreen folder, then restart the server.',
        };
      case 'edgar_error':
        return {
          title: 'SEC EDGAR did not respond as expected',
          message: err.message,
          hint: 'This is usually temporary. Wait a moment and try again.',
        };
      case 'network':
        return { title: 'Server not reachable', message: err.message };
      default:
        return { title: 'Something went wrong', message: err.message };
    }
  }
  return { title: 'Something went wrong', message: err instanceof Error ? err.message : String(err) };
}
