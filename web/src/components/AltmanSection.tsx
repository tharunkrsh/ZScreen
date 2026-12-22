import { ZText } from './ZText';
import { CartesianGrid, Line, LineChart, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { formatNumber } from '../lib/format';
import { TONE_VAR, zoneTone } from '../lib/ratings';
import type { AltmanLatest, AltmanModel, AltmanScores, AltmanTerm, CompanyProfile, Zone } from '../types';
import { ZonePill } from './RatingPill';
import { SectorLine } from './SectorPlacement';
import { Term } from './Term';

const COEFFICIENTS: Record<AltmanModel, Partial<Record<AltmanTerm, number>>> = {
  Z: { x1: 1.2, x2: 1.4, x3: 3.3, x4: 0.6, x5: 1.0 },
  "Z'": { x1: 0.717, x2: 0.847, x3: 3.107, x4: 0.42, x5: 0.998 },
  "Z''": { x1: 6.56, x2: 3.26, x3: 6.72, x4: 1.05 },
};

function termName(term: AltmanTerm, model: AltmanModel): string {
  switch (term) {
    case 'x1':
      return 'Working capital / total assets';
    case 'x2':
      return 'Retained earnings / total assets';
    case 'x3':
      return 'EBIT / total assets';
    case 'x4':
      return model === 'Z' ? 'Market value of equity / total liabilities' : 'Book equity / total liabilities';
    case 'x5':
      return 'Sales / total assets';
  }
}

const TERM_HINT: Record<AltmanTerm, string> = {
  x1: 'Short-term liquidity',
  x2: 'Profits kept over the years',
  x3: 'Operating earning power',
  x4: 'Equity cushion over debts',
  x5: 'How hard assets work',
};

function ratioFor(a: AltmanScores, term: AltmanTerm, model: AltmanModel): number | null {
  if (term === 'x4') return model === 'Z' ? a.ratios.x4_market : a.ratios.x4_book;
  return a.ratios[term];
}

function scoreFor(a: AltmanScores, model: AltmanModel): { score: number | null; zone: Zone | null } {
  if (model === 'Z') return { score: a.z, zone: a.z_zone };
  if (model === "Z'") return { score: a.z1 ?? null, zone: a.z1_zone ?? null };
  return { score: a.z2, zone: a.z2_zone };
}

interface ChartRow {
  year: string;
  score: number | null;
  zone: Zone | null;
}

interface DotProps {
  cx?: number;
  cy?: number;
  index?: number;
  payload?: ChartRow;
}

function ZoneDot({ cx, cy, index, payload }: DotProps) {
  if (cx === undefined || cy === undefined || !payload || payload.score === null) return <g key={`d-${index ?? 0}`} />;
  return <circle key={`d-${index ?? 0}`} cx={cx} cy={cy} r={4} fill={TONE_VAR[zoneTone(payload.zone)]} stroke="var(--surface)" strokeWidth={1.5} />;
}

const bandLabel = (value: string, fill: string) => ({ value, position: 'insideTopRight' as const, fill, fontSize: 11, fontWeight: 600 });

function ScoreChart({ rows, model, cutoffs }: { rows: ChartRow[]; model: AltmanModel; cutoffs: [number, number] }) {
  const [lo, hi] = cutoffs;
  const nums = rows.map((r) => r.score).filter((v): v is number => v !== null);
  const min = Math.min(0, Math.floor(Math.min(...nums) - 0.3));
  const max = Math.max(hi + (hi - lo), Math.ceil(Math.max(...nums) + 0.3));
  const label = `${model} score by year. Distress below ${formatNumber(lo)}, Safe above ${formatNumber(hi)}.`;

  return (
    <div className="h-64 w-full" role="img" aria-label={label}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={rows} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
          <ReferenceArea y1={min} y2={lo} fill="var(--weak-band)" fillOpacity={0.55} stroke="none" ifOverflow="hidden" label={bandLabel('Distress', 'var(--weak)')} />
          <ReferenceArea y1={lo} y2={hi} fill="var(--adequate-band)" fillOpacity={0.55} stroke="none" ifOverflow="hidden" label={bandLabel('Grey', 'var(--adequate)')} />
          <ReferenceArea y1={hi} y2={max} fill="var(--strong-band)" fillOpacity={0.55} stroke="none" ifOverflow="hidden" label={bandLabel('Safe', 'var(--strong)')} />
          <CartesianGrid stroke="var(--rule)" strokeOpacity={0.6} vertical={false} />
          <XAxis dataKey="year" tick={{ fontSize: 11, fill: 'var(--ink-3)' }} tickLine={false} axisLine={{ stroke: 'var(--rule-strong)' }} minTickGap={12} />
          <YAxis
            domain={[min, max]}
            ticks={[min, lo, hi, max].filter((v, i, a) => a.indexOf(v) === i)}
            tick={{ fontSize: 11, fill: 'var(--ink-3)' }}
            tickFormatter={(v: number) => formatNumber(v)}
            tickLine={false}
            axisLine={false}
            width={44}
          />
          <Tooltip
            cursor={{ stroke: 'var(--rule-strong)' }}
            contentStyle={{ background: 'var(--surface)', border: '1px solid var(--rule)', borderRadius: 6, fontSize: 12, color: 'var(--ink)' }}
            labelStyle={{ color: 'var(--ink-2)' }}
            formatter={(v, _n, item) => {
              const row = (item as { payload?: ChartRow }).payload;
              return [typeof v === 'number' ? `${formatNumber(v)}${row?.zone ? ` (${row.zone})` : ''}` : 'n/a', model];
            }}
          />
          <Line type="monotone" dataKey="score" stroke="var(--ink)" strokeWidth={2} dot={ZoneDot} activeDot={{ r: 5 }} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

function Contributions({ altman }: { altman: AltmanLatest }) {
  const model = altman.primary_model;
  const contrib = altman.contributions[model] ?? {};
  const terms = (['x1', 'x2', 'x3', 'x4', 'x5'] as const).filter((t) => contrib[t] !== undefined);
  const maxAbs = Math.max(...terms.map((t) => Math.abs(contrib[t] ?? 0)), 0.0001);
  const anyNegative = terms.some((t) => (contrib[t] ?? 0) < 0);

  return (
    <table className="w-full border-collapse text-left text-sm">
      <caption className="sr-only">What makes up the latest <ZText text={model} /> score</caption>
      <thead>
        <tr className="border-b border-rule-strong text-xs text-ink-3">
          <th scope="col" className="py-2 pr-3 font-medium">
            Component
          </th>
          <th scope="col" className="py-2 pr-3 text-right font-medium">
            Ratio
          </th>
          <th scope="col" className="hidden py-2 pr-3 text-right font-medium sm:table-cell">
            Weight
          </th>
          <th scope="col" className="py-2 pr-3 text-right font-medium">
            Adds
          </th>
          <th scope="col" className="hidden w-[28%] py-2 font-medium md:table-cell">
            <span className="sr-only">Share of score</span>
          </th>
        </tr>
      </thead>
      <tbody>
        {terms.map((t) => {
          const c = contrib[t] ?? 0;
          const w = (Math.abs(c) / maxAbs) * (anyNegative ? 50 : 100);
          return (
            <tr key={t} className="border-b border-rule align-top">
              <th scope="row" className="py-2 pr-3 font-normal">
                <span className="block text-ink">{termName(t, model)}</span>
                <span className="block text-xs text-ink-3">{TERM_HINT[t]}</span>
              </th>
              <td className="num py-2 pr-3 text-right text-ink-2">{formatNumber(ratioFor(altman, t, model))}</td>
              <td className="num hidden py-2 pr-3 text-right text-ink-3 sm:table-cell">{formatNumber(COEFFICIENTS[model][t] ?? null)}</td>
              <td className="num py-2 pr-3 text-right font-semibold text-ink">{formatNumber(c)}</td>
              <td className="hidden py-2 align-middle md:table-cell" aria-hidden="true">
                <div className="relative h-2.5 w-full">
                  {anyNegative && <div className="absolute inset-y-[-3px] left-1/2 w-px bg-rule-strong" />}
                  <div
                    className={`absolute h-full rounded-sm ${c < 0 ? 'bg-weak' : 'bg-accent'}`}
                    style={
                      anyNegative
                        ? c < 0
                          ? { right: '50%', width: `${w}%` }
                          : { left: '50%', width: `${w}%` }
                        : { left: 0, width: `${w}%` }
                    }
                  />
                </div>
              </td>
            </tr>
          );
        })}
      </tbody>
      <tfoot>
        <tr>
          <th scope="row" className="py-2 pr-3 font-semibold text-ink">
            <ZText text={model} /> score
          </th>
          <td className="py-2 pr-3" />
          <td className="hidden py-2 pr-3 sm:table-cell" />
          <td className="num py-2 pr-3 text-right font-semibold text-ink">{formatNumber(altman.primary_score)}</td>
          <td className="hidden py-2 md:table-cell">
            <ZonePill zone={altman.primary_zone} size="sm" />
          </td>
        </tr>
      </tfoot>
    </table>
  );
}

export function AltmanSection({ profile }: { profile: CompanyProfile }) {
  const altman = profile.altman;
  if (!altman) return null;
  const model = altman.primary_model;
  const rows: ChartRow[] = profile.years.map((y) => {
    const s = y.altman ? scoreFor(y.altman, model) : { score: null, zone: null };
    return { year: String(y.fiscal_year), ...s };
  });
  const hasHistory = rows.filter((r) => r.score !== null).length >= 2;
  const latestYear = profile.years[profile.years.length - 1];

  return (
    <section aria-labelledby="altman-title" className="panel p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="altman-title" className="font-serif text-2xl font-semibold text-ink">
          Altman <ZText text={model} /> over time
        </h2>
        <ZonePill zone={altman.primary_zone} />
      </div>
      <p className="mt-1 max-w-prose text-sm text-ink-2"><ZText text={altman.reading} /></p>
      {altman.moves_verdict === false && (
        <p className="mt-1 max-w-prose text-[0.8125rem] text-ink-3">
          <ZText text="Shown for reference: Z' uses book equity because no market value is available here, and book equity understates listed companies with large buybacks or intangibles. It doesn't move the credit profile." />
        </p>
      )}
      {altman.sector && <SectorLine s={altman.sector} />}
      {altman.check_next && altman.check_next.length > 0 && (
        <div className="mt-3 border-l-2 border-rule-strong pl-3" data-testid="check-next">
          <p className="text-sm font-semibold text-ink">Check next</p>
          <p className="text-[0.8125rem] text-ink-3">The score flags risk; these show whether the company can pay its way.</p>
          <dl className="mt-1.5 grid gap-x-4 gap-y-1 text-sm sm:grid-cols-[auto_minmax(0,1fr)]">
            {altman.check_next.map((c) => (
              <div key={c.label} className="contents">
                <dt className="text-ink-2">
                  <Term term={c.label} />
                </dt>
                <dd className="m-0 text-ink">{c.text.replace(/-\$/g, '−$')}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}

      <div className="mt-4 grid gap-6 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
        <div className="min-w-0 print:hidden">
          {hasHistory ? (
            <ScoreChart rows={rows} model={model} cutoffs={altman.cutoffs[model]} />
          ) : (
            <p className="text-sm text-ink-3">Only one year is scored, so there is no history to chart.</p>
          )}
        </div>
        <div className="min-w-0">
          <h3 className="text-sm font-medium text-ink-2">
            What makes up the latest score{latestYear ? ` (${latestYear.fiscal_year})` : ''}
          </h3>
          <div className="mt-2">
            <Contributions altman={altman} />
          </div>
        </div>
      </div>

      <dl className="mt-4 grid gap-x-8 gap-y-2 border-t border-rule pt-3 text-sm sm:grid-cols-2">
        <div>
          <dt className="text-xs text-ink-3">Why this model</dt>
          <dd className="mt-0.5 text-ink"><ZText text={altman.why_model} /></dd>
        </div>
        <div>
          <dt className="text-xs text-ink-3">Market value of equity</dt>
          <dd className="mt-0.5 text-ink">
            {altman.market_equity_source ? sentenceCase(altman.market_equity_source) : 'Not available; book equity used instead.'}
            {altman.z !== null && altman.z2 !== null && (
              <span className="num mt-1 block text-ink-3">
                Original Z {formatNumber(altman.z)} ({altman.z_zone}), Z″ {formatNumber(altman.z2)} ({altman.z2_zone}).
              </span>
            )}
          </dd>
        </div>
      </dl>
    </section>
  );
}

function sentenceCase(s: string): string {
  const t = s.replace(/\bx\b/g, '×');
  return t.charAt(0).toUpperCase() + t.slice(1) + (t.endsWith('.') ? '' : '.');
}
