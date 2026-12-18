import { ZText } from './ZText';
import { useEffect, useRef, useState } from 'react';
import { draftCommentary } from '../lib/api';
import { useHealth } from '../lib/health';
import type { Commentary } from '../types';
import { Banner } from './Banner';
import { ErrorState } from './ErrorState';
import { IconCheck, IconAlert, IconCopy, IconRefresh, IconSpark } from './Icons';
import { Skeleton, SkeletonLines } from './Skeleton';

interface Props {
  ticker: string;
  companyName: string;
  asOf: string | null;
}

type State =
  | { status: 'idle' }
  | { status: 'loading'; startedAt: number; previous: Commentary | null }
  | { status: 'done'; data: Commentary }
  | { status: 'error'; error: unknown; previous: Commentary | null };

const DEFAULT_REVIEW_NOTE = 'Drafted from the filing figures above. Review before use.';

function toPlainText(c: Commentary, companyName: string, ticker: string): string {
  const list = (items: string[]) => items.map((s) => `- ${s}`).join('\n');
  const parts = [`${companyName} (${ticker}): credit commentary`, '', 'Summary', c.summary];
  if (c.strengths.length) parts.push('', 'Strengths', list(c.strengths));
  if (c.risks.length) parts.push('', 'Risks', list(c.risks));
  if (c.trend) parts.push('', 'Trend', c.trend);
  if (c.questions.length) parts.push('', 'Questions for management', list(c.questions));
  parts.push('', c.review_note || DEFAULT_REVIEW_NOTE);
  return parts.join('\n');
}

async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    // Fallback for non-secure contexts.
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand('copy');
    document.body.removeChild(ta);
    return ok;
  }
}

function Elapsed({ since }: { since: number }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const t = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(t);
  }, []);
  return <span className="num">{Math.max(0, Math.floor((now - since) / 1000))} s</span>;
}

function ListBlock({ title, items, tone }: { title: string; items: string[]; tone: 'strong' | 'weak' | 'na' }) {
  if (!items.length) return null;
  const mark = tone === 'strong' ? 'bg-strong' : tone === 'weak' ? 'bg-weak' : 'bg-rule-strong';
  return (
    <div>
      <h4 className="text-sm font-semibold text-ink">{title}</h4>
      <ul className="mt-2 space-y-1.5">
        {items.map((s) => (
          <li key={s} className="flex gap-2.5 text-[0.9375rem] leading-relaxed text-ink-2">
            <span aria-hidden="true" className={`mt-[0.6rem] h-1.5 w-1.5 shrink-0 rounded-full ${mark}`} />
            <span><ZText text={s} /></span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function FigureCheckLine({ c }: { c: Commentary }) {
  const fc = c.figure_check;
  if (!fc) return null;
  if (fc.unmatched.length === 0) {
    return (
      <p className="flex items-center gap-1.5 text-[0.8125rem] text-strong">
        <IconCheck width={15} height={15} />
        All {fc.checked} figures quoted match the filing data.
      </p>
    );
  }
  const n = fc.unmatched.length;
  return (
    <p className="flex items-start gap-1.5 text-[0.8125rem] text-adequate">
      <IconAlert width={15} height={15} className="mt-0.5 shrink-0" />
      <span>
        {n} {n === 1 ? 'figure' : 'figures'} not found in the filing data:{' '}
        <span className="num font-semibold">{fc.unmatched.join(', ')}</span>. Check {n === 1 ? 'it' : 'them'} before using this note.
      </span>
    </p>
  );
}

function CommentaryBody({ c }: { c: Commentary }) {
  return (
    <div className="space-y-5">
      {c.source === 'rules' && c.notice && (
        <Banner tone="info" title="Rule-based note">
          {c.notice}
        </Banner>
      )}
      {c.error && (
        <Banner tone="adequate" title="The AI draft did not complete">
          {c.error}
        </Banner>
      )}
      <p className="max-w-[46rem] font-serif text-[1.0625rem] leading-relaxed text-ink"><ZText text={c.summary} /></p>
      <div className="grid gap-5 md:grid-cols-2">
        <ListBlock title="Strengths" items={c.strengths} tone="strong" />
        <ListBlock title="Risks" items={c.risks} tone="weak" />
      </div>
      {c.trend && (
        <div>
          <h4 className="text-sm font-semibold text-ink">Trend</h4>
          <p className="mt-1.5 max-w-[46rem] text-[0.9375rem] leading-relaxed text-ink-2"><ZText text={c.trend} /></p>
        </div>
      )}
      <ListBlock title="Questions for management" items={c.questions} tone="na" />
    </div>
  );
}

function LoadingBody({ startedAt }: { startedAt: number }) {
  return (
    <div aria-busy="true">
      <p className="flex items-center gap-2 text-sm text-ink-2" role="status">
        <span className="inline-block h-2 w-2 animate-pulse rounded-full bg-accent" aria-hidden="true" />
        Drafting from the figures above. This usually takes 10 to 20 seconds.
        <span aria-hidden="true" className="text-ink-3">
          <Elapsed since={startedAt} />
        </span>
      </p>
      <div className="mt-5 space-y-5">
        <SkeletonLines lines={3} />
        <div className="grid gap-5 md:grid-cols-2">
          <div>
            <Skeleton className="h-4 w-24" />
            <SkeletonLines lines={3} className="mt-3" />
          </div>
          <div>
            <Skeleton className="h-4 w-20" />
            <SkeletonLines lines={3} className="mt-3" />
          </div>
        </div>
      </div>
    </div>
  );
}

function formatTime(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}

/** Drafted credit commentary. Never called automatically: each draft may cost money. */
export function CommentaryCard({ ticker, companyName, asOf }: Props) {
  const health = useHealth();
  const [state, setState] = useState<State>({ status: 'idle' });
  const [copied, setCopied] = useState<'idle' | 'ok' | 'fail'>('idle');
  const runId = useRef(0);

  // A different company or date invalidates any draft.
  useEffect(() => {
    runId.current += 1;
    setState({ status: 'idle' });
  }, [ticker, asOf]);

  const run = (refresh: boolean) => {
    const id = ++runId.current;
    const previous = state.status === 'done' ? state.data : null;
    setState({ status: 'loading', startedAt: Date.now(), previous });
    setCopied('idle');
    draftCommentary(ticker, { ...(asOf ? { as_of: asOf } : {}), ...(refresh ? { refresh: true } : {}) }).then(
      (data) => id === runId.current && setState({ status: 'done', data }),
      (error: unknown) => id === runId.current && setState({ status: 'error', error, previous }),
    );
  };

  const onCopy = async (c: Commentary) => {
    const ok = await copyText(toPlainText(c, companyName, ticker));
    setCopied(ok ? 'ok' : 'fail');
    window.setTimeout(() => setCopied('idle'), 2500);
  };

  const aiOff = health !== null && !health.ai.available;

  return (
    <section aria-labelledby="commentary-title" className={`panel p-4 sm:p-5 ${state.status === 'done' ? '' : 'no-print'}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="commentary-title" className="font-serif text-xl font-semibold text-ink">
            Credit commentary
          </h2>
          {state.status === 'done' && (
            <p className="mt-0.5 text-[0.8125rem] text-ink-3">
              {state.data.source === 'claude' ? `Drafted by ${state.data.model ?? 'Claude'}` : 'Rule-based note'}
              {', '}
              {formatTime(state.data.generated_at)}
              {state.data.cached ? ' (saved copy)' : ''}
            </p>
          )}
        </div>
        {state.status === 'done' && (
          <div className="no-print flex flex-wrap gap-2">
            <button type="button" className="btn" onClick={() => void onCopy(state.data)}>
              <IconCopy width={15} height={15} />
              {copied === 'ok' ? 'Copied' : copied === 'fail' ? 'Copy failed' : 'Copy as text'}
            </button>
            <button type="button" className="btn" onClick={() => run(true)}>
              <IconRefresh width={15} height={15} />
              Regenerate
            </button>
          </div>
        )}
      </div>
      <p className="sr-only" aria-live="polite">
        {copied === 'ok' ? 'Commentary copied to the clipboard.' : copied === 'fail' ? 'Could not copy to the clipboard.' : ''}
      </p>

      <div className="mt-4">
        {state.status === 'idle' && (
          <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
            <button type="button" className="btn btn-primary" onClick={() => run(false)}>
              <IconSpark width={16} height={16} />
              Draft credit commentary
            </button>
            <p className="max-w-xl text-sm text-ink-2">
              A short note from these figures: summary, strengths, risks, trend and questions for management.
              {aiOff && ' AI drafting is not set up on this server, so you will get a rule-based note.'}
            </p>
          </div>
        )}
        {state.status === 'loading' && <LoadingBody startedAt={state.startedAt} />}
        {state.status === 'error' && (
          <div className="space-y-4">
            <ErrorState error={state.error} onRetry={() => run(false)} compact />
            {state.previous && <CommentaryBody c={state.previous} />}
          </div>
        )}
        {state.status === 'done' && <CommentaryBody c={state.data} />}
      </div>

      {(state.status === 'done' || state.status === 'loading') && (
        <div className="mt-4 space-y-1.5 border-t border-rule pt-3">
          {state.status === 'done' && <FigureCheckLine c={state.data} />}
          <p className="text-[0.8125rem] text-ink-3">
            {state.status === 'done' ? state.data.review_note || DEFAULT_REVIEW_NOTE : DEFAULT_REVIEW_NOTE}
          </p>
        </div>
      )}
      {state.status === 'idle' && <p className="mt-4 text-[0.8125rem] text-ink-3">{DEFAULT_REVIEW_NOTE}</p>}
    </section>
  );
}
