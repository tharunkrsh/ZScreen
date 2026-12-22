import { useState } from 'react';
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { ratingTone, TONE_TEXT, TONE_VAR } from '../lib/ratings';
import type { CompanyProfile, Summary, SummaryChart, SummaryRow } from '../types';
import { Term } from './Term';

const AXIS = { fontSize: 11, fill: 'var(--ink-3)' };

/** Figures inside evidence text ("1.1×", "$1.3bn", "16%") set in the monospace face. */
function Evidence({ text }: { text: string }) {
  const parts = text.split(/(-?\$?[\d,]+(?:\.\d+)?(?:bn|m|×|%)?)/g);
  return (
    <>
      {parts.map((p, i) =>
        i % 2 === 1 && /\d/.test(p) ? (
          <span key={i} className="num">
            {p}
          </span>
        ) : (
          p
        ),
      )}
    </>
  );
}

function Row({ row }: { row: SummaryRow }) {
  const tone = ratingTone(row.rating);
  return (
    <div className="min-w-0 border-t border-rule py-3">
      <dt className="text-[0.8125rem] text-ink-3">{row.key === 'interest_cover' ? <Term term="Interest cover" /> : row.label}</dt>
      <dd className="m-0">
        <p className={`num mt-1 text-[1.3125rem] font-semibold leading-tight ${TONE_TEXT[tone]}`}>{row.result}</p>
        <p className="mt-1 text-[0.8125rem] leading-snug text-ink-3">
          <Evidence text={row.evidence} />
        </p>
      </dd>
    </div>
  );
}

function fmtX(v: number): string {
  const digits = Math.abs(v) >= 10 ? 0 : Math.abs(v) >= 1 ? 1 : 2;
  return `${Number(v.toFixed(digits))}×`;
}

/** Axis ticks on round steps (1, 2, 2.5 or 5 times a power of ten) covering lo..hi, about four of them. */
export function niceTicks(lo: number, hi: number): number[] {
  if (!Number.isFinite(lo) || !Number.isFinite(hi)) return [];
  if (hi - lo < 1e-9) {
    lo -= 1;
    hi += 1;
  }
  const raw = (hi - lo) / 4;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((f) => f * mag).find((st) => st >= raw) ?? 10 * mag;
  const out: number[] = [];
  for (let t = Math.floor(lo / step) * step; t <= hi + step * 1e-6; t += step) out.push(Number(t.toFixed(10)));
  if (out[out.length - 1] < hi) out.push(Number((out[out.length - 1] + step).toFixed(10)));
  return out;
}

function TrendChart({ chart }: { chart: SummaryChart }) {
  // What the dashed line means, shown while you hover over (or tap) the chart.
  const [active, setActive] = useState(false);
  const data = chart.points.map((p) => ({ year: p.year, value: p.value }));
  const vals = data.map((d) => d.value).filter((v): v is number => v !== null && Number.isFinite(v));
  if (chart.reference) vals.push(chart.reference.value);
  const ticks = niceTicks(Math.min(...vals), Math.max(...vals));
  const last = data[data.length - 1];
  const tone = TONE_VAR[ratingTone(chart.rating)];
  const first = data.find((d) => d.value !== null);
  // The reference label sits just above its line: when the line is near the top, leave room for it
  // (always, so the chart doesn't jump when the label appears).
  const top = ticks[ticks.length - 1];
  const refNearTop = !!chart.reference && top - chart.reference.value <= (top - ticks[0]) * 0.12;

  return (
    <figure className="m-0 mt-4 border-t border-rule pt-4">
      <figcaption className="text-[0.8125rem] text-ink-2">
        {chart.title}, {first?.year} to {last?.year}
      </figcaption>
      <div
        className="mt-2 h-36 w-full"
        role="img"
        aria-label={`${chart.title} by year. ${chart.marked.year}: ${chart.marked.note}.${chart.reference ? ` Dashed line at ${chart.reference.label}.` : ''}`}
        onMouseEnter={() => setActive(true)}
        onMouseLeave={() => setActive(false)}
      >
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: refNearTop ? 20 : 8, right: 12, bottom: 0, left: 0 }}>
            <CartesianGrid stroke="var(--rule)" vertical={false} />
            <XAxis dataKey="year" tick={AXIS} tickLine={false} axisLine={{ stroke: 'var(--rule-strong)' }} interval="preserveStartEnd" minTickGap={16} />
            <YAxis domain={[ticks[0], ticks[ticks.length - 1]]} ticks={ticks} tick={AXIS} tickLine={false} axisLine={false} tickFormatter={fmtX} width={44} />
            {chart.reference && (
              <ReferenceLine
                y={chart.reference.value}
                stroke="var(--ink-3)"
                strokeDasharray="4 4"
                label={active ? { value: chart.reference.label, position: 'insideBottomLeft', fill: 'var(--ink-2)', fontSize: 11 } : undefined}
              />
            )}
            <Tooltip
              cursor={{ stroke: 'var(--rule-strong)' }}
              contentStyle={{ background: 'var(--surface)', border: '1px solid var(--rule)', borderRadius: 2, fontSize: 12, color: 'var(--ink)' }}
              labelStyle={{ color: 'var(--ink-2)' }}
              formatter={(v) => [typeof v === 'number' ? fmtX(v) : 'n/a', chart.title]}
            />
            <Line
              type="linear"
              dataKey="value"
              stroke="var(--ink-2)"
              strokeWidth={1.75}
              connectNulls={false}
              isAnimationActive={false}
              dot={(props: { cx?: number; cy?: number; index?: number }) => {
                const { cx, cy, index } = props;
                if (cx === undefined || cy === undefined || index !== data.length - 1) return <g key={`d${index}`} />;
                return <circle key="marked" cx={cx} cy={cy} r={5} fill="var(--surface)" stroke={tone} strokeWidth={2.5} />;
              }}
              activeDot={{ r: 4 }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-1 text-[0.8125rem] text-ink-2">
        <span aria-hidden="true" style={{ color: tone }}>
          ●{' '}
        </span>
        <span className="font-semibold text-ink">{chart.marked.year}:</span> <Evidence text={chart.marked.note} />
      </p>
    </figure>
  );
}

/** The ten-second view: verdict, one sentence, four rows, one marked chart. */
export function SummaryCard({ summary }: { profile?: CompanyProfile; summary: Summary }) {
  const tone = ratingTone(summary.rating);
  return (
    <section aria-labelledby="summary-title" className="panel p-4 sm:p-6">
      <h2 id="summary-title" className="sr-only">
        Summary
      </h2>
      <p className="text-[0.8125rem] text-ink-3">
        Based on the {summary.year} annual accounts
      </p>
      <p className="mt-1 flex flex-wrap items-baseline gap-x-3">
        <span className={`display-mono text-[2.75rem] font-semibold leading-none tracking-tight ${TONE_TEXT[tone]}`}>{summary.verdict}</span>
        <span className="text-base text-ink-2">credit profile</span>
      </p>
      <p className="mt-3 max-w-[44rem] text-[1.0625rem] leading-relaxed text-ink">{summary.sentence}</p>
      <dl className="mt-4 grid grid-cols-1 gap-x-6 sm:grid-cols-2 lg:grid-cols-4">
        {summary.rows.map((r) => (
          <Row key={r.key} row={r} />
        ))}
      </dl>
      {summary.chart && <TrendChart chart={summary.chart} />}
    </section>
  );
}
