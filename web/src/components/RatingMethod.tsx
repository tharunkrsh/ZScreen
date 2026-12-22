import { RATING_LABEL, RISK_LABELS, riskLevelTone, TONE_TEXT } from '../lib/ratings';
import scale from '../lib/riskScale.json';
import type { CompanyProfile, Rating, RiskBasis, RiskProfile } from '../types';
import { Tex } from './Tex';

/** "4.3x" and "17%" as LaTeX; words such as "no debt" have no number to show. */
function texNumber(display: string | undefined): string {
  const m = /^(-?[\d,.]+)(x|%)$/.exec(display ?? '');
  return m ? ` = ${m[1]!.replace(/,/g, '{,}')}${m[2] === 'x' ? '\\times' : '\\%'}` : '';
}

/** Why there is no number to show: "Here: negative EBITDA, so level 6." */
function noNumber(b: RiskBasis | undefined): string {
  return b && !texNumber(b.display) ? ` Here: ${b.display}, so level ${b.level}.` : '';
}

const pct = (v: number) => Math.round(v * 100);

/** "below 1.5×", "1.5–2×", ... "above 5×" for each of the six levels. */
function bands(cuts: number[], show: (v: number) => string, unit: string, ends: [string, string]): string[] {
  return [
    `${ends[0]} ${show(cuts[0]!)}${unit}`,
    ...cuts.slice(1).map((c, i) => [cuts[i]!, c].sort((a, b) => a - b).map(show).join('–') + unit),
    `${ends[1]} ${show(cuts[cuts.length - 1]!)}${unit}`,
  ];
}
const DEBT_BANDS = bands(scale.debt_ebitda_max, String, '×', ['below', 'above']);
const CASH_BANDS = bands(scale.cash_flow_debt_min, (v) => String(pct(v)), '%', ['above', 'below']);

function ProfileMethod({ risk, rating, usesBookValue }: { risk: RiskProfile; rating: Rating; usesBookValue: boolean }) {
  const debt = risk.basis.find((b) => b.label === 'Debt / EBITDA');
  const cash = risk.basis.find((b) => b.label !== 'Debt / EBITDA');
  const cell = (on: boolean, level: number) => `num py-1 pr-3 ${on ? `font-semibold ${TONE_TEXT[riskLevelTone(level)]}` : ''}`;
  return (
    <div className="space-y-3">
      <p>Two ratios set the level, from 1 (safest) to 6 (riskiest).</p>
      <div>
        <Tex>{`\\frac{\\text{Debt}}{\\text{EBITDA}}${texNumber(debt?.display)}`}</Tex>
        <p>Years of earnings needed to repay the debt. EBITDA is profit before interest, tax, depreciation and amortisation.{noNumber(debt)}</p>
      </div>
      <div>
        <Tex>{`\\frac{\\text{Operating cash flow}}{\\text{Debt}}${texNumber(cash?.display)}`}</Tex>
        <p>Share of the debt that one year’s cash flow could repay.{noNumber(cash)}</p>
      </div>
      <table className="w-full max-w-md border-collapse text-left text-[0.8125rem]">
        <thead>
          <tr className="border-b border-rule text-ink-3">
            <th scope="col" className="py-1 pr-3 font-normal">Level</th>
            <th scope="col" className="py-1 pr-3 font-normal">Debt / EBITDA</th>
            <th scope="col" className="py-1 font-normal">Cash flow / debt</th>
          </tr>
        </thead>
        <tbody>
          {RISK_LABELS.map((name, i) => (
            <tr key={name} className="border-b border-rule">
              <th scope="row" className="py-1 pr-3 font-normal">
                <span className="num">{i + 1}</span> {name}
              </th>
              <td className={cell(debt?.level === i + 1, i + 1)}>{DEBT_BANDS[i]}</td>
              <td className={cell(cash?.level === i + 1, i + 1)}>{CASH_BANDS[i]}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {debt && cash ? (
        <div>
          <p>Average the two levels and round up, towards more risk:</p>
          <Tex>{`\\text{Level} = \\left\\lceil \\frac{${debt.level} + ${cash.level}}{2} \\right\\rceil = ${risk.base_level}`}</Tex>
        </div>
      ) : (
        <p>Only one ratio could be measured here, so it sets the level: {risk.base_level}.</p>
      )}
      <div>
        <p>Then adjust:</p>
        <ul className="mt-1 list-disc space-y-0.5 pl-5">
          <li>EBITDA below {scale.thin_cover_below}× interest: one level riskier.</li>
          <li>Tight liquidity: one level riskier.</li>
          <li>Operating profit below interest: level {scale.uncovered_level} at best.</li>
          <li>
            Altman score in the Distress zone: level {scale.distress_level} at best.
            {usesBookValue && ' Not applied here: this company’s Z′ score uses book value, not market value.'}
          </li>
        </ul>
      </div>
      <p>
        Levels 1–2 are Strong, 3–4 Adequate and 5–6 Weak.{' '}
        <span className="font-semibold text-ink">
          This company: level {risk.level}, {RATING_LABEL[rating]}.
        </span>
      </p>
    </div>
  );
}

const SYMBOLS = { Leverage: 'L', Coverage: 'C', Liquidity: 'Q', Profitability: 'P', 'Cash flow': 'F' } as const;

/** Used when debt isn't reported, so the two debt ratios can't be measured. */
function AverageMethod() {
  const weights = Object.entries(scale.group_weights) as Array<[keyof typeof SYMBOLS, number]>;
  const sum = weights.map(([g, w]) => `${w === 1 ? '' : w}${SYMBOLS[g]}`).join(' + ');
  const total = weights.reduce((t, [, w]) => t + w, 0);
  return (
    <div className="space-y-3">
      <p>Debt or cash flow figures are missing, so the view averages every ratio that can be measured. Each scores 2 (strong), 1 (adequate) or 0 (weak).</p>
      <Tex>{`\\text{Score} = \\frac{${sum}}{${total}}`}</Tex>
      <p>
        The letters are the average scores for leverage (L), interest cover (C), liquidity (Q), profitability (P) and cash flow (F). A group
        with no figures is left out.
      </p>
      <p>
        {scale.strong_from} or more is Strong, {scale.adequate_from} or more is Adequate, and anything lower is Weak.
      </p>
      <ul className="list-disc space-y-0.5 pl-5">
        <li>Operating profit below interest: Adequate at best.</li>
        <li>Altman score in the Distress zone: Adequate at best, or Weak if leverage or interest cover is weak.</li>
      </ul>
    </div>
  );
}

/** How the overall view is worked out, with this company's own numbers in the formulas. */
export default function RatingMethod({ profile }: { profile: CompanyProfile }) {
  const { risk_profile: risk, overall } = profile.snapshot;
  if (!risk) return <AverageMethod />;
  return <ProfileMethod risk={risk} rating={overall} usesBookValue={profile.altman?.primary_model === "Z'"} />;
}
