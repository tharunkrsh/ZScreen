import { useEffect, useState, type ReactNode } from 'react';
import { formatDate } from '../lib/format';
import { IS_STATIC } from '../lib/env';
import type { CompanyProfile } from '../types';
import { explainAccounts, explainFiling } from '../lib/glossary';
import { IconExternal, IconPrint } from './Icons';
import { useExplanation } from './Term';

interface Props {
  profile: CompanyProfile;
  /** The as_of query parameter, if the user set one. */
  asOfParam: string | null;
  onAsOfChange: (date: string | null) => void;
}

const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

function Fact({ label, children, className = '' }: { label: string; children: ReactNode; className?: string }) {
  return (
    <div className={`min-w-0 ${className}`}>
      <dt className="text-xs text-ink-3">{label}</dt>
      <dd className="num mt-0.5 text-sm text-ink">{children}</dd>
    </div>
  );
}

/** A fact with an explanation, shown when you hover over its label or its value. */
function ExplainedFact({ label, help, children }: { label: string; help: string; children: ReactNode }) {
  const { area, button, tip } = useExplanation(help);
  return (
    <div {...area} className="w-fit min-w-0 max-w-full">
      <dt className="text-xs text-ink-3">
        <button {...button} className="term">
          {label}
        </button>
        {tip}
      </dt>
      <dd className="num mt-0.5 text-sm text-ink">{children}</dd>
    </div>
  );
}

export function CompanyHeader({ profile, asOfParam, onAsOfChange }: Props) {
  const latestYear = profile.years[profile.years.length - 1];
  const [draft, setDraft] = useState(asOfParam ?? profile.as_of ?? '');

  useEffect(() => {
    setDraft(asOfParam ?? profile.as_of ?? '');
  }, [asOfParam, profile.as_of]);

  /** Load the typed date once it's complete and plausible (EDGAR's XBRL data starts in the 1990s). */
  const commitDraft = () => {
    const v = draft;
    if (!ISO_DATE.test(v) || v < '1994-01-01' || v === (asOfParam ?? profile.as_of)) return;
    onAsOfChange(v);
  };

  const industry = profile.sic_description
    ? `${profile.sic_description}${profile.sic ? ` (SIC ${profile.sic})` : ''}`
    : profile.sic
      ? `SIC ${profile.sic}`
      : '—';

  return (
    <header className="pb-4 pt-5">
      <div className="flex flex-wrap items-start justify-between gap-x-8 gap-y-4">
        <div className="min-w-0">
          <h1 className="font-serif text-[2rem] font-semibold leading-tight tracking-tight text-ink sm:text-[2.5rem]">
            {profile.name}
          </h1>
          <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-ink-2">
            <span className="num rounded-md bg-ink px-2 py-0.5 text-sm font-semibold tracking-wide text-paper">{profile.ticker}</span>
            <span className="text-sm">{profile.exchange}</span>
            <span className="num text-sm text-ink-3">CIK {profile.cik}</span>
          </p>
        </div>

        <div className="no-print flex flex-wrap items-end gap-3">
          {!IS_STATIC && (
          <div>
            <label htmlFor="as-of" className="block text-xs text-ink-3">
              Data as of
            </label>
            <div className="mt-1 flex items-center gap-2">
              <input
                id="as-of"
                type="date"
                value={draft}
                max={new Date().toISOString().slice(0, 10)}
                min="1994-01-01"
                onChange={(e) => {
                  // Only keep the draft while typing: the date pickers report every half-typed
                  // value (year 0002, day 01) as valid, and reloading would unmount the input.
                  setDraft(e.target.value);
                  if (e.target.value === '') onAsOfChange(null);
                }}
                onBlur={() => commitDraft()}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') commitDraft();
                }}
                aria-describedby="as-of-help"
                className="num h-9 rounded-md border border-rule-strong bg-surface px-2 text-sm text-ink focus:border-accent focus:outline-none"
              />
              {asOfParam && (
                <button type="button" className="text-sm text-accent hover:underline" onClick={() => onAsOfChange(null)}>
                  Use latest
                </button>
              )}
            </div>
            <p id="as-of-help" className="sr-only">
              Shows the filings that were available on this date.
            </p>
          </div>
          )}
          <button type="button" className="btn h-9" onClick={() => window.print()}>
            <IconPrint width={16} height={16} />
            Print
          </button>
        </div>
      </div>

      <dl className={`mt-3 grid grid-cols-2 gap-x-8 gap-y-2 border-t border-rule pt-3 print:grid-cols-5 ${IS_STATIC ? 'lg:grid-cols-5' : 'lg:grid-cols-4'}`}>
        <Fact label="Industry">{industry}</Fact>
        {profile.sector && <Fact label="Sector">{profile.sector}</Fact>}
        <Fact label="Latest year">
          {latestYear ? `${latestYear.fiscal_year}, ended ${formatDate(profile.latest.period_end)}` : '—'}
        </Fact>
        {(profile.accounting === 'IFRS' || (profile.currency ?? 'USD') !== 'USD') && (
          <ExplainedFact label="Accounts" help={explainAccounts(profile.accounting ?? 'US GAAP', profile.currency ?? 'USD')}>
            {`${profile.accounting ?? 'US GAAP'}, in ${profile.currency ?? 'USD'}`}
          </ExplainedFact>
        )}
        <ExplainedFact label={`${profile.form ?? '10-K'} filed`} help={explainFiling(profile.form ?? '10-K')}>
          {profile.latest.filing_url ? (
            <a href={profile.latest.filing_url} target="_blank" rel="noreferrer" className="link inline-flex items-center gap-1">
              {formatDate(profile.latest.filed)}
              <IconExternal width={13} height={13} />
              <span className="sr-only">(opens the {profile.form ?? '10-K'} on SEC EDGAR)</span>
            </a>
          ) : (
            formatDate(profile.latest.filed)
          )}
        </ExplainedFact>
        <Fact label="Data as of" className={IS_STATIC ? '' : 'hidden print:block'}>{formatDate(profile.as_of)}</Fact>
      </dl>
    </header>
  );
}
