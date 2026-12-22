import { useId, useLayoutEffect, useRef, useState, type KeyboardEvent, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { explain } from '../lib/glossary';
import { placeTip } from '../lib/placeTip';

/**
 * Hover text, drawn on top of the whole page rather than inside its parent: a table that scrolls
 * sideways would otherwise cut it off.
 */
function Tip({ id, anchor, children }: { id: string; anchor: HTMLElement; children: ReactNode }) {
  const ref = useRef<HTMLSpanElement>(null);
  const [pos, setPos] = useState<{ left: number; top: number } | null>(null);

  useLayoutEffect(() => {
    const place = () => {
      if (!ref.current) return;
      const { width, height } = ref.current.getBoundingClientRect();
      const screen = { width: document.documentElement.clientWidth, height: window.innerHeight };
      setPos(placeTip(anchor.getBoundingClientRect(), { width, height }, screen));
    };
    place();
    // Capture, so scrolling inside a table moves it too.
    window.addEventListener('scroll', place, true);
    window.addEventListener('resize', place);
    return () => {
      window.removeEventListener('scroll', place, true);
      window.removeEventListener('resize', place);
    };
  }, [anchor]);

  return createPortal(
    <span
      ref={ref}
      role="tooltip"
      id={id}
      style={{ left: pos?.left ?? 0, top: pos?.top ?? 0, visibility: pos ? 'visible' : 'hidden' }}
      className="no-print fixed z-50 block w-72 max-w-[calc(100vw-1rem)] border border-rule-strong bg-surface p-2.5 text-left text-[0.8125rem] font-normal normal-case leading-snug tracking-normal text-ink shadow-lg"
    >
      {children}
    </span>,
    document.body,
  );
}

/**
 * A plain explanation shown on hover or keyboard focus, and pinned open by a click or tap (phones
 * have no hover). Spread `area` on the element to hover over and `button` on the words inside it,
 * and render `tip` anywhere in between.
 */
export function useExplanation(text: string) {
  const id = useId();
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const [hover, setHover] = useState(false);
  const [pinned, setPinned] = useState(false);
  const open = hover || pinned;
  const close = () => {
    setHover(false);
    setPinned(false);
  };
  return {
    area: { ref: setAnchor, onMouseEnter: () => setHover(true), onMouseLeave: () => setHover(false) },
    button: {
      type: 'button' as const,
      'aria-describedby': open ? id : undefined,
      'aria-expanded': open,
      onClick: () => setPinned((p) => !p),
      onFocus: () => setHover(true),
      onBlur: close,
      onKeyDown: (e: KeyboardEvent) => {
        if (e.key === 'Escape') close();
      },
    },
    tip:
      open && anchor ? (
        <Tip id={id} anchor={anchor}>
          {text}
        </Tip>
      ) : null,
  };
}

function Explained({ text, children, className }: { text: string; children: ReactNode; className: string }) {
  const { area, button, tip } = useExplanation(text);
  return (
    <span {...area} className="inline-block">
      <button {...button} className={`term ${className}`}>
        {children}
      </button>
      {tip}
    </span>
  );
}

/** A finance term with its explanation from the glossary, or the plain text when there isn't one. */
export function Term({ term, children, className = '' }: { term: string; children?: ReactNode; className?: string }) {
  const text = explain(term);
  if (!text) return <span className={className}>{children ?? term}</span>;
  return (
    <Explained text={text} className={className}>
      {children ?? term}
    </Explained>
  );
}
