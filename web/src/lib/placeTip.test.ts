import { describe, expect, it } from 'vitest';
import { placeTip } from './placeTip';

const screen = { width: 400, height: 800 };
const tip = { width: 288, height: 100 };

describe('placeTip', () => {
  it('sits under its anchor when there is room', () => {
    expect(placeTip({ left: 20, top: 100, bottom: 120 }, tip, screen)).toEqual({ left: 20, top: 126 });
  });
  it('goes above when it would run off the bottom', () => {
    expect(placeTip({ left: 20, top: 750, bottom: 770 }, tip, screen)).toEqual({ left: 20, top: 644 });
  });
  it('stays inside the right edge', () => {
    expect(placeTip({ left: 300, top: 100, bottom: 120 }, tip, screen).left).toBe(104);
  });
  it('stays below when there is no room above either', () => {
    expect(placeTip({ left: 0, top: 20, bottom: 40 }, tip, { width: 400, height: 100 })).toEqual({ left: 8, top: 46 });
  });
});
