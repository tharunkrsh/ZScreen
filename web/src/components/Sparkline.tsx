import { TONE_VAR, type Tone } from '../lib/ratings';

interface Props {
  values: Array<number | null>;
  tone: Tone;
  width?: number;
  height?: number;
  /** Text alternative, e.g. "Ten-year trend: 1.7x in 2015 to 4.1x in 2024". */
  label: string;
}

/** Minimal inline trend line. Gaps where values are missing; the latest point is marked in the rating colour. */
export function Sparkline({ values, tone, width = 104, height = 30, label }: Props) {
  const nums = values.filter((v): v is number => v !== null && Number.isFinite(v));
  if (nums.length < 2) {
    return (
      <span className="inline-block text-xs text-ink-3" style={{ width }}>
        No history
      </span>
    );
  }
  const pad = 3;
  const min = Math.min(...nums);
  const max = Math.max(...nums);
  const span = max - min || Math.abs(max) || 1;
  const x = (i: number) => pad + (i * (width - pad * 2)) / Math.max(values.length - 1, 1);
  const y = (v: number) => height - pad - ((v - min) / span) * (height - pad * 2);

  // Split into runs of consecutive values so missing years leave a gap.
  const runs: string[] = [];
  let current: string[] = [];
  values.forEach((v, i) => {
    if (v === null || !Number.isFinite(v)) {
      if (current.length) runs.push(current.join(' '));
      current = [];
    } else {
      current.push(`${x(i).toFixed(1)},${y(v).toFixed(1)}`);
    }
  });
  if (current.length) runs.push(current.join(' '));

  let lastIdx = values.length - 1;
  while (lastIdx >= 0 && (values[lastIdx] === null || !Number.isFinite(values[lastIdx]!))) lastIdx--;
  const last = values[lastIdx];

  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={label} className="block overflow-visible">
      {runs.map((pts, i) =>
        pts.includes(' ') ? (
          <polyline key={i} points={pts} fill="none" stroke="var(--ink-3)" strokeWidth={1.5} strokeLinejoin="round" strokeLinecap="round" />
        ) : null,
      )}
      {typeof last === 'number' && <circle cx={x(lastIdx)} cy={y(last)} r={3} fill={TONE_VAR[tone]} stroke="var(--surface)" strokeWidth={1.25} />}
    </svg>
  );
}
