import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { formatRatio, yearOf } from '../lib/format';
import type { Metric } from '../types';

const AXIS = { fontSize: 11, fill: 'var(--ink-3)' };

/** Ten-year history of one ratio with the strong and weak thresholds drawn in. */
export function HistoryChart({ metric }: { metric: Metric }) {
  const data = metric.history.map((h) => ({ year: yearOf(h.period_end), value: h.value }));
  const nums = data.map((d) => d.value).filter((v): v is number => v !== null && Number.isFinite(v));
  const { strong, weak } = metric.thresholds;
  const lo = Math.min(...nums, strong, weak);
  const hi = Math.max(...nums, strong, weak);
  const pad = (hi - lo || Math.abs(hi) || 1) * 0.12;
  const domain: [number, number] = [lo - pad, hi + pad];
  const fmt = (v: number) => formatRatio(v, metric.unit, metric.unit === '%' ? 0 : 1);

  if (nums.length === 0) {
    return <p className="text-sm text-ink-3">No history to chart.</p>;
  }

  return (
    <figure className="m-0">
      <div className="h-52 w-full" role="img" aria-label={`${metric.label} by year, with strong threshold at ${fmt(strong)} and weak at ${fmt(weak)}.`}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 52, bottom: 0, left: 0 }}>
            <CartesianGrid stroke="var(--rule)" strokeDasharray="0" vertical={false} />
            <XAxis dataKey="year" tick={AXIS} tickLine={false} axisLine={{ stroke: 'var(--rule-strong)' }} interval="preserveStartEnd" minTickGap={12} />
            <YAxis domain={domain} tick={AXIS} tickLine={false} axisLine={false} tickFormatter={fmt} width={48} tickCount={5} />
            <ReferenceLine
              y={strong}
              stroke="var(--strong)"
              strokeDasharray="5 4"
              label={{ value: 'Strong', position: 'right', fill: 'var(--strong)', fontSize: 11 }}
            />
            <ReferenceLine
              y={weak}
              stroke="var(--weak)"
              strokeDasharray="5 4"
              label={{ value: 'Weak', position: 'right', fill: 'var(--weak)', fontSize: 11 }}
            />
            <Tooltip
              cursor={{ stroke: 'var(--rule-strong)' }}
              contentStyle={{ background: 'var(--surface)', border: '1px solid var(--rule)', borderRadius: 6, fontSize: 12, color: 'var(--ink)' }}
              labelStyle={{ color: 'var(--ink-2)' }}
              formatter={(v) => [typeof v === 'number' ? formatRatio(v, metric.unit) : 'n/a', metric.label]}
            />
            <Line
              type="monotone"
              dataKey="value"
              stroke="var(--accent)"
              strokeWidth={2}
              dot={{ r: 2.5, fill: 'var(--accent)', strokeWidth: 0 }}
              activeDot={{ r: 4 }}
              connectNulls={false}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </figure>
  );
}
