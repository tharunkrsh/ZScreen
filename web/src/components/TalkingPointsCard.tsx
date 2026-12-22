import { useState } from 'react';
import { copyText } from '../lib/clipboard';
import type { CompanyProfile, TalkingPoints } from '../types';
import { IconCopy } from './Icons';
import { ZText } from './ZText';

function Points({ title, items, tone }: { title: string; items: string[]; tone: 'strong' | 'weak' | 'na' }) {
  if (!items.length) return null;
  const mark = tone === 'strong' ? 'bg-strong' : tone === 'weak' ? 'bg-weak' : 'bg-rule-strong';
  return (
    <div>
      <h3 className="text-sm font-semibold text-ink">{title}</h3>
      <ul className="mt-1.5 space-y-1">
        {items.map((s) => (
          <li key={s} className="flex gap-2.5 text-[0.9375rem] leading-relaxed text-ink-2">
            <span aria-hidden="true" className={`mt-[0.6rem] h-1.5 w-1.5 shrink-0 rounded-full ${mark}`} />
            <span>
              <ZText text={s} />
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function talkingPointsText(tp: TalkingPoints, name: string, ticker: string): string {
  const list = (items: string[]) => items.map((s) => `- ${s}`).join('\n');
  return [
    `${name} (${ticker}): interview talking points`,
    '',
    'For lending',
    list(tp.for),
    '',
    'Against lending',
    list(tp.against),
    '',
    'Trend',
    tp.trend,
    '',
    'Questions to ask management',
    list(tp.questions),
    '',
    'From ZScreen: generic rules of thumb on annual-report figures, not a credit rating. Check against the filing.',
  ].join('\n');
}

/** Rule-based points for and against lending, for interview and case-study preparation. */
export function TalkingPointsCard({ profile }: { profile: CompanyProfile }) {
  const [copied, setCopied] = useState<'idle' | 'ok' | 'fail'>('idle');
  const tp = profile.talking_points;
  if (!tp) return null;

  const onCopy = async () => {
    const ok = await copyText(talkingPointsText(tp, profile.name, profile.ticker));
    setCopied(ok ? 'ok' : 'fail');
    window.setTimeout(() => setCopied('idle'), 2500);
  };

  return (
    <section aria-labelledby="talking-title" className="panel print-avoid-break p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="talking-title" className="font-serif text-xl font-semibold text-ink">
            Interview talking points
          </h2>
          <p className="mt-0.5 text-[0.8125rem] text-ink-3">Would you lend? Points for each side: the call is yours.</p>
        </div>
        <button type="button" className="btn no-print" onClick={() => void onCopy()}>
          <IconCopy width={15} height={15} />
          {copied === 'ok' ? 'Copied' : copied === 'fail' ? 'Copy failed' : 'Copy as text'}
        </button>
      </div>
      <p className="sr-only" aria-live="polite">
        {copied === 'ok' ? 'Talking points copied to the clipboard.' : copied === 'fail' ? 'Could not copy to the clipboard.' : ''}
      </p>
      <div className="mt-3 space-y-4">
        <div className="grid gap-4 md:grid-cols-2">
          <Points title="For lending" items={tp.for} tone="strong" />
          <Points title="Against lending" items={tp.against} tone="weak" />
        </div>
        <div>
          <h3 className="text-sm font-semibold text-ink">Trend</h3>
          <p className="mt-1 max-w-[46rem] text-[0.9375rem] leading-relaxed text-ink-2">
            <ZText text={tp.trend} />
          </p>
        </div>
        <Points title="Questions to ask management" items={tp.questions} tone="na" />
      </div>
    </section>
  );
}
