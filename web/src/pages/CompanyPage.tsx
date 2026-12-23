import { useEffect, useId, useState } from 'react';
import { useParams, useSearchParams } from 'react-router';
import { AltmanSection } from '../components/AltmanSection';
import { CommentaryCard } from '../components/CommentaryCard';
import { CompanyHeader } from '../components/CompanyHeader';
import { CompanyNotices } from '../components/CompanyNotices';
import { CompanySkeleton } from '../components/CompanySkeleton';
import { ErrorState } from '../components/ErrorState';
import { FinancialsTable, ROWS as FIN_ROWS } from '../components/FinancialsTable';
import { IconDownload } from '../components/Icons';
import { MaturityCard } from '../components/MaturityCard';
import { MetricsSection } from '../components/MetricsSection';
import { OneOffCard } from '../components/OneOffCard';
import { SnapshotCard } from '../components/SnapshotCard';
import { SummaryCard } from '../components/SummaryCard';
import { DownsideCard } from '../components/DownsideCard';
import { TalkingPointsCard } from '../components/TalkingPointsCard';
import { WaitlistPanel } from '../components/WaitlistPanel';
import { WarningsList } from '../components/WarningsList';
import { getCompany } from '../lib/api';
import { downloadText, financialsCsv } from '../lib/csv';
import { CurrencyContext } from '../lib/currency';
import { IS_STATIC } from '../lib/env';
import { addRecent, getShowFull, setShowFull } from '../lib/storage';
import { useAsync } from '../lib/useAsync';
import type { CompanyProfile } from '../types';

function CompanyView({ profile, asOf, setAsOf }: { profile: CompanyProfile; asOf: string | null; setAsOf: (d: string | null) => void }) {
  const summary = profile.summary ?? null;
  const fullId = useId();
  const [full, setFull] = useState(getShowFull);
  // Without a summary (financial companies, older data) the full analysis is the page.
  const showFull = !summary || full;
  return (
    <CurrencyContext.Provider value={profile.currency ?? 'USD'}>
    <article className="mx-auto max-w-7xl px-4 pb-6 sm:px-6">
      <CompanyHeader profile={profile} asOfParam={asOf} onAsOfChange={setAsOf} />

      <div className="space-y-4">
        <CompanyNotices profile={profile} />

        {summary && <SummaryCard profile={profile} summary={summary} />}
        {summary && profile.one_offs && <OneOffCard oneOffs={profile.one_offs} />}
        {summary && profile.downside && <DownsideCard downside={profile.downside} />}
        {summary && (
          <div className="no-print flex justify-center">
            <button
              type="button"
              className="btn"
              aria-expanded={showFull}
              aria-controls={fullId}
              onClick={() => {
                setShowFull(!showFull);
                setFull(!showFull);
              }}
            >
              {showFull ? 'Hide the full analysis' : 'Show the full analysis'}
            </button>
          </div>
        )}

        <div id={fullId} hidden={!showFull} className="full-analysis space-y-4">
        <SnapshotCard profile={profile} />
        <TalkingPointsCard profile={profile} />
        {IS_STATIC ? <WaitlistPanel /> : <CommentaryCard ticker={profile.ticker} companyName={profile.name} asOf={asOf} />}
        <MetricsSection profile={profile} />
        <MaturityCard profile={profile} />
        <AltmanSection profile={profile} />

        <section aria-labelledby="fin-title" className="print-avoid-break">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 id="fin-title" className="font-serif text-2xl font-semibold text-ink">
                Financials
              </h2>
              <p className="mt-1 text-sm text-ink-2">Figures from each year’s {profile.form ?? '10-K'}{(profile.currency ?? 'USD') !== 'USD' ? `, in ${profile.currency}` : ''}. EBITDA, free cash flow and net debt are calculated.</p>
            </div>
            <button
              type="button"
              className="btn no-print"
              onClick={() => downloadText(financialsCsv(profile, FIN_ROWS), `${profile.ticker}-zscreen-financials.csv`)}
            >
              <IconDownload width={15} height={15} />
              Download CSV
            </button>
          </div>
          <div className="mt-3">
            <FinancialsTable years={profile.years} />
          </div>
        </section>

        <WarningsList profile={profile} />
        </div>
      </div>
    </article>
    </CurrencyContext.Provider>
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
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6">
        <p className="num mb-3 text-sm text-ink-3">{ticker}</p>
        <ErrorState error={state.error} onRetry={state.reload} />
      </div>
    );
  }
  return <CompanyView profile={state.data} asOf={asOf} setAsOf={setAsOf} />;
}
