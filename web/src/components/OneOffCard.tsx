import { ratingTone, TONE_TEXT } from '../lib/ratings';
import type { OneOffs } from '../types';
import { Term } from './Term';

function shown(display: string): string {
  return display.replace(/x$/, '×');
}

/** Large one-off gains or write-downs inside the latest operating profit, and the ratios without them. */
export function OneOffCard({ oneOffs, practice = false }: { oneOffs: OneOffs; /** A made-up practice company. */ practice?: boolean }) {
  const { headline, meaning, repeats, rows } = oneOffs;
  return (
    <section aria-labelledby="oneoff-title" className="panel print-avoid-break p-4 sm:p-6">
      <h2 id="oneoff-title" className="font-serif text-xl font-semibold text-ink">
        One-off items in profit
      </h2>
      <p className="mt-2 text-[0.9375rem] leading-relaxed text-ink">{headline}</p>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full min-w-[18rem] border-collapse text-sm">
          <thead>
            <tr className="border-b border-rule text-ink-3">
              <th scope="col" className="py-2 pr-3 text-left font-normal">
                <span className="sr-only">Figure</span>
              </th>
              <th scope="col" className="px-2 py-2 text-right font-normal">
                As reported
              </th>
              <th scope="col" className="px-2 py-2 text-right font-normal">
                Without
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.key} className="border-b border-rule last:border-b-0">
                <th scope="row" className="py-2.5 pr-3 text-left font-normal text-ink">
                  <Term term={r.label} />
                </th>
                {[r.reported, r.without].map((c, i) => (
                  <td key={i} className={`num px-2 py-2.5 text-right font-semibold ${r.key === 'ebit' ? 'text-ink' : TONE_TEXT[ratingTone(c.rating)]}`}>
                    {shown(c.display)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ul className="mt-3 space-y-1 text-[0.9375rem] leading-relaxed text-ink-2">
        {[...meaning, ...repeats].map((l) => (
          <li key={l}>{l}</li>
        ))}
      </ul>
      <p className="mt-3 text-[0.8125rem] text-ink-3">
        {practice
          ? 'The rest of this analysis uses the reported figures.'
          : 'The credit profile and every other ratio on this page use the reported figures. A company can have other one-off items that ZScreen couldn’t find.'}
      </p>
    </section>
  );
}
