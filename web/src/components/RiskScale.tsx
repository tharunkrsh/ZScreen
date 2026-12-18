import { RISK_LABELS, TONE_FILL, type Tone } from '../lib/ratings';
import type { RiskLevel } from '../types';

interface Props {
  level: RiskLevel;
  baseLevel: RiskLevel;
  /** Colour of the current cell; follows snapshot.overall. */
  tone: Tone;
}

/** Six cells, Minimal to Highly leveraged, with the current level filled in. */
export function RiskScale({ level, baseLevel, tone }: Props) {
  const current = RISK_LABELS[level - 1] ?? '';
  const base = RISK_LABELS[baseLevel - 1] ?? '';
  const label =
    `Financial risk profile: level ${level} of 6, ${current}.` +
    (baseLevel !== level ? ` Level ${baseLevel}, ${base}, before adjustments.` : '') +
    ' Scale runs from 1, Minimal, to 6, Highly leveraged.';

  return (
    <figure className="m-0 w-full max-w-[26rem]" role="img" aria-label={label}>
      <div className="grid grid-cols-6 gap-1" aria-hidden="true">
        {RISK_LABELS.map((name, i) => {
          const n = i + 1;
          const isCurrent = n === level;
          const isBase = n === baseLevel && baseLevel !== level;
          return (
            <div
              key={name}
              title={`${n}. ${name}${isCurrent ? ' (this company)' : isBase ? ' (before adjustments)' : ''}`}
              className={`num flex h-7 items-center justify-center border text-xs font-semibold ${
                isCurrent
                  ? `${TONE_FILL[tone]} border-ink print:border-2`
                  : isBase
                    ? 'border-dashed border-ink-3 bg-surface-2 text-ink-2'
                    : 'border-rule-strong bg-surface-2 text-ink-3'
              }`}
            >
              {n}
            </div>
          );
        })}
      </div>
      <figcaption className="mt-1 flex justify-between text-[0.6875rem] text-ink-3" aria-hidden="true">
        <span>Minimal</span>
        <span>Highly leveraged</span>
      </figcaption>
    </figure>
  );
}
