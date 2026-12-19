import { useEffect, useRef, useState } from 'react';
import { SHORTCUTS, shortcutFor } from '../lib/shortcuts';

const ROW = '[data-metric-row]';

function rows(): HTMLElement[] {
  return Array.from(document.querySelectorAll<HTMLElement>(ROW)).filter((el) => el.offsetParent !== null);
}

function moveRow(step: 1 | -1) {
  const all = rows();
  if (!all.length) return;
  const i = all.indexOf(document.activeElement as HTMLElement);
  const next = i === -1 ? (step === 1 ? 0 : all.length - 1) : Math.min(Math.max(i + step, 0), all.length - 1);
  const el = all[next];
  el?.focus();
  el?.scrollIntoView({ block: 'nearest' });
}

function focusedRow(): HTMLElement | null {
  const el = document.activeElement;
  return el instanceof HTMLElement && el.matches(ROW) ? el : null;
}

function focusSearch() {
  const inputs = Array.from(document.querySelectorAll<HTMLInputElement>('[data-search-input]')).filter((el) => el.offsetParent !== null);
  const input = inputs[0];
  if (input) {
    input.focus();
    input.select();
  }
}

/** Global keyboard shortcuts plus the "?" help panel. */
export function useShortcuts() {
  const [helpOpen, setHelpOpen] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const action = shortcutFor(e);
      if (!action) return;
      switch (action) {
        case 'focusSearch':
          e.preventDefault();
          setHelpOpen(false);
          focusSearch();
          break;
        case 'next':
        case 'prev':
          e.preventDefault();
          moveRow(action === 'next' ? 1 : -1);
          break;
        case 'toggle': {
          const row = focusedRow();
          if (row) {
            e.preventDefault();
            row.click();
          }
          break;
        }
        case 'escape': {
          if (helpOpen) {
            setHelpOpen(false);
            break;
          }
          const row = focusedRow();
          if (row?.getAttribute('aria-expanded') === 'true') row.click();
          break;
        }
        case 'help':
          e.preventDefault();
          setHelpOpen((o) => !o);
          break;
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [helpOpen]);

  return { helpOpen, setHelpOpen };
}

export function ShortcutsPanel({ onClose }: { onClose: () => void }) {
  const closeRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const prev = document.activeElement as HTMLElement | null;
    const panel = panelRef.current;
    closeRef.current?.focus();
    return () => {
      // Give focus back only if it's still on the panel (or was lost with it): a shortcut such
      // as "/" may already have moved it somewhere on purpose.
      const now = document.activeElement;
      if (!now || now === document.body || panel?.contains(now)) prev?.focus?.();
    };
  }, []);

  return (
    <div
      ref={panelRef}
      role="dialog"
      aria-modal="false"
      aria-labelledby="shortcuts-title"
      className="no-print fixed bottom-4 right-4 z-50 w-[min(22rem,calc(100vw-2rem))] border border-rule-strong bg-surface p-4 shadow-lg"
    >
      <div className="flex items-center justify-between gap-3">
        <h2 id="shortcuts-title" className="text-sm font-semibold">
          Keyboard shortcuts
        </h2>
        <button ref={closeRef} type="button" className="text-sm text-ink-3 hover:text-ink" onClick={onClose} aria-label="Close shortcuts">
          Esc
        </button>
      </div>
      <dl className="mt-3 space-y-1.5 text-sm">
        {SHORTCUTS.map((s) => (
          <div key={s.label} className="flex items-baseline gap-3">
            <dt className="flex w-24 shrink-0 gap-1">
              {s.keys.map((k) => (
                <kbd key={k} className="num border border-rule-strong bg-surface-2 px-1.5 py-px font-mono text-xs text-ink">
                  {k}
                </kbd>
              ))}
            </dt>
            <dd className="text-ink-2">{s.label}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
