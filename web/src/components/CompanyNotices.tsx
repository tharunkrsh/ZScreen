import { humaniseReason } from '../lib/format';
import type { CompanyProfile } from '../types';
import { Banner } from './Banner';

/** Notes shown under the header: financial-company caveat, REIT sector note, missing Altman. */
export function CompanyNotices({ profile }: { profile: CompanyProfile }) {
  const noAltman = !profile.altman && Boolean(profile.reason);
  if (!profile.caveat && !profile.sector_note && !noAltman) return null;
  return (
    <div className="space-y-2">
      {profile.caveat && (
        <Banner tone="adequate" title="Financial company: read these ratios with care">
          {profile.caveat}
        </Banner>
      )}
      {profile.sector_note && (
        <Banner tone="neutral" title={profile.reit ? 'Sector note: REIT' : 'Sector note'}>
          {profile.sector_note}
        </Banner>
      )}
      {noAltman && (
        <Banner tone="na" title="No Altman Z score">
          {humaniseReason(profile.reason)}.
        </Banner>
      )}
    </div>
  );
}
