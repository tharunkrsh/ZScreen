import { useEffect, useRef, useState } from 'react';
import { Link, useParams } from 'react-router';
import { AltmanSection } from '../components/AltmanSection';
import { DownsideCard } from '../components/DownsideCard';
import { ErrorState } from '../components/ErrorState';
import { FinancialsTable, ROWS } from '../components/FinancialsTable';
import { MaturityCard } from '../components/MaturityCard';
import { MetricsSection } from '../components/MetricsSection';
import { OneOffCard } from '../components/OneOffCard';
import { Skeleton } from '../components/Skeleton';
import { SummaryCard } from '../components/SummaryCard';
import { getCase, getCases } from '../lib/api';
import { ApiError } from '../lib/apiError';
import { CurrencyContext } from '../lib/currency';
import { formatMoney } from '../lib/format';
import {
  ACCOUNT_LABELS,
  caseRows,
  clock,
  emptyState,
  fillMoney,
  getLocale,
  grade,
  loadCase,
  LOCALE_CURRENCY,
  saveCase,
  setLocale as storeLocale,
  type CaseState,
  type Locale,
} from '../lib/practice';
import { useAsync } from '../lib/useAsync';
import type { PracticeCase, PracticeChoice, PracticeIndex } from '../types';

const MINUTE_CHOICES = [20, 30, 45, 60, 90];

function LocaleSwitch({ locale, onChange }: { locale: Locale; onChange: (l: Locale) => void }) {
  return (
    <div role="group" aria-label="Labels and currency" className="inline-flex rounded-md border border-rule text-sm">
      {(['uk', 'us'] as const).map((l) => (
        <button
          key={l}
          type="button"
          aria-pressed={locale === l}
          onClick={() => onChange(l)}
          className={`px-3 py-1.5 first:rounded-l-md last:rounded-r-md ${locale === l ? 'bg-accent-soft font-semibold text-ink' : 'text-ink-2 hover:text-ink'}`}
        >
          {l === 'uk' ? 'UK, £' : 'US, $'}
        </button>
      ))}
    </div>
  );
}

function Timer({ state, onChange }: { state: CaseState; onChange: (s: Partial<CaseState>) => void }) {
  const [now, setNow] = useState(() => Date.now());
  const running = state.startedAt !== null && !state.revealed;
  useEffect(() => {
    if (!running) return;
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [running]);

  if (state.startedAt === null) {
    return (
      <div className="flex flex-wrap items-center gap-2">
        <label className="text-sm text-ink-2" htmlFor="case-minutes">
          Time
        </label>
        <select
          id="case-minutes"
          className="rounded-md border border-rule bg-surface px-2 py-1.5 text-sm text-ink"
          value={state.minutes}
          onChange={(e) => onChange({ minutes: Number(e.target.value) })}
        >
          {MINUTE_CHOICES.map((m) => (
            <option key={m} value={m}>
              {m} minutes
            </option>
          ))}
        </select>
        <button type="button" className="btn btn-primary" onClick={() => onChange({ startedAt: Date.now() })}>
          Start the timer
        </button>
      </div>
    );
  }
  // After the reveal the clock stops ticking, at the time the answer was revealed.
  const left = state.minutes * 60_000 - (now - state.startedAt);
  const over = left <= 0;
  return (
    <div className="flex flex-wrap items-center gap-3">
      <span role="timer" aria-live="off" className={`num text-2xl font-semibold ${over ? 'text-weak' : 'text-ink'}`}>
        {over ? 'Time’s up' : clock(left)}
      </span>
      <span className="text-sm text-ink-3">of {state.minutes} minutes</span>
      {!state.revealed && (
        <button type="button" className="btn" onClick={() => onChange({ startedAt: null })}>
          Reset
        </button>
      )}
    </div>
  );
}

function DebtDue({ c, currency }: { c: PracticeCase; currency: 'GBP' | 'USD' }) {
  const wall = c.profiles[currency].maturities;
  if (!wall) return null;
  return (
    <section aria-labelledby="due-title" className="panel p-4 sm:p-5">
      <h2 id="due-title" className="font-serif text-xl font-semibold text-ink">
        Debt due by year
      </h2>
      <p className="mt-1 text-sm text-ink-3">From the debt note: principal falling due after the {c.last_year} year end.</p>
      <div className="mt-3 overflow-x-auto">
        <table className="num w-full min-w-max text-sm">
          <thead>
            <tr className="border-b border-rule-strong text-ink-3">
              {wall.buckets.map((b) => (
                <th key={b.label} scope="col" className="px-3 py-2 text-right font-medium">
                  {b.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            <tr>
              {wall.buckets.map((b) => (
                <td key={b.label} className="px-3 py-2 text-right text-ink">
                  {formatMoney(b.amount, currency)}
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  );
}

function AnswerForm({
  index,
  state,
  onChange,
  onReveal,
}: {
  index: PracticeIndex;
  state: CaseState;
  onChange: (s: Partial<CaseState>) => void;
  onReveal: () => void;
}) {
  const toggle = (id: string) =>
    onChange({ risks: state.risks.includes(id) ? state.risks.filter((r) => r !== id) : [...state.risks, id] });
  return (
    <section aria-labelledby="answer-title" className="panel p-4 sm:p-5">
      <h2 id="answer-title" className="font-serif text-xl font-semibold text-ink">
        Your answer
      </h2>
      <fieldset className="mt-3">
        <legend className="text-sm font-semibold text-ink">Your call</legend>
        <div className="mt-1.5 space-y-1">
          {index.calls.map((c) => (
            <label key={c.id} className="flex items-center gap-2 text-sm text-ink">
              <input type="radio" name="call" value={c.id} checked={state.call === c.id} onChange={() => onChange({ call: c.id })} />
              {c.text}
            </label>
          ))}
        </div>
      </fieldset>
      <fieldset className="mt-4">
        <legend className="text-sm font-semibold text-ink">Risks you see</legend>
        <div className="mt-1.5 space-y-1">
          {index.risks.map((r) => (
            <label key={r.id} className="flex items-start gap-2 text-sm text-ink">
              <input type="checkbox" className="mt-1" checked={state.risks.includes(r.id)} onChange={() => toggle(r.id)} />
              {r.text}
            </label>
          ))}
        </div>
      </fieldset>
      <label className="mt-4 block text-sm font-semibold text-ink" htmlFor="case-notes">
        Your notes
      </label>
      <textarea
        id="case-notes"
        rows={6}
        className="mt-1.5 w-full rounded-md border border-rule bg-surface p-2 text-sm text-ink"
        placeholder="Your recommendation, the figures that decide it, the main risks, your terms, and how the loan gets repaid."
        value={state.notes}
        onChange={(e) => onChange({ notes: e.target.value })}
      />
      <button type="button" className="btn btn-primary mt-3 w-full justify-center" disabled={!state.call} onClick={onReveal}>
        Reveal the answer
      </button>
      {!state.call && <p className="mt-1.5 text-center text-[0.8125rem] text-ink-3">Make a call first.</p>}
    </section>
  );
}

const CALL_RESULT = {
  right: { text: 'Matches the answer', cls: 'text-strong' },
  close: { text: 'Close: defensible, but not the best call', cls: 'text-adequate' },
  different: { text: 'Different from the answer', cls: 'text-weak' },
  none: { text: 'No call made', cls: 'text-ink-3' },
} as const;

function Reveal({ c, index, state, currency }: { c: PracticeCase; index: PracticeIndex; state: CaseState; currency: string }) {
  const a = c.answer;
  const g = grade(a, state.call, state.risks);
  const callText = (id: string | null) => index.calls.find((x) => x.id === id)?.text ?? '—';
  const row = (r: PracticeChoice) => {
    const key = a.key_risks.includes(r.id);
    const ticked = state.risks.includes(r.id);
    const [label, cls] = key
      ? ticked
        ? ['Spotted', 'text-strong']
        : ['Missed', 'text-weak']
      : ticked
        ? ['Not a key risk here', 'text-adequate']
        : ['Not a key risk', 'text-ink-3'];
    return (
      <tr key={r.id} className="border-t border-rule align-top">
        <th scope="row" className="py-2 pr-3 text-left font-normal text-ink">
          {r.text}
        </th>
        <td className={`whitespace-nowrap py-2 pr-3 font-semibold ${cls}`}>{label}</td>
        <td className="py-2 text-ink-2">{fillMoney(a.findings[r.id] ?? '', currency)}</td>
      </tr>
    );
  };
  return (
    <section aria-labelledby="reveal-title" className="panel p-4 sm:p-5">
      <h2 id="reveal-title" className="font-serif text-2xl font-semibold text-ink">
        The answer
      </h2>
      <p className="mt-1 text-sm text-ink-3">Pattern: {a.pattern}</p>
      <dl className="mt-4 grid gap-x-6 gap-y-2 sm:grid-cols-[auto_minmax(0,1fr)]">
        <dt className="text-sm text-ink-3">Your call</dt>
        <dd className="text-ink">
          {callText(state.call)} <span className={`ml-1 font-semibold ${CALL_RESULT[g.call].cls}`}>{CALL_RESULT[g.call].text}</span>
        </dd>
        <dt className="text-sm text-ink-3">The answer</dt>
        <dd className="font-semibold text-ink">{callText(a.call)}</dd>
        <dt className="text-sm text-ink-3">Key risks</dt>
        <dd className="text-ink">
          {a.key_risks.length === 0
            ? g.extra.length === 0
              ? 'None, and you ticked none.'
              : `None. You ticked ${g.extra.length}.`
            : `You spotted ${g.spotted.length} of ${a.key_risks.length}${g.extra.length ? `, and ticked ${g.extra.length} that the figures don’t show` : ''}.`}
        </dd>
      </dl>
      <p className="mt-4 max-w-prose leading-relaxed text-ink">{fillMoney(a.why, currency)}</p>
      <div className="mt-4 border-l-2 border-accent pl-3">
        <p className="text-sm font-semibold text-ink">The twist</p>
        <p className="mt-0.5 max-w-prose leading-relaxed text-ink-2">{fillMoney(a.twist, currency)}</p>
      </div>
      <div className="mt-5 overflow-x-auto">
        <table className="w-full text-sm">
          <caption className="mb-1 text-left text-sm font-semibold text-ink">Risk by risk, with the figures</caption>
          <tbody>{index.risks.map(row)}</tbody>
        </table>
      </div>
    </section>
  );
}

/** A finished one-page memo, with the reader's own notes beside it. */
function ModelAnswer({ c, notes, currency }: { c: PracticeCase; notes: string; currency: string }) {
  const model = c.answer.model;
  if (!model) return null;
  return (
    <section aria-labelledby="model-title" className="panel p-4 sm:p-5">
      <h2 id="model-title" className="font-serif text-2xl font-semibold text-ink">
        Model answer
      </h2>
      <p className="mt-1 max-w-prose text-sm text-ink-3">
        A one-page credit memo, written as the lender. It’s one good answer, not the only one: other loan amounts and limits can be
        right if you can defend them.
      </p>
      <div className="mt-5 grid gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="max-w-prose space-y-5">
          {model.map((s) => (
            <section key={s.title}>
              <h3 className="font-semibold text-ink">{s.title}</h3>
              {s.points.length === 1 ? (
                <p className="mt-1 leading-relaxed text-ink-2">{fillMoney(s.points[0], currency)}</p>
              ) : (
                <ul className="mt-1 list-disc space-y-1.5 pl-5 leading-relaxed text-ink-2 marker:text-ink-3">
                  {s.points.map((p) => (
                    <li key={p}>{fillMoney(p, currency)}</li>
                  ))}
                </ul>
              )}
            </section>
          ))}
        </div>
        <div className="order-first lg:order-none lg:sticky lg:top-4 lg:self-start">
          <section aria-labelledby="mine-title" className="rounded-lg border border-rule bg-surface-2 p-4">
            <h3 id="mine-title" className="font-semibold text-ink">
              Your notes
            </h3>
            {notes.trim() ? (
              <p className="mt-1 whitespace-pre-wrap break-words text-sm leading-relaxed text-ink-2">{notes}</p>
            ) : (
              <p className="mt-1 text-sm leading-relaxed text-ink-3">
                You didn’t write any. On your next case, write yours first, then compare the two.
              </p>
            )}
          </section>
        </div>
      </div>
    </section>
  );
}

function CaseView({ c, index }: { c: PracticeCase; index: PracticeIndex }) {
  const [state, setState] = useState<CaseState>(() => loadCase(c.id));
  const [locale, setLocaleState] = useState<Locale>(getLocale);
  const answerRef = useRef<HTMLDivElement>(null);
  const reveal = () => {
    update({ revealed: true });
    // Wait for the answer to render, then bring it into view.
    requestAnimationFrame(() => answerRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }));
  };
  const currency = LOCALE_CURRENCY[locale];
  const profile = c.profiles[currency];
  const update = (patch: Partial<CaseState>) =>
    setState((s) => {
      const next = { ...s, ...patch };
      saveCase(c.id, next);
      return next;
    });
  const changeLocale = (l: Locale) => {
    setLocaleState(l);
    storeLocale(l);
  };

  return (
    <CurrencyContext.Provider value={currency}>
      <article className="mx-auto max-w-7xl px-4 pb-8 pt-6 sm:px-6">
        <p className="text-sm">
          <Link to="/practice" className="link">
            Practice cases
          </Link>
        </p>
        <div className="mt-2 flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="font-serif text-[2rem] font-semibold leading-tight tracking-tight text-ink sm:text-[2.5rem]">{c.name}</h1>
            <p className="mt-1 text-ink-2">
              {c.industry}. A made-up company, with accounts for {c.first_year} to {c.last_year}.
            </p>
          </div>
          <LocaleSwitch locale={locale} onChange={changeLocale} />
        </div>
        <div className="mt-4 rounded-lg border border-rule bg-surface p-3">
          <Timer state={state} onChange={update} />
        </div>

        <div className="mt-4 grid gap-4 lg:grid-cols-[minmax(0,1fr)_22rem]">
          <div className="min-w-0 space-y-4">
            <section aria-labelledby="ask-title" className="panel p-4 sm:p-5">
              <h2 id="ask-title" className="font-serif text-xl font-semibold text-ink">
                The request
              </h2>
              <p className="mt-2 max-w-prose leading-relaxed text-ink">{fillMoney(c.ask, currency)}</p>
              <p className="mt-3 max-w-prose leading-relaxed text-ink-2">{fillMoney(c.description, currency)}</p>
            </section>
            <section aria-labelledby="acc-title" className="space-y-2">
              <h2 id="acc-title" className="font-serif text-xl font-semibold text-ink">
                Accounts
              </h2>
              <p className="text-sm text-ink-3">
                EBITDA, free cash flow and net debt are worked out from the other lines. Cash changes each year by free cash flow, plus new
                borrowing{profile.years.some((y) => y.values.equity_raised) ? ' and shares sold' : ''}
                {profile.years.some((y) => y.values.asset_sales) ? ' and property sold' : ''}, less dividends.
              </p>
              <FinancialsTable years={profile.years} rows={caseRows(ROWS, profile.years)} labels={ACCOUNT_LABELS[locale]} sources={false} />
            </section>
            <DebtDue c={c} currency={currency} />
          </div>
          <div className="lg:sticky lg:top-4 lg:self-start">
            {state.revealed ? (
              <div className="panel p-4 sm:p-5">
                <p className="text-sm text-ink-2">Answer revealed below.</p>
                <button
                  type="button"
                  className="btn mt-3 w-full justify-center"
                  onClick={() => {
                    const fresh = { ...emptyState(), minutes: state.minutes };
                    saveCase(c.id, fresh);
                    setState(fresh);
                  }}
                >
                  Start this case again
                </button>
              </div>
            ) : (
              <AnswerForm index={index} state={state} onChange={update} onReveal={reveal} />
            )}
          </div>
        </div>

        {state.revealed && (
          <div ref={answerRef} className="mt-6 scroll-mt-4 space-y-4">
            <Reveal c={c} index={index} state={state} currency={currency} />
            <ModelAnswer c={c} notes={state.notes} currency={currency} />
            <h2 className="font-serif text-2xl font-semibold text-ink">The full analysis</h2>
            {profile.summary && <SummaryCard summary={profile.summary} />}
            {profile.one_offs && <OneOffCard oneOffs={profile.one_offs} practice />}
            {profile.downside && <DownsideCard downside={profile.downside} />}
            <MetricsSection profile={profile} />
            <MaturityCard profile={profile} />
            <AltmanSection profile={profile} />
          </div>
        )}
      </article>
    </CurrencyContext.Provider>
  );
}

export default function PracticeCasePage() {
  const { id = '' } = useParams();
  const state = useAsync(() => Promise.all([getCase(id), getCases()]), `case|${id}`);
  useEffect(() => {
    if (state.status === 'success') document.title = `${state.data[0].name}: practice case | ZScreen`;
  }, [state]);
  if (state.status === 'loading')
    return (
      <div className="mx-auto max-w-7xl space-y-3 px-4 py-8 sm:px-6" aria-hidden="true">
        <Skeleton className="h-10 w-1/2" />
        <Skeleton className="h-32 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  if (state.status === 'error' && state.error instanceof ApiError && state.error.code === 'not_found')
    return (
      <div className="mx-auto max-w-3xl px-4 py-8 sm:px-6">
        <div role="alert" className="panel p-6 sm:p-8">
          <h1 className="font-serif text-2xl font-semibold text-ink">This case isn’t here</h1>
          <p className="mt-1 text-ink-2">Some early cases have been replaced with new ones.</p>
          <Link to="/practice" className="btn mt-4">
            See all practice cases
          </Link>
        </div>
      </div>
    );
  if (state.status === 'error')
    return (
      <div className="mx-auto max-w-3xl px-4 py-8">
        <ErrorState error={state.error} />
      </div>
    );
  return <CaseView key={id} c={state.data[0]} index={state.data[1]} />;
}
