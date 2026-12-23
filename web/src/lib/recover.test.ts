import { readFileSync } from 'node:fs';
import { beforeEach, describe, expect, it, vi } from 'vitest';

/** The recovery script sits inside index.html, because it has to work when no other script loads. */
const html = readFileSync(new URL('../../index.html', import.meta.url), 'utf8');
const script = /<script>([\s\S]*?)<\/script>/.exec(html)![1];
const ORIGIN = 'https://site.example';

type Handler = (e: unknown) => void;

/** One page load: runs the script against a stand-in browser that shares `store` between loads. */
function load(store: Map<string, string> | null, { onLine = true, links = [] as object[] } = {}) {
  const on: Record<string, Handler> = {};
  const shown: string[] = [];
  const reload = vi.fn();
  const element = () => ({ style: {}, setAttribute() {}, appendChild() {}, set textContent(t: string) { shown.push(t); } });
  const storage = {
    getItem: (k: string) => { if (!store) throw new Error('blocked'); return store.get(k) ?? null; },
    setItem: (k: string, v: string) => { if (!store) throw new Error('blocked'); store.set(k, v); },
  };
  new Function('window', 'document', 'location', 'navigator', 'sessionStorage', script)(
    { addEventListener: (t: string, h: Handler) => (on[t] = h) },
    { body: { appendChild() {} }, createElement: element, querySelectorAll: () => links },
    { origin: ORIGIN, reload },
    { onLine },
    storage,
  );
  return { fail: (target: object) => on.error({ target }), chunk: () => on['vite:preloadError']({}), loaded: () => on.load({}), shown, reload };
}

const main = { tagName: 'SCRIPT', src: `${ORIGIN}/assets/index-abc.js` };

describe('recovering when the site is mid-update', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2026-12-24T03:00:00Z'));
  });

  it('reloads quickly the first time, then waits longer between tries', () => {
    const store = new Map<string, string>();
    const a = load(store);
    a.fail(main);
    expect(a.shown[0]).toContain('updating');
    vi.advanceTimersByTime(500);
    expect(a.reload).toHaveBeenCalledTimes(1);
    const b = load(store);
    b.fail(main);
    vi.advanceTimersByTime(4900);
    expect(b.reload).not.toHaveBeenCalled();
    vi.advanceTimersByTime(100);
    expect(b.reload).toHaveBeenCalledTimes(1);
  });

  it('stops after three minutes and offers a button, so it can never loop for ever', () => {
    const store = new Map<string, string>();
    let loads = 0;
    for (;;) {
      const page = load(store);
      page.fail(main);
      vi.advanceTimersByTime(5000);
      loads += 1;
      if (!page.reload.mock.calls.length) {
        expect(page.shown).toEqual(['This page didn’t load properly.', 'Reload']);
        break;
      }
      expect(loads).toBeLessThan(60);
    }
  });

  it('handles a page loaded on demand, and only once per load', () => {
    const p = load(new Map());
    p.chunk();
    p.fail(main);
    vi.advanceTimersByTime(10_000);
    expect(p.reload).toHaveBeenCalledTimes(1);
  });

  it('notices a stylesheet that is missing or empty, and leaves a good one alone', () => {
    const href = `${ORIGIN}/assets/index-abc.css`;
    const good = { href, sheet: { cssRules: [{}] } };
    for (const [bad, reloads] of [[{ href, sheet: null }, 1], [{ href, sheet: { cssRules: [] } }, 1], [good, 0]] as const) {
      const p = load(new Map(), { links: [good, bad] });
      p.loaded();
      vi.advanceTimersByTime(10_000);
      expect(p.reload).toHaveBeenCalledTimes(reloads);
    }
  });

  it('ignores errors that aren’t our own scripts or styles', () => {
    const p = load(new Map());
    p.fail({ tagName: 'SCRIPT', src: 'https://elsewhere.example/assets/x.js' });
    p.fail({ tagName: 'IMG', src: `${ORIGIN}/assets/logo.svg` });
    p.fail({}); // an ordinary script error: the target is the window
    vi.advanceTimersByTime(10_000);
    expect(p.shown).toEqual([]);
    expect(p.reload).not.toHaveBeenCalled();
  });

  it('never reloads by itself when offline or when it can’t count its tries', () => {
    for (const p of [load(new Map(), { onLine: false }), load(null)]) {
      p.fail(main);
      vi.advanceTimersByTime(10_000);
      expect(p.reload).not.toHaveBeenCalled();
      expect(p.shown).toContain('Reload');
    }
  });
});
