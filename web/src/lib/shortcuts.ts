/** Keyboard shortcuts. Kept free of the DOM so the rules can be tested directly. */

export type ShortcutAction = 'focusSearch' | 'next' | 'prev' | 'toggle' | 'escape' | 'help';

export const SHORTCUTS: Array<{ keys: string[]; label: string }> = [
  { keys: ['/'], label: 'Search' },
  { keys: ['j', 'k'], label: 'Next / previous ratio' },
  { keys: ['Enter', 'o'], label: 'Open or close the ratio' },
  { keys: ['Esc'], label: 'Close the ratio, leave search, or close this panel' },
  { keys: ['?'], label: 'Show or hide shortcuts' },
];

interface TargetLike {
  tagName?: string;
  isContentEditable?: boolean;
}

interface KeyLike {
  key: string;
  target: unknown;
  ctrlKey?: boolean;
  metaKey?: boolean;
  altKey?: boolean;
  defaultPrevented?: boolean;
}

/** True when the user is typing, so letter keys must reach the field. */
export function isTypingTarget(target: unknown): boolean {
  if (!target || typeof target !== 'object') return false;
  const t = target as TargetLike;
  const tag = (t.tagName ?? '').toUpperCase();
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || t.isContentEditable === true;
}

/**
 * Map a keydown to an action, or null to leave it alone.
 * Nothing fires while typing in a field or with Ctrl, Cmd or Alt held.
 * Enter is not mapped: a focused ratio row is a button, so Enter already toggles it.
 */
export function shortcutFor(e: KeyLike): ShortcutAction | null {
  if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey) return null;
  if (isTypingTarget(e.target)) return null;
  switch (e.key) {
    case '/':
      return 'focusSearch';
    case 'j':
      return 'next';
    case 'k':
      return 'prev';
    case 'o':
      return 'toggle';
    case 'Escape':
      return 'escape';
    case '?':
      return 'help';
    default:
      return null;
  }
}
