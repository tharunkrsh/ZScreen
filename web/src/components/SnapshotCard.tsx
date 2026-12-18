import { ZText } from './ZText';
import { RATING_LABEL, ratingTone, TONE_BORDER, TONE_TEXT } from '../lib/ratings';
import { formatNumber, humaniseReason, pluralise, prettyZ } from '../lib/format';
import { METRIC_GROUPS, type CompanyProfile, type Rating } from '../types';
import { AltmanGauge } from './AltmanGauge';
import { Disclosure } from './Disclosure';
import { ToneIcon } from './Icons';
import { RatingPill, ZonePill } from './RatingPill';

function OverallBadge({ rating }: { rating: Rating }) {
  const tone = ratingTone(rating);
  return (
    <p className={`flex items-center gap-2.5 ${TONE_TEXT[tone]}`}>
      <ToneIcon tone={tone} width={30} height={30} />
      <span className="display-mono font-serif text-[2.5rem] font-semibold leading-none tracking-tight">{RATING_LABEL[rating]}</span>
    </p>
  );
}

export function SnapshotCard({ profile }: { profile: CompanyProfile }) {
  const { snapshot, altman } = profile;
  const tone = ratingTone(snapshot.overall);
  const rated = snapshot.counts.strong + snapshot.counts.adequate + snapshot.counts.weak;
  const total = rated + snapshot.counts['n/a'];
  const altZone = altman ? (altman.primary_model === 'Z' ? altman.z2_zone : altman.z_zone) : null;
  const altScore = altman ? (altman.primary_model === 'Z' ? altman.z2 : altman.z) : null;
  const altModel = altman?.primary_model === 'Z' ? 'Z″' : 'Z';

  return (
    <section aria-labelledby="snapshot-title" className={`panel overflow-hidden border-l-4 ${TONE_BORDER[tone]}`}>
      <div className="grid md:grid-cols-[minmax(0,1.45fr)_minmax(0,1fr)] print:grid-cols-[minmax(0,1.45fr)_minmax(0,1fr)]">
        <div className="p-5 sm:p-7">
          <h2 id="snapshot-title" className="text-sm font-medium text-ink-2">
            Overall credit view
          </h2>
          <div className="mt-3">
            <OverallBadge rating={snapshot.overall} />
          </div>
          <p className="mt-4 max-w-[40rem] font-serif text-[1.3125rem] leading-snug text-ink">{snapshot.headline}</p>

          {snapshot.key_points.length > 0 && (
            <ul className="mt-4 max-w-[40rem] space-y-2">
              {snapshot.key_points.map((p) => (
                <li key={p} className="flex gap-2.5 text-[0.9375rem] leading-relaxed text-ink-2">
                  <span aria-hidden="true" className="mt-[0.6rem] h-1 w-3 shrink-0 rounded-full bg-rule-strong" />
                  <span>{p}</span>
                </li>
              ))}
            </ul>
          )}

          <div className="mt-6 border-t border-rule pt-4">
            <h3 className="sr-only">Ratings by group</h3>
            <ul className="flex flex-wrap gap-x-5 gap-y-3">
              {METRIC_GROUPS.map((g) => (
                <li key={g} className="flex flex-col gap-1">
                  <span className="text-xs text-ink-3">{g}</span>
                  <RatingPill rating={snapshot.group_ratings[g] ?? 'n/a'} size="sm" />
                </li>
              ))}
            </ul>
            <p className="num mt-3 text-xs text-ink-3">
              {total > 0
                ? `${pluralise(rated, 'ratio')} rated of ${total}: ${snapshot.counts.strong} strong, ${snapshot.counts.adequate} adequate, ${snapshot.counts.weak} weak.`
                : 'No ratios could be rated.'}
            </p>
          </div>

          <Disclosure summary="How is this worked out?" className="no-print mt-4">
            {snapshot.method}
          </Disclosure>
        </div>

        <div className="border-t border-rule bg-surface-2 p-5 sm:p-7 md:border-l md:border-t-0 print:border-l print:border-t-0">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-medium text-ink-2">
              Altman {altman ? prettyZ(altman.primary_model) : 'Z'} distress score
            </h3>
            {altman && <ZonePill zone={altman.primary_zone} size="sm" />}
          </div>
          {altman ? (
            <>
              <div className="mt-4">
                <AltmanGauge
                  model={altman.primary_model}
                  score={altman.primary_score}
                  zone={altman.primary_zone}
                  cutoffs={altman.cutoffs[altman.primary_model]}
                />
              </div>
              <p className="mt-4 text-[0.9375rem] leading-relaxed text-ink"><ZText text={altman.reading} /></p>
              {altScore !== null && altZone && (
                <p className="num mt-2 text-[0.8125rem] text-ink-3">
                  {altModel} for comparison: {formatNumber(altScore)} ({altZone}).
                </p>
              )}
            </>
          ) : (
            <p className="mt-4 text-[0.9375rem] leading-relaxed text-ink-2">
              No Altman score for this company{profile.reason ? `. ${humaniseReason(profile.reason)}.` : '.'}
              {profile.financial_company && ' Altman Z is not meaningful for banks, insurers and other financial companies.'}
            </p>
          )}
        </div>
      </div>
    </section>
  );
}
