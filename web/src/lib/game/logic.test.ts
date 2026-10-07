import { describe, expect, it } from 'vitest';
import { bandForDistance, evaluateGuess, MIN_YEAR, validYearRange, yearOf } from './logic';

describe('yearOf', () => {
  it('parses full dates', () => {
    expect(yearOf('1975-06-25')).toBe(1975);
  });
  it('parses bare years', () => {
    expect(yearOf('1962')).toBe(1962);
  });
  it('parses BCE (negative) years', () => {
    expect(yearOf('-0900')).toBe(-900);
  });
});

describe('bandForDistance', () => {
  it.each([
    [0, 'hit'],
    [1, 'hot'],
    [10, 'hot'],
    [11, 'warm'],
    [30, 'warm'],
    [31, 'cold'],
    [100, 'cold'],
  ] as const)('distance %i -> %s', (distance, band) => {
    expect(bandForDistance(distance)).toBe(band);
  });
});

describe('validYearRange', () => {
  it('spec\'s own worked example: 1975-06-25 to 1980-04-18 displays as 1975-1979', () => {
    // the spec shows this window as "Correct: any year 1975–1979"
    expect(validYearRange({ from: '1975-06-25', to: '1980-04-18' }, 2026)).toEqual([1975, 1979]);
  });

  it('a window entirely within one calendar year still includes that year', () => {
    // from and to land in the same year (1975) -- naively doing `toYear - 1`
    // would wrongly produce an empty/invalid range (1975, 1974)
    expect(validYearRange({ from: '1975-06-25', to: '1975-08-01' }, 2026)).toEqual([1975, 1975]);
  });

  it('a multi-year window excludes the "to" year itself', () => {
    expect(validYearRange({ from: '1975-01-01', to: '1980-01-01' }, 2026)).toEqual([1975, 1979]);
  });

  it('open "to" (still ongoing) uses maxYear', () => {
    expect(validYearRange({ from: '1991-12-26', to: null }, 2026)).toEqual([1991, 2026]);
  });

  it('open "from" (predates the atlas) uses MIN_YEAR', () => {
    expect(validYearRange({ from: null, to: '1950-01-01' }, 2026)).toEqual([MIN_YEAR, 1949]);
  });
});

describe('evaluateGuess', () => {
  const window = { from: '1975-06-25', to: '1980-04-18' };

  it('hits with no direction when inside the window', () => {
    expect(evaluateGuess(1977, window, 2026)).toEqual({ year: 1977, band: 'hit', direction: null });
  });
  it('hits on the first valid year', () => {
    expect(evaluateGuess(1975, window, 2026).band).toBe('hit');
  });
  it('hits on the last valid year', () => {
    expect(evaluateGuess(1979, window, 2026).band).toBe('hit');
  });
  it('points later when guessed too early, banded by distance', () => {
    expect(evaluateGuess(1965, window, 2026)).toEqual({ year: 1965, band: 'hot', direction: 'later' }); // 10 early
    expect(evaluateGuess(1945, window, 2026)).toEqual({ year: 1945, band: 'warm', direction: 'later' }); // 30 early
    expect(evaluateGuess(1900, window, 2026)).toEqual({ year: 1900, band: 'cold', direction: 'later' });
  });
  it('points earlier when guessed too late, banded by distance', () => {
    expect(evaluateGuess(1989, window, 2026)).toEqual({ year: 1989, band: 'hot', direction: 'earlier' }); // 10 late
    expect(evaluateGuess(2015, window, 2026)).toEqual({ year: 2015, band: 'cold', direction: 'earlier' }); // 36 late
  });
});
