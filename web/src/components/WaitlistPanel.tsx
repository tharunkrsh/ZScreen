import { WAITLIST_URL } from '../lib/env';
import { IconExternal } from './Icons';

/** Static site stand-in for the commentary card. Renders nothing without a waitlist URL. */
export function WaitlistPanel({ url = WAITLIST_URL }: { url?: string | null }) {
  if (!url) return null;
  return (
    <aside className="panel no-print flex flex-wrap items-center justify-between gap-2 px-4 py-3" aria-label="AI credit notes">
      <p className="text-sm text-ink-2">AI credit notes are coming.</p>
      <a href={url} target="_blank" rel="noopener noreferrer" className="link inline-flex items-center gap-1 text-sm font-semibold">
        Join the waitlist →
        <span className="sr-only">(opens in a new tab)</span>
        <IconExternal width={13} height={13} />
      </a>
    </aside>
  );
}
