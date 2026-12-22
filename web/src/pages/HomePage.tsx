import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ErrorState } from '../components/ErrorState';
import { SearchBox } from '../components/SearchBox';
import { Skeleton } from '../components/Skeleton';
import { getFeatured } from '../lib/api';
import { useHealth } from '../lib/health';
import { clearRecent, getRecent, type RecentCompany } from '../lib/storage';
import { useAsync } from '../lib/useAsync';
import type { FeaturedCompany } from '../types';

function FeaturedCard({ c }: { c: FeaturedCompany }) {
  return (
    <li>
      <Link
        to={`/company/${encodeURIComponent(c.ticker)}`}
        className="group flex h-full flex-col rounded-lg border border-rule bg-surface p-4 transition-colors hover:border-accent"
      >
        <span className="flex items-baseline justify-between gap-3">
          <span className="font-serif text-[1.0625rem] font-semibold leading-snug text-ink group-hover:text-accent">{c.name}</span>
          <span className="num shrink-0 text-sm font-semibold text-ink-2">{c.ticker}</span>
        </span>
        <span className="mt-0.5 text-[0.8125rem] text-ink-3">{c.sector}</span>
        <span className="mt-3 text-sm leading-relaxed text-ink-2">{c.story}</span>
      </Link>
    </li>
  );
}

function FeaturedSkeleton() {
  return (
    <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4" aria-hidden="true">
      {Array.from({ length: 8 }, (_, i) => (
        <li key={i} className="rounded-lg border border-rule bg-surface p-4">
          <Skeleton className="h-5 w-3/4" />
          <Skeleton className="mt-2 h-3 w-1/3" />
          <Skeleton className="mt-4 h-3 w-full" />
          <Skeleton className="mt-2 h-3 w-2/3" />
        </li>
      ))}
    </ul>
  );
}

export function HomePage() {
  const health = useHealth();
  const featured = useAsync(getFeatured, 'featured');
  const [recent, setRecent] = useState<RecentCompany[]>(getRecent);
  const demo = health?.mode === 'demo';

  return (
    <div className="mx-auto max-w-7xl px-4 sm:px-6">
      <section className="mx-auto max-w-2xl pb-9 pt-10 sm:pt-14" aria-labelledby="home-title">
        <h1 id="home-title" className="font-serif text-[2rem] font-semibold leading-[1.12] tracking-tight text-ink sm:text-[2.5rem]">
          Credit walkthroughs and timed practice cases for credit and finance interviews, completely free.
        </h1>
        <p className="mt-4 text-lg leading-relaxed text-ink-2">Built for credit analyst, rating agency and leveraged finance interviews.</p>

        <h2 className="mt-9 text-base font-semibold text-ink">Company walkthroughs</h2>
        <p className="mt-1 max-w-xl leading-relaxed text-ink-2">
          Any company that files annual reports with the SEC, including UK and European companies listed in the US. In seconds: its debt,
          interest cover and liquidity, what each number means, and the line in the annual report behind it.
        </p>
        <div className="mt-4">
          <SearchBox size="lg" autoFocus />
        </div>
        <p className="mt-3 text-sm text-ink-2">
          Or{' '}
          <Link to="/companies?sort=credit_profile" className="link">
            browse companies by credit profile
          </Link>
          , EBITDA, interest cover and more.
        </p>

        {recent.length > 0 && (
          <div className="mt-6">
            <div className="flex items-baseline gap-3">
              <h2 className="text-sm font-semibold text-ink-2">Recently viewed</h2>
              <button
                type="button"
                className="text-xs text-ink-3 underline-offset-2 hover:text-ink hover:underline"
                onClick={() => {
                  clearRecent();
                  setRecent([]);
                }}
              >
                Clear
              </button>
            </div>
            <ul className="mt-2 flex flex-wrap gap-2">
              {recent.map((r) => (
                <li key={r.ticker}>
                  <Link
                    to={`/company/${encodeURIComponent(r.ticker)}`}
                    className="inline-flex items-baseline gap-2 rounded-full border border-rule bg-surface px-3 py-1 text-sm hover:border-accent"
                  >
                    <span className="num font-semibold text-ink">{r.ticker}</span>
                    <span className="max-w-[14rem] truncate text-ink-3">{r.name}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        )}

        <h2 className="mt-9 text-base font-semibold text-ink">Practice cases</h2>
        <p className="mt-1 max-w-xl leading-relaxed text-ink-2">
          A made-up company, its accounts and a request to borrow, on a 45-minute timer. Make your call, then see the answer and which risks
          you caught.
        </p>
        <Link to="/practice" className="btn mt-4">
          Start a practice case
        </Link>
        <p className="mt-6 text-sm text-ink-3">Free, no sign-up.</p>
      </section>

      <section aria-labelledby="featured-title" className="border-t border-rule pt-6">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 id="featured-title" className="font-serif text-2xl font-semibold text-ink">
            {demo ? 'Demo companies' : 'Start with one of these'}
          </h2>
          {demo && <p className="text-sm text-ink-3">Each one shows a different credit story.</p>}
        </div>
        <div className="mt-4">
          {featured.status === 'loading' && <FeaturedSkeleton />}
          {featured.status === 'error' && <ErrorState error={featured.error} onRetry={featured.reload} compact />}
          {featured.status === 'success' &&
            (featured.data.companies.length ? (
              <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {featured.data.companies.map((c) => (
                  <FeaturedCard key={c.ticker} c={c} />
                ))}
              </ul>
            ) : (
              <p className="text-ink-2">No featured companies yet. Search for any company above.</p>
            ))}
        </div>
      </section>
    </div>
  );
}
