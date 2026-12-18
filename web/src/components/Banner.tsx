import type { ReactNode } from 'react';
import type { Tone } from '../lib/ratings';
import { IconInfo, ToneIcon } from './Icons';

const STYLE: Record<Tone | 'info', string> = {
  strong: 'border-strong/40 bg-strong-soft',
  adequate: 'border-adequate/40 bg-adequate-soft',
  weak: 'border-weak/40 bg-weak-soft',
  na: 'border-rule bg-na-soft',
  info: 'border-accent/30 bg-accent-soft',
};

const ICON_COLOR: Record<Tone | 'info', string> = {
  strong: 'text-strong',
  adequate: 'text-adequate',
  weak: 'text-weak',
  na: 'text-na',
  info: 'text-accent',
};

export function Banner({ tone, title, children, className = '' }: { tone: Tone | 'info'; title: string; children?: ReactNode; className?: string }) {
  return (
    <div role="note" className={`flex gap-3 rounded-lg border px-4 py-3 ${STYLE[tone]} ${className}`}>
      <span className={`mt-0.5 shrink-0 ${ICON_COLOR[tone]}`}>
        {tone === 'info' ? <IconInfo width={18} height={18} /> : <ToneIcon tone={tone} width={18} height={18} />}
      </span>
      <div className="min-w-0 text-sm leading-relaxed text-ink">
        <p className="font-semibold">{title}</p>
        {children && <div className="mt-0.5 text-ink-2">{children}</div>}
      </div>
    </div>
  );
}
