import type { ReactNode } from 'react';
import type { Tone } from '../lib/ratings';
import { IconInfo, ToneIcon } from './Icons';

type BannerTone = Tone | 'info' | 'neutral';

const STYLE: Record<BannerTone, string> = {
  strong: 'border-strong/40 bg-strong-soft',
  adequate: 'border-adequate/40 bg-adequate-soft',
  weak: 'border-weak/40 bg-weak-soft',
  na: 'border-rule bg-na-soft',
  info: 'border-accent/30 bg-accent-soft',
  neutral: 'border-rule-strong bg-surface-2',
};

const ICON_COLOR: Record<BannerTone, string> = {
  strong: 'text-strong',
  adequate: 'text-adequate',
  weak: 'text-weak',
  na: 'text-na',
  info: 'text-accent',
  neutral: 'text-ink-2',
};

export function Banner({ tone, title, children, className = '' }: { tone: BannerTone; title: string; children?: ReactNode; className?: string }) {
  return (
    <div role="note" className={`flex gap-3 rounded-lg border px-4 py-3 ${STYLE[tone]} ${className}`}>
      <span className={`mt-0.5 shrink-0 ${ICON_COLOR[tone]}`}>
        {tone === 'info' || tone === 'neutral' ? <IconInfo width={18} height={18} /> : <ToneIcon tone={tone} width={18} height={18} />}
      </span>
      <div className="min-w-0 text-sm leading-relaxed text-ink">
        <p className="font-semibold">{title}</p>
        {children && <div className="mt-0.5 text-ink-2">{children}</div>}
      </div>
    </div>
  );
}
