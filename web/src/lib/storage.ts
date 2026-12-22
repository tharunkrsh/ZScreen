export interface RecentCompany {
  ticker: string;
  name: string;
}

const RECENT_KEY = 'zscreen.recent';
const MAX_RECENT = 6;

function read<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

function write(key: string, value: unknown): void {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Storage full or disabled: recent list and theme just won't persist.
  }
}

export function getRecent(): RecentCompany[] {
  const list = read<unknown>(RECENT_KEY, []);
  if (!Array.isArray(list)) return [];
  return list.filter(
    (x): x is RecentCompany =>
      typeof x === 'object' && x !== null && typeof (x as RecentCompany).ticker === 'string' && typeof (x as RecentCompany).name === 'string',
  );
}

export function addRecent(c: RecentCompany): void {
  const list = getRecent().filter((x) => x.ticker !== c.ticker);
  write(RECENT_KEY, [c, ...list].slice(0, MAX_RECENT));
}

export function clearRecent(): void {
  write(RECENT_KEY, []);
}

const FULL_KEY = 'zscreen.fullAnalysis';

/** Whether the visitor last chose to see the full analysis under the summary. */
export function getShowFull(): boolean {
  return read<boolean>(FULL_KEY, false) === true;
}

export function setShowFull(show: boolean): void {
  write(FULL_KEY, show);
}
