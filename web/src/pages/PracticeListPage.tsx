import { useEffect } from 'react';
import { Link } from 'react-router';
import { ErrorState } from '../components/ErrorState';
import { Skeleton } from '../components/Skeleton';
import { getCases } from '../lib/api';
import { loadCase } from '../lib/practice';
import { useAsync } from '../lib/useAsync';
import type { PracticeCaseSummary } from '../types';

function status(c: PracticeCaseSummary): string {
  const s = loadCase(c.id);
  if (s.revealed) return 'Answer seen';
  if (s.startedAt || s.call || s.risks.length || s.notes) return 'In progress';
  return 'Not started';
}

export default function PracticeListPage() {
  const state = useAsync(() => getCases(), 'cases');
  useEffect(() => {
    document.title = 'Practice cases | ZScreen';
  }, []);

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <h1 className="font-serif text-[2rem] font-semibold leading-tight tracking-tight text-ink sm:text-[2.5rem]">Practice cases</h1>
      <p className="mt-3 max-w-prose text-[1.0625rem] leading-relaxed text-ink-2">
        Made-up companies, timed like the case study in a credit interview. Read the accounts, decide whether to lend and tick
        the risks you see. Then reveal the answer: the twist, which key risks you caught, and a one-page model answer to compare with yours.
      </p>
      <p className="mt-2 max-w-prose text-sm text-ink-3">Your answers stay in this browser. Nothing is sent anywhere.</p>

      {state.status === 'loading' && (
        <div className="mt-6 space-y-2" aria-hidden="true">
          {Array.from({ length: 5 }, (_, i) => (
            <Skeleton key={i} className="h-14 w-full" />
          ))}
        </div>
      )}
      {state.status === 'error' && (
        <div className="mt-6">
          <ErrorState error={state.error} />
        </div>
      )}
      {state.status === 'success' && (
        <ol className="mt-6 divide-y divide-rule rounded-lg border border-rule bg-surface">
          {state.data.cases.map((c, i) => {
            return (
              <li key={c.id}>
                <Link
                  to={`/practice/${c.id}`}
                  className="group flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 px-4 py-3 hover:bg-surface-2"
                >
                  <span className="flex min-w-0 items-baseline gap-3">
                    <span className="num w-6 shrink-0 text-sm text-ink-3">{i + 1}</span>
                    <span className="min-w-0">
                      <span className="block font-serif text-[1.0625rem] font-semibold text-ink group-hover:text-accent">{c.name}</span>
                      <span className="block text-[0.8125rem] text-ink-3">
                        {c.industry}, accounts {c.first_year} to {c.last_year}
                      </span>
                    </span>
                  </span>
                  <span className="text-sm text-ink-2">{status(c)}</span>
                </Link>
              </li>
            );
          })}
        </ol>
      )}
    </div>
  );
}
