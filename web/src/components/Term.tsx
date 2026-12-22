import { useId, useState, type KeyboardEvent, type ReactNode } from 'react';
import { explain } from '../lib/glossary';

/**
 * A finance term with its plain explanation: shown on hover or keyboard focus, and pinned open
 * by a click or tap (phones have no hover). Renders the plain text when there's no explanation.
 */
export function Term({ term, children, className = '' }: { term: string; children?: ReactNode; className?: string }) {
  const text = explain(term);
  const id = useId();
  const [hover, setHover] = useState(false);
  const [pinned, setPinned] = useState(false);
  if (!text) return <span className={className}>{children ?? term}</span>;
  const open = hover || pinned;
  const onKey = (e: KeyboardEvent) => {
    if (e.key === 'Escape') {
      setPinned(false);
      setHover(false);
    }
  };
  return (
    <span className="relative inline-block" onMouseEnter={() => setHover(true)} onMouseLeave={() => setHover(false)}>
      <button
        type="button"
        className={`term ${className}`}
        aria-describedby={open ? id : undefined}
        aria-expanded={open}
        onClick={() => setPinned((p) => !p)}
        onFocus={() => setHover(true)}
        onBlur={() => {
          setHover(false);
          setPinned(false);
        }}
        onKeyDown={onKey}
      >
        {children ?? term}
      </button>
      {open && (
        <span
          role="tooltip"
          id={id}
          className="absolute left-0 top-full z-30 mt-1.5 block w-72 max-w-[calc(100vw-2rem)] border border-rule-strong bg-surface p-2.5 text-left text-[0.8125rem] font-normal normal-case leading-snug tracking-normal text-ink shadow-lg"
        >
          {text}
        </span>
      )}
    </span>
  );
}
