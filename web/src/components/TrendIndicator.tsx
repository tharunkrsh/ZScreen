import type { Trend } from '../types';
import { TONE_TEXT, TREND_ARROW, TREND_LABEL, trendTone } from '../lib/ratings';

/** Arrow shows the label (up = improving), colour shows goodness. */
export function TrendIndicator({ trend, compact = false }: { trend: Trend; compact?: boolean }) {
  const tone = trendTone(trend);
  return (
    <span className={`inline-flex items-center gap-1 whitespace-nowrap text-[0.8125rem] font-medium ${TONE_TEXT[tone]}`}>
      <span aria-hidden="true" className="text-base leading-none">
        {TREND_ARROW[trend]}
      </span>
      <span className={compact ? 'sr-only' : ''}>{TREND_LABEL[trend]}</span>
    </span>
  );
}
