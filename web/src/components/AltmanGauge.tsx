import { ZText } from './ZText';
import { formatNumber } from '../lib/format';
import type { AltmanModel, Zone } from '../types';

interface Props {
  model: AltmanModel;
  score: number;
  zone: Zone;
  cutoffs: [number, number];
}

/** Horizontal Distress | Grey | Safe band with cutoffs and a marker for the score. */
export function AltmanGauge({ model, score, zone, cutoffs }: Props) {
  const [lo, hi] = cutoffs;
  const min = Math.min(0, Math.floor((score - 0.4) * 2) / 2);
  const max = Math.max(hi + (hi - lo), Math.ceil((score + 0.4) * 2) / 2);
  const pct = (v: number) => ((v - min) / (max - min)) * 100;
  const markerPct = Math.min(Math.max(pct(score), 0), 100);
  const loPct = pct(lo);
  const hiPct = pct(hi);
  // Keep the score label inside the gauge near the edges.
  const labelAlign = markerPct < 12 ? 'translate-x-0' : markerPct > 88 ? '-translate-x-full' : '-translate-x-1/2';

  return (
    <figure
      className="m-0"
      role="img"
      aria-label={`${model} score ${formatNumber(score)}, ${zone} zone. Distress below ${formatNumber(lo)}, Safe above ${formatNumber(hi)}.`}
    >
      <div className="relative pt-8" aria-hidden="true">
        <div className={`absolute top-0 ${labelAlign}`} style={{ left: `${markerPct}%` }}>
          <span className="num whitespace-nowrap rounded bg-ink px-1.5 py-0.5 text-sm font-semibold text-paper">
            <ZText text={model} /> {formatNumber(score)}
          </span>
        </div>
        <div className="flex h-9 overflow-hidden rounded-md text-xs font-semibold">
          <div className="flex items-center justify-center bg-weak-band text-weak" style={{ width: `${loPct}%` }}>
            <span className="truncate px-1">Distress</span>
          </div>
          <div className="flex items-center justify-center bg-adequate-band text-adequate" style={{ width: `${hiPct - loPct}%` }}>
            <span className="truncate px-1">Grey</span>
          </div>
          <div className="flex flex-1 items-center justify-center bg-strong-band text-strong">
            <span className="truncate px-1">Safe</span>
          </div>
        </div>
        {/* Marker line through the band */}
        <div className="absolute bottom-0 top-6 w-0.5 -translate-x-1/2 bg-ink" style={{ left: `${markerPct}%` }} />
        <div
          className="absolute top-[1.375rem] h-0 w-0 -translate-x-1/2 border-x-[5px] border-t-[6px] border-x-transparent border-t-ink"
          style={{ left: `${markerPct}%` }}
        />
      </div>
      <div className="num relative mt-1 h-4 text-xs text-ink-3" aria-hidden="true">
        <span className="absolute -translate-x-1/2" style={{ left: `${loPct}%` }}>
          {formatNumber(lo)}
        </span>
        <span className="absolute -translate-x-1/2" style={{ left: `${hiPct}%` }}>
          {formatNumber(hi)}
        </span>
      </div>
    </figure>
  );
}
