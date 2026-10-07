import type { Band, Direction, Guess, Window } from './types';

export const MAX_GUESSES = 6;
import schedule from './schedule.json';

// The first year any puzzle can have as its answer (spec: "launch range set by the data audit").
export const MIN_YEAR: number = schedule.years[0];

const DATE_RE = /^(-?\d+)(?:-(\d{2}))?(?:-(\d{2}))?$/;

/** '1975-06-25' -> 1975; '-0900' (900 BCE) -> -900. */
export function yearOf(dateStr: string): number {
  const m = DATE_RE.exec(dateStr);
  if (!m) throw new Error(`unparseable date: ${dateStr}`);
  return Number(m[1]);
}

/**
 * The window is a half-open EXACT-DATE range ([from, to)), but a player only
 * guesses a whole YEAR. Matches the spec's own worked example exactly --
 * { from: "1975-06-25", to: "1980-04-18" } displays as "any year 1975-1979",
 * i.e. simply toYear - 1, not a technically-precise "does this calendar year
 * overlap the exact date range" (which would include part of 1980 too).
 * Clamped to never go below `first`, so a window whose from/to land in the
 * same calendar year (these happen -- two breakpoints 3 weeks apart in 1977,
 * for example) still yields one valid year instead of an empty range.
 */
export function validYearRange(window: Window, maxYear: number): [number, number] {
  const first = window.from ? yearOf(window.from) : MIN_YEAR;
  const last = window.to ? Math.max(first, yearOf(window.to) - 1) : maxYear;
  return [first, last];
}

export function evaluateGuess(year: number, window: Window, maxYear = new Date().getFullYear()): Guess {
  const [first, last] = validYearRange(window, maxYear);

  let direction: Direction = null;
  let distance = 0;
  if (year < first) {
    direction = 'later';
    distance = first - year;
  } else if (year > last) {
    direction = 'earlier';
    distance = year - last;
  }

  return { year, band: bandForDistance(distance), direction };
}

// How far outside the window a guess can be and still earn each colour. Deliberately generous: the colours only say
// "closer" or "farther" and should not pin the answer down. The player is never told these numbers.
export const HOT_MAX_YEARS = 10;
export const WARM_MAX_YEARS = 30;

export function bandForDistance(distance: number): Band {
  if (distance === 0) return 'hit';
  if (distance <= HOT_MAX_YEARS) return 'hot';
  if (distance <= WARM_MAX_YEARS) return 'warm';
  return 'cold';
}

export function isWin(guess: Guess): boolean {
  return guess.band === 'hit';
}

export function gameStatusAfter(guesses: Guess[]): 'playing' | 'won' | 'lost' {
  if (guesses.length > 0 && isWin(guesses[guesses.length - 1])) return 'won';
  if (guesses.length >= MAX_GUESSES) return 'lost';
  return 'playing';
}
