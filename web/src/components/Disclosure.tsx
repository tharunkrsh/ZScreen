import type { ReactNode } from 'react';
import { IconChevron } from './Icons';

/** Native details/summary with a rotating chevron. */
export function Disclosure({ summary, children, className = '' }: { summary: string; children: ReactNode; className?: string }) {
  return (
    <details className={`group ${className}`}>
      <summary className="inline-flex cursor-pointer list-none items-center gap-1 rounded text-sm font-medium text-accent hover:underline [&::-webkit-details-marker]:hidden">
        <IconChevron width={14} height={14} className="transition-transform group-open:rotate-90" />
        {summary}
      </summary>
      <div className="mt-2 max-w-prose text-sm leading-relaxed text-ink-2">{children}</div>
    </details>
  );
}
