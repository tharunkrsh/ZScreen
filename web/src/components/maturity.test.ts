import { describe, expect, it } from 'vitest';
import { shortBucket } from './MaturityCard';

describe('shortBucket', () => {
  it('uses plain years and shortens the after bucket for the axis', () => {
    expect(shortBucket('2027')).toBe('2027');
    expect(shortBucket('FY2027')).toBe('2027');
    expect(shortBucket('After 2031')).toBe('Later');
    expect(shortBucket('Something else')).toBe('Something else');
  });
});
