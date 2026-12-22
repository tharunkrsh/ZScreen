import { lazy, Suspense, useState } from 'react';
import { ZText } from './ZText';
import { RATING_LABEL, RISK_LABELS, ratingTone, riskLevelTone, TONE_BORDER, TONE_TEXT, type Tone } from '../lib/ratings';
import { formatNumber, humaniseReason, pluralise, prettyZ } from '../lib/format';
import { METRIC_GROUPS, type CompanyProfile, type Rating, type RiskProfile } from '../types';
import { AltmanGauge } from './AltmanGauge';
import { Disclosure } from './Disclosure';
import { ToneIcon } from './Icons';
import { RatingPill, ZonePill } from './RatingPill';
import { RiskScale } from './RiskScale';

// Loaded when first opened: the formula typesetter is large and most visits don't need it.
const RatingMethod = lazy(() => import('./RatingMethod'));

function OverallBadge({ rating }: { rating: Rating }) {
  const tone = ratingTone(rating);
  return (
    <p className={`flex items-center gap-2.5 ${TONE_TEXT[tone]}`}>
      <ToneIcon tone={tone} width={30} height={30} />
      <span className="display-mono font-serif text-[2.25rem] font-semibold leading-none tracking-tight">{RATING_LABEL[rating]}</span>
    </p>
  );
}

/** Big profile label (colour from overall), six-step scale, and what it is based on. */
function RiskProfileBlock({ risk, tone }: { risk: RiskProfile; tone: Tone }) {
  return (
    <div>
      <p className="text-xs text-ink-3">Financial risk profile</p>
      <p className={`mt-1 flex items-center gap-2.5 ${TONE_TEXT[tone]}`}>
        <ToneIcon tone={tone} width={26} height={26} className="shrink-0" />
        <span className="display-mono font-serif text-[1.75rem] font-semibold leading-none tracking-tight sm:text-[2.25rem]">
          {risk.label}
        </span>
      </p>
      <div className="mt-3">
        <RiskScale level={risk.level} baseLevel={risk.base_level} tone={tone} />
      </div>
      {risk.basis.length > 0 && (
        <ul className="mt-3 space-y-0.5 text-sm">
          {risk.basis.map((b) => (
            <li key={b.label} className="flex flex-wrap items-baseline gap-x-2">
              <span className="text-ink-2">{b.label}</span>
              <span className="num font-semibold text-ink">{b.display}</span>
              <span aria-hidden="true" className="text-ink-3">
                {'\u2192'}
              </span>
              <span className="sr-only">places it at</span>
              <span className={`font-medium ${TONE_TEXT[riskLevelTone(b.level)]}`}>{RISK_LABELS[b.level - 1] ?? b.key}</span>
            </li>
          ))}
        </ul>
      )}
      {risk.adjustments.length > 0 && (
        <ul className="mt-1 space-y-0.5 text-sm text-ink-2">
          {risk.adjustments.map((a) => (
            <li key={a}>{a}</li>
          ))}
        </ul>
      )}
      <p className="mt-2 text-xs text-ink-3">Financial risk only: not a credit rating, and business risk isn't assessed.</p>
    </div>
  );
}

export function SnapshotCard({ profile }: { profile: CompanyProfile }) {
  const { snapshot, altman } = profile;
  const tone = ratingTone(snapshot.overall);
  const risk = snapshot.risk_profile ?? null;
  const [methodOpened, setMethodOpened] = useState(false);
  const rated = snapshot.counts.strong + snapshot.counts.adequate + snapshot.counts.weak;
  const total = rated + snapshot.counts['n/a'];
  // The second opinion: Z'' beside a manufacturer's Z or Z', the original Z beside Z''.
  const otherIsZ2 = altman?.primary_model !== "Z''";
  const altZone = altman ? (otherIsZ2 ? altman.z2_zone : altman.z_zone) : null;
  const altScore = altman ? (otherIsZ2 ? altman.z2 : altman.z) : null;
  const altModel = otherIsZ2 ? 'Z″' : 'Z';

  return (
    <section aria-labelledby="snapshot-title" className={`panel overflow-hidden border-l-4 ${TONE_BORDER[tone]}`}>
      <div className="grid md:grid-cols-[minmax(0,1.45fr)_minmax(0,1fr)] print:grid-cols-[minmax(0,1.45fr)_minmax(0,1fr)]">
        <div className="p-4 sm:p-5">
          <h2 id="snapshot-title" className="text-sm font-medium text-ink-2">
            Overall credit view
          </h2>
          <div className="mt-2">
            {risk ? <RiskProfileBlock risk={risk} tone={tone} /> : <OverallBadge rating={snapshot.overall} />}
          </div>
          <p className="mt-3 max-w-[40rem] font-serif text-[1.1875rem] leading-snug text-ink">{snapshot.headline}</p>

          {snapshot.key_points.length > 0 && (
            <ul className="mt-3 max-w-[40rem] space-y-1.5">
              {snapshot.key_points.map((p) => (
                <li key={p} className="flex gap-2.5 text-[0.9375rem] leading-relaxed text-ink-2">
                  <span aria-hidden="true" className="mt-[0.6rem] h-1 w-3 shrink-0 rounded-full bg-rule-strong" />
                  <span>{p}</span>
                </li>
              ))}
            </ul>
          )}

          <div className="mt-4 border-t border-rule pt-3">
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

          {snapshot.overall !== 'n/a' && (
            <Disclosure summary="How is this worked out?" className="no-print mt-3" onOpen={() => setMethodOpened(true)}>
              {methodOpened && (
                <Suspense fallback={<p>Loading…</p>}>
                  <RatingMethod profile={profile} />
                </Suspense>
              )}
            </Disclosure>
          )}
        </div>

        <div className="border-t border-rule bg-surface-2 p-4 sm:p-5 md:border-l md:border-t-0 print:border-l print:border-t-0">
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
