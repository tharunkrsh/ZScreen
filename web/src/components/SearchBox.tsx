import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { searchCompanies } from '../lib/api';
import { IS_MOCK } from '../lib/env';
import type { SearchResult } from '../types';
import { IconSearch } from './Icons';

interface Props {
  size?: 'lg' | 'sm';
  autoFocus?: boolean;
}

const TICKERISH = /^[A-Za-z][A-Za-z0-9.\-]{0,9}$/;

/**
 * Company search with autocomplete. Enter opens the highlighted company or the ticker typed in
 * full; anything else goes to the results page, where it can be sorted and filtered.
 */
export function SearchBox({ size = 'lg', autoFocus = false }: Props) {
  const navigate = useNavigate();
  const id = useId();
  const listId = `${id}-list`;
  const inputRef = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<SearchResult[]>([]);
  const [resultsFor, setResultsFor] = useState('');
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const q = query.trim();
    if (!q) {
      setResults([]);
      setResultsFor('');
      setLoading(false);
      return;
    }
    const ctrl = new AbortController();
    setLoading(true);
    const timer = window.setTimeout(() => {
      searchCompanies(q, 8, ctrl.signal)
        .then((r) => {
          setResults(r.results);
          setResultsFor(q);
          setActive(-1);
        })
        .catch(() => {
          if (!ctrl.signal.aborted) {
            setResults([]);
            setResultsFor(q);
          }
        })
        .finally(() => {
          if (!ctrl.signal.aborted) setLoading(false);
        });
    }, 150);
    return () => {
      ctrl.abort();
      window.clearTimeout(timer);
    };
  }, [query]);

  const go = (ticker: string) => {
    const t = ticker.trim().toUpperCase();
    if (!t) return;
    setQuery('');
    setOpen(false);
    setActive(-1);
    inputRef.current?.blur();
    navigate(`/company/${encodeURIComponent(t)}`);
  };

  const showAll = () => {
    const q = query.trim();
    setQuery('');
    setOpen(false);
    setActive(-1);
    inputRef.current?.blur();
    navigate(q ? `/companies?${new URLSearchParams({ q }).toString()}` : '/companies');
  };

  const submit = () => {
    const q = query.trim();
    if (!q) return showAll();
    if (active === results.length && results.length > 0) return showAll();
    if (active >= 0 && results[active]) return go(results[active].ticker);
    const exact = results.find((r) => r.ticker.toUpperCase() === q.toUpperCase());
    if (exact) return go(exact.ticker);
    // Nothing in the list matches: it may still be a ticker, and the company page says if not.
    if (resultsFor === q && results.length === 0 && TICKERISH.test(q)) return go(q);
    showAll();
  };

  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setOpen(true);
      setActive((a) => (results.length ? (a + 1) % (results.length + 1) : -1));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setOpen(true);
      setActive((a) => (results.length ? (a <= 0 ? results.length : a - 1) : -1));
    } else if (e.key === 'Enter') {
      e.preventDefault();
      submit();
    } else if (e.key === 'Escape') {
      if (open) {
        e.preventDefault();
        setOpen(false);
        setActive(-1);
      } else {
        setQuery('');
        inputRef.current?.blur();
      }
    }
  };

  const showList = open && query.trim().length > 0;
  const lg = size === 'lg';

  return (
    <div className="relative w-full">
      <form
        role="search"
        onSubmit={(e) => {
          e.preventDefault();
          submit();
        }}
      >
        <label htmlFor={`${id}-input`} className="sr-only">
          Search companies by ticker or name
        </label>
        <div
          className={`flex items-center border bg-surface transition-colors focus-within:border-accent ${
            lg ? 'gap-3 rounded-xl border-rule-strong px-4 shadow-panel' : 'gap-2 rounded-lg border-rule px-2.5'
          }`}
        >
          <IconSearch className="shrink-0 text-ink-3" width={lg ? 22 : 16} height={lg ? 22 : 16} />
          <input
            ref={inputRef}
            data-search-input=""
            aria-keyshortcuts="/"
            id={`${id}-input`}
            type="text"
            role="combobox"
            aria-expanded={showList}
            aria-controls={listId}
            aria-autocomplete="list"
            aria-activedescendant={active >= 0 ? `${id}-opt-${active}` : undefined}
            autoComplete="off"
            autoCapitalize="characters"
            spellCheck={false}
            autoFocus={autoFocus}
            placeholder={lg ? `Ticker or company name, e.g. ${IS_MOCK ? 'ZQRY' : 'AAPL or Coca-Cola'}` : 'Search ticker or name'}
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setActive(-1);
              setOpen(true);
            }}
            onFocus={() => setOpen(true)}
            onBlur={() => setOpen(false)}
            onKeyDown={onKeyDown}
            className={`min-w-0 flex-1 bg-transparent text-ink placeholder:text-ink-3 focus:outline-none ${
              lg ? 'py-4 text-xl' : 'py-1.5 text-sm'
            }`}
          />
          {lg && (
            <button type="submit" className="btn btn-primary shrink-0">
              Search
            </button>
          )}
        </div>
      </form>

      <ul
        id={listId}
        role="listbox"
        aria-label="Matching companies"
        hidden={!showList}
        className={`absolute left-0 right-0 z-30 mt-1.5 overflow-hidden rounded-lg border border-rule bg-surface py-1 shadow-lg ${
          lg ? 'text-base' : 'text-sm'
        }`}
      >
        {results.map((r, i) => (
          <li
            key={r.ticker}
            id={`${id}-opt-${i}`}
            role="option"
            aria-selected={i === active}
            onMouseDown={(e) => e.preventDefault()}
            onMouseEnter={() => setActive(i)}
            onClick={() => go(r.ticker)}
            className={`flex cursor-pointer items-baseline gap-3 px-3 py-2 ${i === active ? 'bg-accent-soft' : ''}`}
          >
            <span className="num w-16 shrink-0 font-semibold text-ink">{r.ticker}</span>
            <span className="min-w-0 flex-1 truncate text-ink-2">{r.name}</span>
            {r.demo && <span className="shrink-0 text-xs text-ink-3">Demo</span>}
          </li>
        ))}
        {results.length > 0 && (
          <li
            id={`${id}-opt-${results.length}`}
            role="option"
            aria-selected={active === results.length}
            onMouseDown={(e) => e.preventDefault()}
            onMouseEnter={() => setActive(results.length)}
            onClick={showAll}
            className={`cursor-pointer border-t border-rule px-3 py-2 font-semibold text-accent ${active === results.length ? 'bg-accent-soft' : ''}`}
          >
            See all results for “{query.trim()}”
          </li>
        )}
        {results.length === 0 && (
          <li role="presentation" className="px-3 py-2 text-ink-3">
            {loading || resultsFor !== query.trim()
              ? 'Searching…'
              : TICKERISH.test(query.trim())
                ? `No matches. Press Enter to open ${query.trim().toUpperCase()}.`
                : 'No matching companies.'}
          </li>
        )}
      </ul>
    </div>
  );
}
