import { describe, expect, it } from 'vitest';
import { bestBand, decadeOf, experienceBucket, timeBucket } from './events';
import type { Guess } from '../game/types';

describe('experienceBucket', () => {
  it('splits first-timers from regulars', () => {
    expect([0, 1, 2, 3, 9, 10, 400].map(experienceBucket)).toEqual([0, 1, 1, 2, 2, 3, 3]);
  });
});

describe('timeBucket', () => {
  it('sorts durations into four buckets', () => {
    expect([0, 59_999, 60_000, 179_000, 180_000, 599_000, 600_000, 3_600_000].map(timeBucket)).toEqual(['<1m', '<1m', '1-3m', '1-3m', '3-10m', '3-10m', '10m+', '10m+']);
  });
});

describe('decadeOf', () => {
  it('rounds a year down to its decade', () => {
    expect([1963, 1960, 1969, 2001].map(decadeOf)).toEqual([1960, 1960, 1960, 2000]);
  });
});

describe('bestBand', () => {
  const g = (band: Guess['band']): Guess => ({ year: 1900, band, direction: band === 'hit' ? null : 'later' });
  it('reports the closest any guess came', () => {
    expect(bestBand([g('cold'), g('warm'), g('cold')])).toBe('warm');
    expect(bestBand([g('cold'), g('hot'), g('hit')])).toBe('hit');
    expect(bestBand([g('cold'), g('cold')])).toBe('cold');
  });
});
