import type { Rating, Zone } from '../types';
import { RATING_LABEL, ratingTone, TONE_PILL, zoneTone, type Tone } from '../lib/ratings';
import { ToneIcon } from './Icons';

interface PillProps {
  tone: Tone;
  label: string;
  size?: 'sm' | 'md' | 'lg';
  title?: string;
}

const SIZE = {
  sm: 'gap-1 px-1.5 py-0.5 text-xs',
  md: 'gap-1.5 px-2 py-0.5 text-[0.8125rem]',
  lg: 'gap-2 px-3 py-1.5 text-base',
} as const;

const ICON = { sm: 12, md: 14, lg: 18 } as const;

export function TonePill({ tone, label, size = 'md', title }: PillProps) {
  return (
    <span
      className={`inline-flex shrink-0 items-center whitespace-nowrap rounded-full font-semibold ring-1 ring-inset ${TONE_PILL[tone]} ${SIZE[size]}`}
      title={title}
    >
      <ToneIcon tone={tone} width={ICON[size]} height={ICON[size]} />
      {label}
    </span>
  );
}

export function RatingPill({ rating, size, prefix }: { rating: Rating; size?: PillProps['size']; prefix?: string }) {
  const label = RATING_LABEL[rating];
  return <TonePill tone={ratingTone(rating)} label={prefix ? `${prefix} ${label.toLowerCase()}` : label} size={size} />;
}

export function ZonePill({ zone, size }: { zone: Zone | null; size?: PillProps['size'] }) {
  return <TonePill tone={zoneTone(zone)} label={zone ? `${zone} zone` : 'No zone'} size={size} />;
}
