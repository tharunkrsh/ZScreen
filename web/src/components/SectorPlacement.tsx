import type { SectorPlacement } from '../types';

const LEVEL_WORDS: Record<SectorPlacement['level'], string> = {
  industry: 'SIC industry',
  'major group': 'SIC major group',
  division: 'SIC division',
};

function quartileTone(q: number): string {
  return q === 1 ? 'text-strong' : q === 4 ? 'text-weak' : 'text-ink-2';
}

/** One line under a ratio: "Sector median 2.1x · bottom quartile of 61 in Pharmaceutical preparations". */
export function SectorLine({ s }: { s: SectorPlacement }) {
  return (
    <span className="mt-0.5 block text-xs leading-snug text-ink-3" data-testid="sector-line">
      Sector median <span className="num text-ink-2">{s.median_display}</span>
      {' · '}
      <span className={`font-medium ${quartileTone(s.quartile)}`}>{s.quartile_label}</span> of{' '}
      <span className="num">{s.n}</span> in {s.group}
    </span>
  );
}

/** The four quarters of the peer group, worst on the left, with this company's quarter marked. */
export function QuartileStrip({ s, display }: { s: SectorPlacement; display: string }) {
  // Quarter index from the left: worst (bottom quartile) = 0 ... best (top quartile) = 3.
  const at = 4 - s.quartile;
  const names = ['Bottom', 'Third', 'Second', 'Top'];
  return (
    <div>
      <h4 className="text-xs text-ink-3">Against its sector</h4>
      <p className="mt-0.5 text-sm text-ink">
        {s.n} companies in {s.group} <span className="text-ink-3">({LEVEL_WORDS[s.level]})</span>. This company is in the{' '}
        <span className={`font-medium ${quartileTone(s.quartile)}`}>{s.quartile_label}</span>.
      </p>
      <div
        className="mt-2"
        role="img"
        aria-label={`${display}: ${s.quartile_label} of ${s.n} companies in ${s.group}. Bottom-quartile boundary ${s.bottom_display}, median ${s.median_display}, top-quartile boundary ${s.top_display}.`}
      >
        <div className="grid grid-cols-4 gap-0.5">
          {names.map((n, i) => (
            <div
              key={n}
              className={`relative flex h-7 items-center justify-center text-[0.6875rem] ${
                i === at ? 'bg-accent text-paper font-semibold' : 'bg-surface-2 text-ink-3'
              }`}
            >
              {i === at ? display : n}
            </div>
          ))}
        </div>
        <div className="num mt-1 grid grid-cols-4 text-[0.6875rem] text-ink-3">
          <span className="col-start-2 -translate-x-1/2">{s.bottom_display}</span>
          <span className="-translate-x-1/2">{s.median_display}</span>
          <span className="-translate-x-1/2">{s.top_display}</span>
        </div>
      </div>
      <p className="mt-1.5 text-xs text-ink-3">Context only: the rating uses fixed rules of thumb, not the sector.</p>
    </div>
  );
}
