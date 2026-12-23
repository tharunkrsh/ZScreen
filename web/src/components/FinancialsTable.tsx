import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import { useCurrency } from '../lib/currency';
import { DERIVED_FIELDS, fieldLabel, formatDate, formatMoney, formatMoneyFull } from '../lib/format';
import { Term } from './Term';
import type { FieldKey, YearRecord } from '../types';

export const ROWS: FieldKey[] = [
  'sales',
  'ebit',
  'ebitda',
  'd_and_a',
  'net_income',
  'operating_cash_flow',
  'capex',
  'fcf',
  'total_assets',
  'total_liabilities',
  'book_equity',
  'retained_earnings',
  'cash',
  'total_debt',
  'net_debt',
  'current_assets',
  'current_liabilities',
  'interest_expense',
];

/** Rows that start a new block, to separate income, cash flow and balance sheet. */
const BLOCK_START = new Set<FieldKey>(['operating_cash_flow', 'total_assets', 'cash', 'current_assets']);

/** Years beyond this many (counting from the latest) are left off the printout. */
const PRINT_YEARS = 5;

interface Tip {
  text: string;
  sub: string;
  x: number;
  y: number;
}

function sourceOf(year: YearRecord, field: FieldKey): string {
  const tag = year.sources[field];
  if (tag) return tag;
  if (year.values[field] === undefined) return 'Not reported in this filing';
  return DERIVED_FIELDS[field] ?? 'No source tag recorded';
}

/**
 * Key figures by fiscal year, latest on the right. Hover or focus a figure to see its XBRL tag.
 * Keyboard: Tab into the table, then use the arrow keys, Home and End.
 */
export function FinancialsTable({
  years,
  rows = ROWS,
  labels,
  sources = true,
}: {
  years: YearRecord[];
  /** The lines to show, in order. */
  rows?: FieldKey[];
  /** Row labels in place of the defaults (practice cases: UK or US wording). */
  labels?: Partial<Record<FieldKey, string>>;
  /** Show each figure's XBRL tag on hover. Off for made-up practice accounts. */
  sources?: boolean;
}) {
  const currency = useCurrency();
  const label = (f: FieldKey) => labels?.[f] ?? fieldLabel(f);
  const [tip, setTip] = useState<Tip | null>(null);
  const [cursor, setCursor] = useState<[number, number]>([0, Math.max(years.length - 1, 0)]);
  const tableRef = useRef<HTMLTableElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  // Start scrolled to the latest year on narrow screens.
  useEffect(() => {
    const el = scrollRef.current;
    if (el) el.scrollLeft = el.scrollWidth;
  }, [years]);

  const showTip = (el: HTMLElement, year: YearRecord, field: FieldKey) => {
    const r = el.getBoundingClientRect();
    const v = year.values[field];
    setTip({
      text: sources ? sourceOf(year, field) : label(field),
      sub: `${label(field)}, ${year.fiscal_year} (year ended ${formatDate(year.period_end)})${v !== undefined ? `: ${formatMoneyFull(v, currency)}` : ''}`,
      x: Math.min(Math.max(r.left + r.width / 2, 160), window.innerWidth - 160),
      y: r.bottom + 6,
    });
  };

  const focusCell = (row: number, col: number) => {
    const r = Math.min(Math.max(row, 0), rows.length - 1);
    const c = Math.min(Math.max(col, 0), years.length - 1);
    setCursor([r, c]);
    const cell = tableRef.current?.querySelector<HTMLElement>(`[data-cell="${r}-${c}"]`);
    cell?.focus();
  };

  const onKeyDown = (e: KeyboardEvent<HTMLTableElement>) => {
    const [r, c] = cursor;
    const moves: Record<string, [number, number]> = {
      ArrowUp: [r - 1, c],
      ArrowDown: [r + 1, c],
      ArrowLeft: [r, c - 1],
      ArrowRight: [r, c + 1],
      Home: [r, 0],
      End: [r, years.length - 1],
    };
    const next = moves[e.key];
    if (next) {
      e.preventDefault();
      focusCell(next[0], next[1]);
    } else if (e.key === 'Escape') {
      setTip(null);
    }
  };

  if (years.length === 0) return <p className="text-sm text-ink-3">No annual figures available.</p>;

  return (
    <div className="relative">
      <div
        ref={scrollRef}
        className="overflow-x-auto rounded-lg border border-rule bg-surface print:overflow-visible"
        onScroll={() => setTip(null)}
      >
        <table
          ref={tableRef}
          className="num w-full min-w-max border-collapse text-sm"
          onKeyDown={onKeyDown}
          aria-describedby="fin-help"
        >
          <caption className="sr-only">Key financials by year, in {currency === 'USD' ? 'US dollars' : currency}</caption>
          <thead>
            <tr className="border-b border-rule-strong">
              <th scope="col" className="sticky left-0 z-10 bg-surface px-3 py-2.5 text-left text-xs font-medium text-ink-3">
                {currency === 'USD' ? 'US$' : currency}
              </th>
              {years.map((y, i) => (
                <th
                  key={y.period_end}
                  scope="col"
                  className={`px-3 py-2.5 text-right font-semibold text-ink ${i < years.length - PRINT_YEARS ? 'print:hidden' : ''} ${
                    i === years.length - 1 ? 'bg-accent-soft/60' : ''
                  }`}
                >
                  <span className="block">{y.fiscal_year}</span>
                  <span className="block text-[0.6875rem] font-normal text-ink-3">{formatDate(y.period_end)}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((field, r) => (
              <tr key={field} className={`hover:bg-surface-2 ${BLOCK_START.has(field) ? 'border-t border-rule-strong' : 'border-t border-rule'}`}>
                <th
                  scope="row"
                  className="sticky left-0 z-10 whitespace-nowrap bg-surface px-3 py-2 text-left font-normal text-ink shadow-[1px_0_0_var(--rule)]"
                >
                  <Term term={label(field)} />
                  {DERIVED_FIELDS[field] && <span className="ml-1 text-xs text-ink-3">(derived)</span>}
                </th>
                {years.map((y, c) => {
                  const v = y.values[field];
                  const active = cursor[0] === r && cursor[1] === c;
                  return (
                    <td
                      key={y.period_end}
                      data-cell={`${r}-${c}`}
                      tabIndex={active ? 0 : -1}
                      aria-describedby={active && tip ? 'fin-tip' : undefined}
                      onMouseEnter={(e) => showTip(e.currentTarget, y, field)}
                      onMouseLeave={() => setTip(null)}
                      onFocus={(e) => {
                        setCursor([r, c]);
                        showTip(e.currentTarget, y, field);
                      }}
                      onBlur={() => setTip(null)}
                      className={`cursor-default whitespace-nowrap px-3 py-2 text-right focus:outline-none focus-visible:bg-accent-soft focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent ${
                        v !== undefined && v < 0 && field !== 'net_debt' ? 'text-weak' : 'text-ink'
                      } ${c < years.length - PRINT_YEARS ? 'print:hidden' : ''} ${c === years.length - 1 ? 'bg-accent-soft/60 font-medium' : ''}`}
                    >
                      {v === undefined ? <span className="text-ink-3">—</span> : formatMoney(v, currency)}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p id="fin-help" className="no-print mt-2 text-xs text-ink-3">
        {sources ? 'Hover over or tab to a figure to see the XBRL tag it came from. ' : ''}Use the arrow keys to move between figures.
      </p>
      {tip && (
        <div
          id="fin-tip"
          role="tooltip"
          className="no-print pointer-events-none fixed z-40 max-w-[20rem] -translate-x-1/2 rounded-md border border-rule bg-ink px-2.5 py-1.5 text-left shadow-lg"
          style={{ left: tip.x, top: tip.y }}
        >
          <code className="block break-all font-mono text-[0.75rem] leading-snug text-paper">{tip.text}</code>
          <span className="num mt-0.5 block text-[0.6875rem] text-paper/70">{tip.sub}</span>
        </div>
      )}
    </div>
  );
}
