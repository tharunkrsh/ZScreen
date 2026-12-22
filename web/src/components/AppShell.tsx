import { Link, Outlet, useLocation } from 'react-router-dom';
import { useHealth } from '../lib/health';
import { SearchBox } from './SearchBox';
import { FEEDBACK_URL } from '../lib/env';
import { formatDate } from '../lib/format';
import { ShortcutsPanel, useShortcuts } from './Shortcuts';

function Wordmark() {
  return (
    <Link to="/" className="flex shrink-0 items-center gap-2 rounded-md text-ink" aria-label="ZScreen home">
      <svg width="26" height="26" viewBox="0 0 32 32" aria-hidden="true">
        <rect width="32" height="32" rx="7" fill="var(--accent)" />
        <path d="M9 10h14l-14 12h14" fill="none" stroke="var(--accent-ink)" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <span className="display-mono hidden font-serif text-xl font-semibold tracking-tight min-[480px]:inline">ZScreen</span>
    </Link>
  );
}

export function AppShell() {
  const health = useHealth();
  const { pathname } = useLocation();
  const onHome = pathname === '/';
  const { helpOpen, setHelpOpen } = useShortcuts();

  return (
    <div className="flex min-h-screen flex-col">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-surface focus:px-3 focus:py-2 focus:shadow-lg"
      >
        Skip to content
      </a>
      {health?.mode === 'demo' && (
        <div className="no-print border-b border-adequate/30 bg-adequate-soft text-center text-[0.8125rem] text-ink">
          <p className="mx-auto max-w-7xl px-4 py-1.5">
            <span className="font-semibold">Demo data: fictional companies.</span>{' '}
            <span className="text-ink-2">Figures are generated to illustrate credit stories, not taken from real filings.</span>
          </p>
        </div>
      )}
      {health?.mode === 'live' && health.offline && (
        <div className="no-print border-b border-rule bg-na-soft text-center text-[0.8125rem] text-ink-2">
          <p className="mx-auto max-w-7xl px-4 py-1.5">Offline: showing companies saved on this computer only.</p>
        </div>
      )}
      <header className="no-print border-b border-rule bg-surface/80 backdrop-blur supports-[backdrop-filter]:bg-surface/70">
        <nav aria-label="Main" className="mx-auto flex h-12 max-w-7xl items-center gap-4 px-4 sm:px-6">
          <Wordmark />
          <Link to="/practice" className="shrink-0 text-sm text-ink-2 hover:text-ink">
            Practice cases
          </Link>
          <div className="ml-auto flex min-w-0 flex-1 items-center justify-end gap-2">
            {!onHome && (
              <div className="w-full max-w-xs">
                <SearchBox size="sm" />
              </div>
            )}
          </div>
        </nav>
      </header>

      <main id="main" className="flex-1">
        <Outlet />
      </main>

      <footer className="mt-10 border-t border-rule">
        <div className="mx-auto max-w-7xl px-4 py-4 text-[0.8125rem] leading-relaxed text-ink-3 sm:px-6">
          <p className="max-w-3xl">
            Ratings use generic rules of thumb, not rating-agency criteria. Altman Z is a distress signal, not a probability of default.
            Figures come from company annual reports (10-K, 20-F, 40-F) via SEC EDGAR XBRL data, in the currency each company reports in; check anything you rely on against the filing.
          </p>
          <div className="no-print mt-2 flex flex-wrap items-center gap-x-4 gap-y-1">
            {health?.static && health.built_at && <span>Data from SEC EDGAR, updated {formatDate(health.built_at)}</span>}
            {health?.version && <span>ZScreen {health.version}</span>}
            <Link to="/terms" className="hover:text-ink hover:underline">
              Terms
            </Link>
            {FEEDBACK_URL && (
              <a href={FEEDBACK_URL} target="_blank" rel="noopener noreferrer" className="text-accent hover:underline">
                Tell us what’s missing
              </a>
            )}
            <button
              type="button"
              className="hidden hover:text-ink sm:inline"
              aria-keyshortcuts="?"
              onClick={() => setHelpOpen((o) => !o)}
            >
              <kbd className="font-mono">?</kbd> shortcuts
            </button>
          </div>
        </div>
      </footer>
      {helpOpen && <ShortcutsPanel onClose={() => setHelpOpen(false)} />}
    </div>
  );
}
