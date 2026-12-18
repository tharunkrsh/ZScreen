import { capitalise } from '../lib/format';
import type { CompanyProfile } from '../types';
import { IconAlert, IconCheck } from './Icons';

export function WarningsList({ profile }: { profile: CompanyProfile }) {
  const latest = profile.years[profile.years.length - 1];
  const all = [...(latest?.warnings ?? []), ...profile.warnings].map((w) => (typeof w === 'string' ? w : JSON.stringify(w)));
  const warnings = Array.from(new Set(all));

  return (
    <section aria-labelledby="dq-title">
      <h2 id="dq-title" className="font-serif text-2xl font-semibold text-ink">
        Data quality
      </h2>
      {warnings.length === 0 ? (
        <p className="mt-3 flex items-center gap-2 text-sm text-ink-2">
          <IconCheck width={16} height={16} className="text-strong" />
          No data-quality warnings for the latest filing{latest ? ` (FY${latest.fiscal_year})` : ''}.
        </p>
      ) : (
        <ul className="mt-3 space-y-2">
          {warnings.map((w) => (
            <li key={w} className="flex gap-2.5 rounded-md border border-adequate/30 bg-adequate-soft px-3 py-2 text-sm text-ink">
              <IconAlert width={16} height={16} className="mt-0.5 shrink-0 text-adequate" />
              <span>{capitalise(w)}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
