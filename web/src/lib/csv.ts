import type { CompanyProfile, FieldKey } from '../types';
import { fieldLabel } from './format';

/** One CSV field, quoted when it holds a comma, quote or line break. */
function cell(v: string | number | null | undefined): string {
  if (v === null || v === undefined || (typeof v === 'number' && !Number.isFinite(v))) return '';
  const s = typeof v === 'number' ? String(Math.round(v * 1000) / 1000) : v;
  return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

const row = (items: (string | number | null | undefined)[]) => items.map(cell).join(',');
const millions = (v: number | null | undefined) => (v === null || v === undefined ? null : v / 1e6);

/**
 * The company's figures as a CSV for a spreadsheet: financials by fiscal year (millions, in the
 * reporting currency),
 * the key ratios by year, and the debt maturity table, with sources and the filing links.
 */
export function financialsCsv(profile: CompanyProfile, fields: FieldKey[]): string {
  const years = profile.years;
  const cur = profile.currency ?? 'USD';
  const form = profile.form ?? '10-K';
  const head = ['', ...years.map((y) => String(y.fiscal_year))];
  const lines: string[] = [
    row([`${profile.name} (${profile.ticker}): figures from ${form} filings, via ZScreen`]),
    row([`Generic rules of thumb on ${form} figures, not a credit rating. Check against the filing.`]),
    '',
    row([`Financials (${cur} millions)`, ...head.slice(1)]),
    row(['Period end', ...years.map((y) => y.period_end)]),
    ...fields.map((f) => row([fieldLabel(f), ...years.map((y) => millions(y.values[f]))])),
    '',
    row(['Ratios', ...head.slice(1)]),
    ...profile.metrics.map((m) => {
      // Ratios are stored as fractions; a "(%)" column must hold 12.5, not 0.125.
      const scale = m.unit === '%' ? 100 : 1;
      const value = (y: (typeof years)[number]) => {
        const v = y.metrics[m.key];
        return v === null || v === undefined ? null : v * scale;
      };
      return row([`${m.label}${m.unit === 'x' ? ' (x)' : m.unit === '%' ? ' (%)' : ''}`, ...years.map(value)]);
    }),
  ];
  const wall = profile.maturities;
  if (wall) {
    lines.push('', row([`Debt due by year (${cur} millions)`, ...wall.buckets.map((b) => b.label)]));
    lines.push(row(['Principal due', ...wall.buckets.map((b) => millions(b.amount))]));
  }
  lines.push('', row(['Filing', ...years.map((y) => y.filing_url ?? '')]));
  return lines.join('\r\n') + '\r\n';
}

/** Save text as a file through a temporary link. */
export function downloadText(text: string, filename: string, type = 'text/csv;charset=utf-8'): void {
  const url = URL.createObjectURL(new Blob(['\ufeff', text], { type }));
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
