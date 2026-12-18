import type { Rating, Trend, Zone } from '../types';

/** One colour language for ratings and zones: strong/Safe green, adequate/Grey amber, weak/Distress red. */
export type Tone = 'strong' | 'adequate' | 'weak' | 'na';

export function ratingTone(r: Rating | null | undefined): Tone {
  return r === 'strong' || r === 'adequate' || r === 'weak' ? r : 'na';
}

export function zoneTone(z: Zone | null | undefined): Tone {
  if (z === 'Safe') return 'strong';
  if (z === 'Grey') return 'adequate';
  if (z === 'Distress') return 'weak';
  return 'na';
}

/** Trend colour reflects goodness: improving is good whichever way the number moved. */
export function trendTone(t: Trend): Tone {
  if (t === 'improving') return 'strong';
  if (t === 'deteriorating') return 'weak';
  return 'na';
}

export const RATING_LABEL: Record<Rating, string> = {
  strong: 'Strong',
  adequate: 'Adequate',
  weak: 'Weak',
  'n/a': 'Not rated',
};

export const TREND_LABEL: Record<Trend, string> = {
  improving: 'Improving',
  stable: 'Stable',
  deteriorating: 'Deteriorating',
  'n/a': 'No trend',
};

export const TREND_ARROW: Record<Trend, string> = {
  improving: '↑',
  stable: '→',
  deteriorating: '↓',
  'n/a': '–',
};

/** Tailwind classes per tone. Kept as full literals so Tailwind can see them. */
export const TONE_TEXT: Record<Tone, string> = {
  strong: 'text-strong',
  adequate: 'text-adequate',
  weak: 'text-weak',
  na: 'text-na',
};

export const TONE_PILL: Record<Tone, string> = {
  strong: 'bg-strong-soft text-strong ring-strong/30',
  adequate: 'bg-adequate-soft text-adequate ring-adequate/30',
  weak: 'bg-weak-soft text-weak ring-weak/30',
  na: 'bg-na-soft text-na ring-na/30',
};

export const TONE_BORDER: Record<Tone, string> = {
  strong: 'border-strong',
  adequate: 'border-adequate',
  weak: 'border-weak',
  na: 'border-na',
};

export const TONE_VAR: Record<Tone, string> = {
  strong: 'var(--strong)',
  adequate: 'var(--adequate)',
  weak: 'var(--weak)',
  na: 'var(--na)',
};

export const RISK_LABELS = ['Minimal', 'Modest', 'Intermediate', 'Significant', 'Aggressive', 'Highly leveraged'] as const;

/** Risk level to colour, matching how `overall` is derived: 1-2 strong, 3-4 adequate, 5-6 weak. */
export function riskLevelTone(level: number): Tone {
  if (level <= 2) return 'strong';
  if (level <= 4) return 'adequate';
  return 'weak';
}

export const TONE_FILL: Record<Tone, string> = {
  strong: 'bg-strong text-paper',
  adequate: 'bg-adequate text-paper',
  weak: 'bg-weak text-paper',
  na: 'bg-na text-paper',
};
