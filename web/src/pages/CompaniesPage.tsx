import { useEffect, useMemo, useState, type ReactNode } from 'react';
import { Link, useSearchParams } from 'react-router';
import { ErrorState } from '../components/ErrorState';
import { IconArrowDown } from '../components/Icons';
import { Skeleton } from '../components/Skeleton';
import { getScreen } from '../lib/api';
import { explain } from '../lib/glossary';
import { RATING_LABEL, ratingTone, TONE_PILL } from '../lib/ratings';
import {
  countBy,
  decodeScreen,
  directionLabel,
  filterScreen,
  formatFigure,
  hasFigure,
  results,
  searchScreen,
  sortOption,
  SORTS,
  type Direction,
  type ScreenNote,
  type ScreenRow,
  type SortKey,
} from '../lib/screen';
import { useAsync } from '../lib/useAsync';

const PAGE = 50;
const DEFAULT_SIZE = 1000;
const FIGURES = SORTS.filter((s) => s.key !== 'relevance' && s.key !== 'credit_profile');

const NOTES: Record<ScreenNote, string> = {
  '': 'Not rated: too few figures',
  not_covered: 'Not covered',
  financial: 'Not rated: bank, insurer or fund',
  old: 'Not rated: accounts out of date',
};

function Select({ label, value, onChange, children }: { label: string; value: string; onChange: (v: string) => void; children: ReactNode }) {
  return (
    <label className="block min-w-0">
      <span className="block text-xs text-ink-3">{label}</span>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="mt-1 h-9 w-full rounded-md border border-rule-strong bg-surface px-2 text-sm text-ink focus:border-accent focus:outline-none"
      >
        {children}
      </select>
    </label>
  );
}

interface CountInputProps {
  label: string;
  /** Word before the number: "First" 10, "Largest" 1000. */
  prefix: string;
  description: string;
  value: number | null;
  onChange: (n: number | null) => void;
}

/** A number of companies: any number, or empty for all of them. */
function CountInput({ label, prefix, description, value, onChange }: CountInputProps) {
  // What is being typed, so a half-typed or emptied box isn't overwritten; null when not typing.
  const [draft, setDraft] = useState<string | null>(null);
  const shown = draft ?? String(value ?? '');
  return (
    <label className="block min-w-0">
      <span className="block text-xs text-ink-3">{label}</span>
      <span className="mt-1 flex h-9 items-center gap-1.5 rounded-md border border-rule-strong bg-surface px-2 text-sm text-ink focus-within:border-accent">
        {shown !== '' && <span className="shrink-0 text-ink-2">{prefix}</span>}
        <input
          type="text"
          inputMode="numeric"
          autoComplete="off"
          aria-label={description}
          placeholder="All"
          value={shown}
          onFocus={(e) => e.target.select()}
          onChange={(e) => {
            const digits = e.target.value.replace(/\D/g, '').slice(0, 5);
            setDraft(digits);
            if (Number(digits) > 0) onChange(Number(digits));
            else if (digits === '') onChange(null);
          }}
          onBlur={() => setDraft(null)}
          className="num w-full min-w-0 bg-transparent text-ink placeholder:text-ink-3 focus:outline-none"
        />
      </span>
    </label>
  );
}

function countParam(v: string | null): number | null {
  return /^[1-9]\d{0,4}$/.test(v ?? '') ? Number(v) : null;
}

function Arrow({ dir }: { dir: Direction }) {
  return <IconArrowDown width={14} height={14} className={`shrink-0 transition-transform ${dir === 'asc' ? 'rotate-180' : ''}`} />;
}

/** The sorted column always shows; the rest need a wide screen. */
function columnClass(key: SortKey, sort: SortKey): string {
  const shownOnPhone = key === sort || (key === 'debt_to_ebitda' && (sort === 'relevance' || sort === 'credit_profile'));
  return shownOnPhone ? '' : 'hidden lg:table-cell';
}

function CompanyRow({ row, sort }: { row: ScreenRow; sort: SortKey }) {
  return (
    <tr className="relative border-t border-rule hover:bg-surface-2">
      <th scope="row" className="py-2.5 pl-3 pr-3 text-left font-normal sm:pl-4">
        <Link
          to={`/company/${encodeURIComponent(row.tickers[0]!)}`}
          className="block font-semibold leading-snug text-ink after:absolute after:inset-0 hover:text-accent"
        >
          {row.name}
        </Link>
        <span className="mt-0.5 block text-[0.8125rem] leading-snug text-ink-3">
          <span className="num text-ink-2">{row.tickers[0]}</span> <span className="ml-1">{row.industry}</span>
        </span>
      </th>
      <td className="py-2.5 pr-3">
        {row.verdict && row.verdict !== 'n/a' ? (
          <span className={`inline-block rounded-sm px-1.5 py-0.5 text-[0.8125rem] font-semibold ring-1 ring-inset ${TONE_PILL[ratingTone(row.verdict)]}`}>
            {RATING_LABEL[row.verdict]}
          </span>
        ) : (
          <span className="block max-w-32 text-xs leading-snug text-ink-3">{NOTES[row.note]}</span>
        )}
      </td>
      {FIGURES.map((f) => (
        <td
          key={f.key}
          className={`num whitespace-nowrap py-2.5 pr-3 text-right text-sm sm:pr-4 ${f.key === sort ? 'font-semibold text-ink' : 'text-ink-2'} ${columnClass(f.key, sort)}`}
        >
          {formatFigure(row, f.key as Exclude<SortKey, 'relevance' | 'credit_profile'>)}
        </td>
      ))}
    </tr>
  );
}

export default function CompaniesPage() {
  const [params, setParams] = useSearchParams();
  const state = useAsync(() => getScreen().then(decodeScreen), 'screen');

  const query = (params.get('q') ?? '').trim();
  const option = sortOption(params.get('sort'));
  const sort = option.key;
  const dir: Direction = params.get('dir') === 'asc' ? 'asc' : params.get('dir') === 'desc' ? 'desc' : option.first;
  const profile = params.get('profile');
  const industry = params.get('industry');
  // Browsing starts with well-known companies; a search looks through all of them.
  const sizeParam = params.get('size');
  const largest = sizeParam === 'all' ? null : (countParam(sizeParam) ?? (query ? null : DEFAULT_SIZE));
  const first = countParam(params.get('first'));
  const shown = Math.max(PAGE, Number(params.get('show')) || 0);

  /** Every choice lives in the address, so results can be shared and Back returns to them. */
  const update = (changes: Record<string, string | null>) =>
    setParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        if (!('show' in changes)) next.delete('show');
        for (const [k, v] of Object.entries(changes)) {
          if (v) next.set(k, v);
          else next.delete(k);
        }
        return next;
      },
      { replace: true, preventScrollReset: true },
    );
  const sortBy = (key: SortKey) => update({ sort: key === 'relevance' ? null : key, dir: null });
  const flip = () => update({ dir: dir === 'asc' ? 'desc' : 'asc' });

  useEffect(() => {
    document.title = `${query ? `${query}: companies` : 'Companies'} | ZScreen`;
  }, [query]);

  const all = state.status === 'success' ? state.data : null;
  const found = useMemo(() => (all ? searchScreen(all, query) : []), [all, query]);
  const industries = useMemo(
    () => countBy(filterScreen(found, { profile, industry: null, largest, currency: null }), 'industry').sort((a, b) => a[0].localeCompare(b[0])),
    [found, profile, largest],
  );
  const beforeCurrency = useMemo(() => filterScreen(found, { profile, industry, largest, currency: null }), [found, profile, industry, largest]);
  const currencies = useMemo(() => countBy(beforeCurrency, 'currency'), [beforeCurrency]);
  // Nothing is converted, so amounts of money are ranked one currency at a time.
  const wanted = params.get('currency');
  const currency = option.money ? (currencies.some(([c]) => c === wanted) ? wanted : (currencies[0]?.[0] ?? null)) : null;
  const { rows, total } = useMemo(
    () => results(found, { profile, industry, largest, currency }, sort, dir, first),
    [found, profile, industry, largest, currency, sort, dir, first],
  );
  const missing = useMemo(() => rows.filter((r) => !hasFigure(r, sort)).length, [rows, sort]);

  if (state.status === 'error')
    return (
      <div className="mx-auto max-w-3xl px-4 py-8">
        <ErrorState error={state.error} onRetry={state.reload} />
      </div>
    );

  const filtered = !!(profile || industry || sizeParam);
  const meaning = sort === 'relevance' ? null : explain(option.label);

  return (
    <div className="mx-auto max-w-7xl px-4 pb-8 pt-6 sm:px-6">
      <h1 className="font-serif text-[1.75rem] font-semibold leading-tight tracking-tight text-ink sm:text-[2.25rem]">
        {query ? <>Results for “{query}”</> : 'Companies'}
      </h1>
      {query && (
        <p className="mt-1 text-sm">
          <button type="button" className="link" onClick={() => update({ q: null })}>
            Show all companies
          </button>
        </p>
      )}

      <div className="mt-4 grid grid-cols-2 gap-3 border-y border-rule py-3 sm:grid-cols-3 lg:flex lg:flex-wrap lg:items-end">
        <div className="col-span-2 flex items-end gap-2 sm:col-span-3 lg:w-[19rem]">
          <div className="min-w-0 flex-1">
            <Select label="Sort by" value={sort} onChange={(v) => sortBy(v as SortKey)}>
              {SORTS.map((s) => (
                <option key={s.key} value={s.key}>
                  {s.label}
                </option>
              ))}
            </Select>
          </div>
          {sort !== 'relevance' && (
            <button
              type="button"
              className="btn h-9 shrink-0"
              onClick={flip}
              title={`Switch to ${directionLabel(sort, dir === 'asc' ? 'desc' : 'asc').toLowerCase()}`}
            >
              <Arrow dir={dir} />
              {directionLabel(sort, dir)}
            </button>
          )}
        </div>
        <div className="lg:w-28">
          <CountInput
            label="Show"
            prefix="First"
            description="Show the first how many companies, after sorting (empty for all)"
            value={first}
            onChange={(n) => update({ first: n === null ? null : String(n) })}
          />
        </div>
        <div className="lg:w-36">
          <CountInput
            label="Pick from"
            prefix="Largest"
            description="Pick from the largest how many companies, before sorting (empty for all)"
            value={largest}
            onChange={(n) => update({ size: n === null ? 'all' : String(n) })}
          />
        </div>
        <div className="lg:w-36">
          <Select label="Credit profile" value={profile ?? ''} onChange={(v) => update({ profile: v || null })}>
            <option value="">All</option>
            <option value="strong">Strong</option>
            <option value="adequate">Adequate</option>
            <option value="weak">Weak</option>
          </Select>
        </div>
        <div className="lg:w-72">
          <Select label="Industry" value={industry ?? ''} onChange={(v) => update({ industry: v || null })}>
            <option value="">All</option>
            {industry && !industries.some(([name]) => name === industry) && <option value={industry}>{industry} (0)</option>}
            {industries.map(([name, n]) => (
              <option key={name} value={name}>
                {name} ({n})
              </option>
            ))}
          </Select>
        </div>
        {option.money && currency && (
          <div className="col-span-2 sm:col-span-1 lg:w-32">
            <Select label="Reports in" value={currency} onChange={(v) => update({ currency: v })}>
              {currencies.map(([c, n]) => (
                <option key={c} value={c}>
                  {c} ({n})
                </option>
              ))}
            </Select>
          </div>
        )}
      </div>

      {all === null ? (
        <div className="mt-4 space-y-2" aria-hidden="true">
          {Array.from({ length: 10 }, (_, i) => (
            <Skeleton key={i} className="h-12 w-full" />
          ))}
        </div>
      ) : (
        <>
          <p className="mt-3 text-sm text-ink-2" role="status">
            <span className="font-semibold text-ink">
              {rows.length < total && `First ${rows.length.toLocaleString('en-GB')} of `}
              {total.toLocaleString('en-GB')} {total === 1 ? 'company' : 'companies'}
            </span>
            {missing > 0 &&
              (missing < rows.length
                ? ` (${missing.toLocaleString('en-GB')} without this figure, listed last)`
                : `. ${rows.length === 1 ? 'It has no' : 'None has a figure for'} ${option.label.replace(/^[A-Z](?=[a-z])/, (c) => c.toLowerCase())} to sort by, so ${rows.length === 1 ? 'it is' : 'they are'} in order of relevance.`)}
          </p>
          {(meaning || option.money) && (
            <p className="mt-1 max-w-prose text-[0.8125rem] leading-relaxed text-ink-3">
              {meaning}
              {option.money && currency && ` Only companies that report in ${currency} are ranked together, because figures aren’t converted.`}
            </p>
          )}

          {rows.length === 0 ? (
            <div className="panel mt-4 p-6">
              <p className="text-ink">{filtered && found.length > 0 ? 'No companies match these filters.' : `No companies match “${query}”.`}</p>
              <button
                type="button"
                className="btn mt-3"
                onClick={() => update(filtered && found.length > 0 ? { profile: null, industry: null, size: null, currency: null } : { q: null })}
              >
                {filtered && found.length > 0 ? 'Clear filters' : 'Show all companies'}
              </button>
            </div>
          ) : (
            <>
              <div className="panel mt-3 overflow-hidden">
                <table className="w-full border-collapse">
                  <thead>
                    <tr className="text-xs text-ink-3">
                      <th scope="col" className="py-2 pl-3 pr-3 text-left font-normal sm:pl-4">
                        Company
                      </th>
                      {SORTS.filter((s) => s.key !== 'relevance').map((s) => {
                        const on = s.key === sort;
                        const right = s.key !== 'credit_profile';
                        return (
                          <th
                            key={s.key}
                            scope="col"
                            aria-sort={on ? (dir === 'asc' ? 'ascending' : 'descending') : undefined}
                            className={`py-2 pr-3 font-normal ${right ? `text-right sm:pr-4 ${columnClass(s.key, sort)}` : 'text-left'}`}
                          >
                            <button
                              type="button"
                              className={`inline-flex items-center gap-1 text-left hover:text-ink ${on ? 'font-semibold text-ink' : ''}`}
                              onClick={() => (on ? flip() : sortBy(s.key))}
                            >
                              {s.label}
                              {on && <Arrow dir={dir} />}
                            </button>
                          </th>
                        );
                      })}
                    </tr>
                  </thead>
                  <tbody>
                    {rows.slice(0, shown).map((r) => (
                      <CompanyRow key={r.cik} row={r} sort={sort} />
                    ))}
                  </tbody>
                </table>
              </div>
              {rows.length > shown && (
                <div className="mt-4 text-center">
                  <p className="text-sm text-ink-3">
                    Showing {shown.toLocaleString('en-GB')} of {rows.length.toLocaleString('en-GB')}
                  </p>
                  <button type="button" className="btn mt-2" onClick={() => update({ show: String(shown + PAGE) })}>
                    Show more
                  </button>
                </div>
              )}
            </>
          )}
        </>
      )}
    </div>
  );
}
