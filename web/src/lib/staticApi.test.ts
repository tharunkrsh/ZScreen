import { describe, expect, it } from 'vitest';
import { ApiError } from './apiError';
import { rankSearch, readStaticJson } from './staticApi';
import type { StaticSearchIndex } from '../types';

const ROWS: StaticSearchIndex['companies'] = [
  ['HALX', 'Halx Holdings', 1],
  ['HAL', 'Halliburton Co', 2],
  ['HALO', 'Halozyme Therapeutics', 3],
  ['HA', 'Hawaiian Holdings', 4],
  ['ZHAL', 'Halberd Industrial Corp', 5],
  ['AHAL', 'Big Halibut Foods', 6],
  ['HAL.B', 'Halliburton Co class B', 2],
  ['XYZ', 'Shall Partners', 7],
];

describe('static search ranking', () => {
  it('puts the exact ticker first, then shorter ticker prefixes, then names', () => {
    const r = rankSearch(ROWS, 'hal', 10).map((x) => x.ticker);
    // HAL exact; HALX and HALO are prefixes (HAL.B shares HAL's CIK, so it's dropped);
    // then names: those starting with "hal" first, then the rest, shorter names first.
    expect(r).toEqual(['HAL', 'HALX', 'HALO', 'ZHAL', 'XYZ', 'AHAL']);
  });

  it('orders name matches by starts-with, then length', () => {
    const r = rankSearch(ROWS, 'holdings', 10).map((x) => x.ticker);
    expect(r).toEqual(['HALX', 'HA']);
  });

  it('caps at the limit and ignores blank queries', () => {
    expect(rankSearch(ROWS, 'hal', 2)).toHaveLength(2);
    expect(rankSearch(ROWS, '   ', 5)).toEqual([]);
  });

  it('passes the demo flag through', () => {
    expect(rankSearch(ROWS, 'HAL', 1, true)[0]).toEqual({ ticker: 'HAL', name: 'Halliburton Co', cik: 2, demo: true });
  });
});

describe('static file reads', () => {
  const read = (res: Response) => readStaticJson<unknown>(res, 'missing');

  it('treats an HTML fallback page with status 200 as not found', async () => {
    const res = new Response('<!doctype html><html><body>app</body></html>', {
      status: 200,
      headers: { 'content-type': 'text/html; charset=utf-8' },
    });
    await expect(read(res)).rejects.toMatchObject({ code: 'not_found' });
  });

  it('treats HTML served with a JSON-ish type, or broken JSON, as not found', async () => {
    await expect(read(new Response('  <html></html>', { status: 200 }))).rejects.toBeInstanceOf(ApiError);
    await expect(read(new Response('{"ticker":', { status: 200, headers: { 'content-type': 'application/json' } }))).rejects.toMatchObject({
      code: 'not_found',
    });
  });

  it('treats 404 as not found and returns JSON otherwise', async () => {
    await expect(read(new Response('nope', { status: 404 }))).rejects.toMatchObject({ code: 'not_found' });
    await expect(read(new Response('{"a":1}', { status: 200, headers: { 'content-type': 'application/json' } }))).resolves.toEqual({ a: 1 });
  });
});

describe('foreign filers', () => {
  it('turns a not_covered page into a not_covered error with its reason', async () => {
    const { staticCompany } = await import('./staticApi');
    const stub = { ticker: 'ABRD', cik: 77, name: 'Abroad SA', status: 'not_covered',
      reason: 'Files a 20-F with the SEC, not a 10-K. Foreign filers are not covered yet.', form: '20-F', years: [] };
    const orig = globalThis.fetch;
    globalThis.fetch = (async () => new Response(JSON.stringify(stub), { status: 200, headers: { 'content-type': 'application/json' } })) as typeof fetch;
    try {
      await expect(staticCompany('abrd')).rejects.toMatchObject({ code: 'not_covered', message: stub.reason });
    } finally {
      globalThis.fetch = orig;
    }
  });
});
