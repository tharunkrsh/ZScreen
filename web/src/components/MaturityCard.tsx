import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { useCurrency } from '../lib/currency';
import { capitalise, formatMoney as fmtMoney } from '../lib/format';
import type { CompanyProfile } from '../types';

const AXIS = { fontSize: 11, fill: 'var(--ink-3)' };

/** Axis label short enough for six bars on a phone: "2027" stays, "After 2031" → "Later".
 *  Older data says "FY2027": the FY is dropped. The tooltip and description keep the full label. */
export function shortBucket(label: string): string {
  if (label.startsWith('After')) return 'Later';
  return label.replace(/^FY/, '');
}

/** The debt maturity wall: principal due each year from the 10-K debt note, against cash on hand. */
export function MaturityCard({ profile }: { profile: CompanyProfile }) {
  const currency = useCurrency();
  const formatMoney = (v: number | null | undefined) => fmtMoney(v, currency);
  const wall = profile.maturities;
  if (!wall) return null;
  const data = wall.buckets.map((b, i) => ({ label: b.label, amount: b.amount, near: i < 2 }));
  const cash = wall.cash;
  const cashLabel = wall.cash_label ?? 'cash';
  const due = wall.due_2y;
  const covered = cash !== null && due !== null && cash >= due;
  const nums = data.map((d) => d.amount ?? 0);
  const hi = Math.max(...nums, cash ?? 0) * 1.1 || 1;
  const summary =
    due === null
      ? null
      : `${formatMoney(due)} due in the next two years${wall.share_2y !== null ? ` (${Math.round(wall.share_2y * 100)}% of ${wall.share_of ?? 'scheduled debt'})` : ''}` +
        (cash !== null ? `, against ${formatMoney(cash)} of ${cashLabel}. ${covered ? 'That covers it.' : 'It needs refinancing or cash flow to repay the rest.'}` : '.');

  return (
    <section aria-labelledby="maturity-title" className="panel print-avoid-break p-4 sm:p-5">
      <h2 id="maturity-title" className="font-serif text-xl font-semibold text-ink">
        Debt due by year
      </h2>
      <p className="mt-0.5 text-[0.8125rem] text-ink-3">
        The maturity wall: when the principal falls due, against {cashLabel} at the end of {wall.fiscal_year}.
      </p>
      {summary && (
        <p className="mt-2 max-w-[46rem] text-[0.9375rem] leading-relaxed text-ink-2" data-testid="maturity-summary">
          {summary}
        </p>
      )}
      <figure className="m-0 mt-3">
        <div
          className="h-56 w-full"
          role="img"
          aria-label={`Debt due by year: ${data.map((d) => `${d.label} ${formatMoney(d.amount)}`).join(', ')}. ${capitalise(cashLabel)}: ${formatMoney(cash)}.`}
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} margin={{ top: 8, right: 52, bottom: 0, left: 0 }}>
              <CartesianGrid stroke="var(--rule)" vertical={false} />
              <XAxis dataKey="label" tick={AXIS} tickLine={false} axisLine={{ stroke: 'var(--rule-strong)' }} interval={0} tickFormatter={shortBucket} />
              <YAxis domain={[0, hi]} tick={AXIS} tickLine={false} axisLine={false} tickFormatter={(v: number) => formatMoney(v)} width={56} tickCount={5} />
              {cash !== null && (
                <ReferenceLine
                  y={cash}
                  stroke="var(--strong)"
                  strokeDasharray="5 4"
                  label={{ value: 'Cash', position: 'right', fill: 'var(--strong)', fontSize: 11 }}
                />
              )}
              <Tooltip
                cursor={{ fill: 'var(--rule)' }}
                contentStyle={{ background: 'var(--surface)', border: '1px solid var(--rule)', borderRadius: 6, fontSize: 12, color: 'var(--ink)' }}
                labelStyle={{ color: 'var(--ink-2)' }}
                formatter={(v) => [typeof v === 'number' ? formatMoney(v) : 'not found', 'Principal due']}
              />
              <Bar dataKey="amount" isAnimationActive={false} radius={[2, 2, 0, 0]}>
                {data.map((d) => (
                  <Cell key={d.label} fill={d.near && !covered ? 'var(--weak)' : 'var(--accent)'} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
        <figcaption className="mt-2 text-xs text-ink-3">
          {wall.source}.{wall.complete ? '' : ' Some years couldn’t be found in the filing’s data.'}
          {wall.operating_cash_flow !== null && ` Operating cash flow last year: ${formatMoney(wall.operating_cash_flow)}.`}
        </figcaption>
      </figure>
    </section>
  );
}
