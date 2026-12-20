import { describe, expect, it } from 'vitest';
import { shortBucket } from './MaturityCard';

describe('shortBucket', () => {
  it('shortens fiscal years and the after bucket for the axis', () => {
    expect(shortBucket('FY2027')).toBe('FY27');
    expect(shortBucket('After FY2031')).toBe('Later');
    expect(shortBucket('Something else')).toBe('Something else');
  });
});
