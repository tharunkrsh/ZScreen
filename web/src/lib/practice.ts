import type { FieldKey, PracticeAnswer, YearRecord } from '../types';
import { formatMoney } from './format';

export type Locale = 'uk' | 'us';

export const LOCALE_CURRENCY: Record<Locale, 'GBP' | 'USD'> = { uk: 'GBP', us: 'USD' };

/** Row labels for the practice accounts: UK wording or US wording. */
export const ACCOUNT_LABELS: Record<Locale, Partial<Record<FieldKey, string>>> = {
  uk: {
    sales: 'Turnover',
    ebit: 'Operating profit',
    d_and_a: 'Depreciation and amortisation',
    net_income: 'Profit for the year',
    operating_cash_flow: 'Net cash from operating activities',
    capex: 'Purchase of fixed assets',
    book_equity: 'Shareholders’ funds',
    cash: 'Cash at bank',
    total_debt: 'Borrowings',
    current_liabilities: 'Creditors due within one year',
    interest_expense: 'Finance costs',
    receivables: 'Owed by customers (trade debtors)',
    inventory: 'Stock',
    current_assets: 'Current assets',
  },
  us: {
    sales: 'Revenue',
    ebit: 'Operating income',
    d_and_a: 'Depreciation and amortization',
    net_income: 'Net income',
    operating_cash_flow: 'Cash from operations',
    capex: 'Capital expenditures',
    book_equity: 'Stockholders’ equity',
    cash: 'Cash and equivalents',
    total_debt: 'Total debt',
    current_liabilities: 'Current liabilities',
    interest_expense: 'Interest expense',
    receivables: 'Accounts receivable',
    inventory: 'Inventory',
    current_assets: 'Current assets',
  },
};

/** Rows for the practice accounts: the usual ones plus the lines needed to follow the cash. A line
 *  that is nil in every year is left out. */
export function caseRows(rows: FieldKey[], years: YearRecord[]): FieldKey[] {
  const extra: Partial<Record<FieldKey, FieldKey[]>> = {
    ebit: ['one_off_gain'],
    fcf: ['asset_sales', 'equity_raised', 'dividends'],
    current_assets: ['receivables', 'inventory'],
  };
  return rows
    .flatMap((r) => [r, ...(extra[r] ?? [])])
    .filter((r) => rows.includes(r) || years.some((y) => Boolean(y.values[r])));
}

/** Replace {m:VALUE} tokens with money in the chosen currency. */
export function fillMoney(text: string, currency: string): string {
  return text.replace(/\{m:(-?\d+)\}/g, (_, v: string) => formatMoney(Number(v), currency));
}

export type CallGrade = 'right' | 'close' | 'different' | 'none';

export interface Grade {
  call: CallGrade;
  spotted: string[];
  missed: string[];
  /** Ticked, but the figures don't show it. */
  extra: string[];
}

export function grade(answer: PracticeAnswer, call: string | null, ticked: string[]): Grade {
  const key = new Set(answer.key_risks);
  const mine = new Set(ticked);
  return {
    call: !call ? 'none' : call === answer.call ? 'right' : answer.acceptable.includes(call) ? 'close' : 'different',
    spotted: answer.key_risks.filter((r) => mine.has(r)),
    missed: answer.key_risks.filter((r) => !mine.has(r)),
    extra: ticked.filter((r) => !key.has(r)),
  };
}

/** mm:ss for a countdown, never below zero. */
export function clock(ms: number): string {
  const s = Math.max(0, Math.ceil(ms / 1000));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

/* ---------- Saved in this browser only ---------- */

export interface CaseState {
  call: string | null;
  notes: string;
  risks: string[];
  minutes: number;
  /** When the timer started (ms since epoch), or null before it starts. */
  startedAt: number | null;
  revealed: boolean;
}

export const DEFAULT_MINUTES = 45;

export function emptyState(): CaseState {
  return { call: null, notes: '', risks: [], minutes: DEFAULT_MINUTES, startedAt: null, revealed: false };
}

const caseKey = (id: string) => `zscreen.case.${id}`;
const LOCALE_KEY = 'zscreen.practice.locale';

export function loadCase(id: string): CaseState {
  try {
    const raw = localStorage.getItem(caseKey(id));
    return raw ? { ...emptyState(), ...(JSON.parse(raw) as Partial<CaseState>) } : emptyState();
  } catch {
    return emptyState();
  }
}

export function saveCase(id: string, state: CaseState): void {
  try {
    localStorage.setItem(caseKey(id), JSON.stringify(state));
  } catch {
    // Storage full or disabled: the answer just won't be kept.
  }
}

export function getLocale(): Locale {
  try {
    return localStorage.getItem(LOCALE_KEY) === 'us' ? 'us' : 'uk';
  } catch {
    return 'uk';
  }
}

export function setLocale(locale: Locale): void {
  try {
    localStorage.setItem(LOCALE_KEY, locale);
  } catch {
    // Not kept; UK stays the default.
  }
}
