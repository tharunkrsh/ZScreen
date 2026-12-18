import { describe, expect, it } from 'vitest';
import { isTypingTarget, shortcutFor } from './shortcuts';

const el = (tagName: string, isContentEditable = false) => ({ tagName, isContentEditable });

describe('keyboard shortcuts', () => {
  it('maps keys outside fields', () => {
    const body = el('BODY');
    expect(shortcutFor({ key: '/', target: body })).toBe('focusSearch');
    expect(shortcutFor({ key: 'j', target: body })).toBe('next');
    expect(shortcutFor({ key: 'k', target: el('BUTTON') })).toBe('prev');
    expect(shortcutFor({ key: 'o', target: el('BUTTON') })).toBe('toggle');
    expect(shortcutFor({ key: 'Escape', target: body })).toBe('escape');
    expect(shortcutFor({ key: '?', target: body })).toBe('help');
    expect(shortcutFor({ key: 'x', target: body })).toBeNull();
  });

  it('is ignored while typing in an input, textarea, select or editable element', () => {
    for (const target of [el('INPUT'), el('textarea'), el('SELECT'), el('DIV', true)]) {
      expect(isTypingTarget(target)).toBe(true);
      for (const key of ['/', 'j', 'k', 'o', 'Escape', '?']) {
        expect(shortcutFor({ key, target })).toBeNull();
      }
    }
  });

  it('is ignored with modifier keys or when already handled', () => {
    const body = el('BODY');
    expect(shortcutFor({ key: 'j', target: body, ctrlKey: true })).toBeNull();
    expect(shortcutFor({ key: 'k', target: body, metaKey: true })).toBeNull();
    expect(shortcutFor({ key: '/', target: body, altKey: true })).toBeNull();
    expect(shortcutFor({ key: '/', target: body, defaultPrevented: true })).toBeNull();
  });
});
