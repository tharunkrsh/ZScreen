import { useId, useState } from 'react';
import { formatRatio, pointYear, tidyDisplay } from '../lib/format';
import { explain } from '../lib/glossary';
import { ratingTone } from '../lib/ratings';
import type { Metric } from '../types';
import { IconChevron } from './Icons';
import { MetricDetail } from './MetricDetail';
import { RatingPill } from './RatingPill';
import { SectorLine } from './SectorPlacement';
import { Sparkline } from './Sparkline';
import { TrendIndicator } from './TrendIndicator';

function sparkLabel(m: Metric): string {
  const pts = m.history.filter((h) => h.value !== null);
  const first = pts[0];
  const last = pts[pts.length - 1];
  if (!first || !last || first === last) return `${m.label}: not enough history to chart`;
  return `${m.label} trend: ${formatRatio(first.value, m.unit)} in ${pointYear(first)} to ${formatRatio(last.value, m.unit)} in ${pointYear(last)}`;
}

export function MetricRow({ metric, year }: { metric: Metric; year?: number }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const panelId = `${id}-detail`;
  const tone = ratingTone(metric.rating);

  return (
    <li className="print-avoid-break border-t border-rule first:border-t-0">
      <button
        type="button"
        data-metric-row=""
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((o) => !o)}
        className="group grid w-full grid-cols-[minmax(0,1fr)_auto] items-start gap-x-4 gap-y-1 rounded-md px-1 py-2 text-left hover:bg-surface-2 sm:grid-cols-[minmax(0,1fr)_4.5rem_6.75rem_8.5rem_6.75rem_1rem] sm:items-center"
      >
        <span className="min-w-0 sm:row-span-1">
          <span className="block font-semibold text-ink" title={explain(metric.label) ?? undefined}>
            {metric.label}
          </span>
          <span className="mt-0.5 block text-sm leading-snug text-ink-2">{metric.reading}</span>
          {metric.sector && <SectorLine s={metric.sector} />}
        </span>
        <span className="num text-right text-lg font-semibold text-ink sm:text-base">{tidyDisplay(metric.display)}</span>
        <span className="col-span-2 flex flex-wrap items-center gap-x-4 gap-y-1 sm:contents">
          <span className="sm:justify-self-start">
            <RatingPill rating={metric.rating} size="sm" />
          </span>
          <span className="sm:justify-self-start">
            <TrendIndicator trend={metric.trend} />
          </span>
          <span className="ml-auto sm:ml-0 sm:justify-self-end">
            <Sparkline values={metric.history.map((h) => h.value)} tone={tone} label={sparkLabel(metric)} />
          </span>
        </span>
        <IconChevron
          width={16}
          height={16}
          className={`no-print hidden text-ink-3 transition-transform group-hover:text-ink sm:block ${open ? 'rotate-90' : ''}`}
        />
      </button>
      <div id={panelId} hidden={!open} className="no-print">
        {open && <MetricDetail metric={metric} year={year} />}
      </div>
    </li>
  );
}
