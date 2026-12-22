import { describe, expect, it } from 'vitest';
import { formatDate, formatMoney, formatMoneyFull, formatRatio, humaniseReason, MINUS, thresholdsInWords, tidyDisplay } from './format';

describe('formatMoney', () => {
  it('uses bn, m and k', () => {
    expect(formatMoney(5_000_000_000)).toBe('$5.0bn');
    expect(formatMoney(350_000_000)).toBe('$350m');
    expect(formatMoney(4_500_000)).toBe('$4.5m');
    expect(formatMoney(12_000)).toBe('$12k');
    expect(formatMoney(512)).toBe('$512');
  });
  it('uses a real minus for negatives', () => {
    expect(formatMoney(-1_200_000_000)).toBe(`${MINUS}$1.2bn`);
  });
  it('steps up a unit when rounding reaches 1000', () => {
    expect(formatMoney(999_970_000)).toBe('$1.0bn');
    expect(formatMoney(960_000_000)).toBe('$960m');
  });
  it('uses the reporting currency, never converting', () => {
    expect(formatMoney(1_700_000_000, 'GBP')).toBe('£1.7bn');
    expect(formatMoney(-850_000_000, 'EUR')).toBe(`${MINUS}€850m`);
    expect(formatMoney(3_200_000_000, 'CAD')).toBe('CAD 3.2bn');
    expect(formatMoneyFull(1234, 'JPY')).toBe('¥1,234');
  });
  it('shows a dash for missing values', () => {
    expect(formatMoney(null)).toBe('—');
    expect(formatMoney(undefined)).toBe('—');
  });
});

describe('formatRatio', () => {
  it('formats multiples and percentages', () => {
    expect(formatRatio(2.4, 'x')).toBe('2.4x');
    expect(formatRatio(0.123, '%')).toBe('12.3%');
    expect(formatRatio(-0.04, '%')).toBe(`${MINUS}4.0%`);
    expect(formatRatio(null, 'x')).toBe('n/a');
  });
});

describe('text helpers', () => {
  it('formats ISO dates without timezone drift', () => {
    expect(formatDate('2024-12-31')).toBe('31 Dec 2024');
  });
  it('describes thresholds in the right direction', () => {
    expect(thresholdsInWords({ unit: 'x', higher_is_better: false, thresholds: { strong: 2, weak: 4 } })).toMatch(
      /^Strong at or below 2\.0x, weak above 4\.0x\./,
    );
    expect(thresholdsInWords({ unit: '%', higher_is_better: true, thresholds: { strong: 0.2, weak: 0.08 } })).toMatch(
      /^Strong at or above 20\.0%, weak below 8\.0%\./,
    );
  });
  it('tidies server strings', () => {
    expect(tidyDisplay('-4.0%')).toBe(`${MINUS}4.0%`);
    expect(tidyDisplay('+8.4%')).toBe('+8.4%');
    expect(humaniseReason('missing current_assets, current_liabilities')).toBe('Missing current assets, current liabilities');
  });
});
