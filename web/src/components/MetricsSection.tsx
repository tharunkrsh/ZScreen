import { METRIC_GROUPS, type CompanyProfile } from '../types';
import { MetricRow } from './MetricRow';
import { Term } from './Term';
import { RatingPill } from './RatingPill';

export function MetricsSection({ profile }: { profile: CompanyProfile }) {
  const latestYear = profile.years[profile.years.length - 1]?.fiscal_year;
  const groups = METRIC_GROUPS.map((g) => ({ group: g, metrics: profile.metrics.filter((m) => m.group === g) })).filter(
    (g) => g.metrics.length > 0,
  );
  // Anything in a group we don't know about still gets shown.
  const known = new Set<string>(METRIC_GROUPS);
  const other = profile.metrics.filter((m) => !known.has(m.group));

  return (
    <section aria-labelledby="ratios-title">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="ratios-title" className="font-serif text-2xl font-semibold text-ink">
          Credit ratios
        </h2>
        <p className="no-print text-sm text-ink-3">Select a ratio to see its formula, sources and history.</p>
      </div>
      <div className="mt-3 space-y-3">
        {groups.map(({ group, metrics }) => (
          <section key={group} aria-labelledby={`grp-${group}`} className="panel px-3 py-2 sm:px-4">
            <div className="flex items-center justify-between gap-3 border-b border-rule pb-2 pt-1">
              <h3 id={`grp-${group}`} className="font-serif text-lg font-semibold text-ink">
                <Term term={group} />
              </h3>
              {!profile.financial_company && <RatingPill rating={profile.snapshot.group_ratings[group] ?? 'n/a'} size="sm" />}
            </div>
            <ul>
              {metrics.map((m) => (
                <MetricRow key={m.key} metric={m} year={latestYear} />
              ))}
            </ul>
          </section>
        ))}
        {other.length > 0 && (
          <section aria-label="Other ratios" className="panel px-3 py-2 sm:px-4">
            <ul>
              {other.map((m) => (
                <MetricRow key={m.key} metric={m} year={latestYear} />
              ))}
            </ul>
          </section>
        )}
      </div>
    </section>
  );
}
