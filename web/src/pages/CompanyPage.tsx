import { useEffect } from 'react';
import { useParams, useSearchParams } from 'react-router-dom';
import { AltmanSection } from '../components/AltmanSection';
import { Banner } from '../components/Banner';
import { CommentaryCard } from '../components/CommentaryCard';
import { CompanyHeader } from '../components/CompanyHeader';
import { CompanySkeleton } from '../components/CompanySkeleton';
import { ErrorState } from '../components/ErrorState';
import { FinancialsTable } from '../components/FinancialsTable';
import { MetricsSection } from '../components/MetricsSection';
import { SnapshotCard } from '../components/SnapshotCard';
import { WarningsList } from '../components/WarningsList';
import { getCompany } from '../lib/api';
import { humaniseReason } from '../lib/format';
import { addRecent } from '../lib/storage';
import { useAsync } from '../lib/useAsync';
import type { CompanyProfile } from '../types';

function CompanyView({ profile, asOf, setAsOf }: { profile: CompanyProfile; asOf: string | null; setAsOf: (d: string | null) => void }) {
  return (
    <article className="mx-auto max-w-6xl px-4 pb-8 sm:px-6">
      <CompanyHeader profile={profile} asOfParam={asOf} onAsOfChange={setAsOf} />

      <div className="space-y-6">
        {(profile.caveat || (!profile.altman && profile.reason)) && (
          <div className="space-y-3">
            {profile.caveat && (
              <Banner tone="adequate" title="Financial company: read these ratios with care">
                {profile.caveat}
              </Banner>
            )}
            {!profile.altman && profile.reason && (
              <Banner tone="na" title="No Altman Z score">
                {humaniseReason(profile.reason)}.
              </Banner>
            )}
          </div>
        )}

        <SnapshotCard profile={profile} />
        <CommentaryCard ticker={profile.ticker} companyName={profile.name} asOf={asOf} />
        <MetricsSection profile={profile} />
        <AltmanSection profile={profile} />

        <section aria-labelledby="fin-title" className="print-avoid-break">
          <h2 id="fin-title" className="font-serif text-2xl font-semibold text-ink">
            Financials
          </h2>
          <p className="mt-1 text-sm text-ink-2">Figures from each year’s 10-K. EBITDA, free cash flow and net debt are calculated.</p>
          <div className="mt-4">
            <FinancialsTable years={profile.years} />
          </div>
        </section>

        <WarningsList profile={profile} />
      </div>
    </article>
  );
}

export default function CompanyPage() {
  const { ticker: rawTicker = '' } = useParams();
  const ticker = rawTicker.toUpperCase();
  const [params, setParams] = useSearchParams();
  const asOf = params.get('as_of');
  const state = useAsync(() => getCompany(ticker, asOf ?? undefined), `${ticker}|${asOf ?? ''}`);

  const setAsOf = (d: string | null) => {
    const next = new URLSearchParams(params);
    if (d) next.set('as_of', d);
    else next.delete('as_of');
    setParams(next);
  };

  useEffect(() => {
    if (state.status === 'success') {
      addRecent({ ticker: state.data.ticker, name: state.data.name });
      document.title = `${state.data.name} (${state.data.ticker}) credit view | ZScreen`;
    } else {
      document.title = `${ticker} | ZScreen`;
    }
    return () => {
      document.title = 'ZScreen';
    };
  }, [state.status, state.data, ticker]);

  if (state.status === 'loading') return <CompanySkeleton />;
  if (state.status === 'error') {
    return (
      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
        <p className="num mb-3 text-sm text-ink-3">{ticker}</p>
        <ErrorState error={state.error} onRetry={state.reload} />
      </div>
    );
  }
  return <CompanyView profile={state.data} asOf={asOf} setAsOf={setAsOf} />;
}
