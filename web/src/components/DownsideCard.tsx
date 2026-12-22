import { ratingTone, TONE_TEXT } from '../lib/ratings';
import type { Downside } from '../types';
import { Term } from './Term';

function shown(display: string): string {
  return display.replace(/x$/, '×');
}

/** The downside case: the two ratios a lender checks first, recalculated for lower profit. */
export function DownsideCard({ downside }: { downside: Downside }) {
  const { year, falls, rows, lines } = downside;
  return (
    <section aria-labelledby="downside-title" className="panel print-avoid-break p-4 sm:p-6">
      <h2 id="downside-title" className="font-serif text-xl font-semibold text-ink">
        If operating profit falls
      </h2>
      {rows.length > 0 && <p className="mt-0.5 text-[0.8125rem] text-ink-3">Debt, interest and depreciation held at {year} levels.</p>}
      {rows.length > 0 && (
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[20rem] border-collapse text-sm">
            <thead>
              <tr className="border-b border-rule text-ink-3">
                <th scope="col" className="py-2 pr-3 text-left font-normal">
                  <span className="sr-only">Ratio</span>
                </th>
                {falls.map((f) => (
                  <th key={f} scope="col" className="px-2 py-2 text-right font-normal">
                    {f === 0 ? year : <span className="num">{`−${Math.round(f * 100)}%`}</span>}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.key} className="border-b border-rule last:border-b-0">
                  <th scope="row" className="py-2.5 pr-3 text-left font-normal text-ink">
                    <Term term={r.label} />
                  </th>
                  {r.cells.map((c, i) => (
                    <td key={i} className={`num px-2 py-2.5 text-right font-semibold ${TONE_TEXT[ratingTone(c.rating)]}`} title={c.note || undefined}>
                      {shown(c.display)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {lines.length > 0 && (
        <ul className="mt-3 space-y-1 text-[0.9375rem] leading-relaxed text-ink-2">
          {lines.map((l) => (
            <li key={l}>{l}</li>
          ))}
        </ul>
      )}
    </section>
  );
}
