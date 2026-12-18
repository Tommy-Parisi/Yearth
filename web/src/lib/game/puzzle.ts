import type { Puzzle, Tell, Window } from './types';
import { unseal } from './seal';

// Written by pipeline/schedule.py: the launch day, how many daily puzzles exist, and the
// puzzle numbers reserved for Practice. Bundled into the app, so there is no extra request.
import schedule from './schedule.json';

export const DAILY_COUNT: number = schedule.daily;
const PRACTICE_ONLY: number[] = schedule.practice;
/** Practice-only puzzles are numbered from here, so they can never collide with a daily. */
const PRACTICE_NUMBER_START = 1001;

// The daily puzzle rolls over at midnight US Eastern (EST in winter, EDT in summer), so everyone
// gets the same puzzle on the same calendar day, as seen from New York.
const ROLLOVER_ZONE = 'America/New_York';
// Puzzle #1's calendar day, in that zone. Puzzle number = days since launch + 1, minus any paused days.

/** The calendar date (y, m, d) it currently is in the rollover zone. */
function easternDate(now: Date): { year: number; month: number; day: number } {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: ROLLOVER_ZONE,
    year: 'numeric',
    month: 'numeric',
    day: 'numeric',
  }).formatToParts(now);
  const get = (type: string) => Number(parts.find((p) => p.type === type)!.value);
  return { year: get('year'), month: get('month'), day: get('day') };
}

/** When the next daily puzzle appears (the next midnight US Eastern), as epoch milliseconds, to the second.
 * Searched for rather than worked out from the clock, so the 23 and 25 hour days around a clock change come out right. */
export function nextPuzzleTime(now = new Date()): number {
  const key = (t: number) => {
    const { year, month, day } = easternDate(new Date(t));
    return year * 10_000 + month * 100 + day;
  };
  const today = key(now.getTime());
  let lo = now.getTime(); // still today
  let hi = lo + 26 * 3_600_000; // tomorrow for certain
  while (hi - lo > 1000) {
    const mid = Math.floor((lo + hi) / 2);
    if (key(mid) === today) lo = mid;
    else hi = mid;
  }
  return hi;
}

/** A run of calendar days (inclusive, US Eastern) the site was down: no puzzle was served, so none is used up. */
export interface Pause {
  from: string;
  to: string;
}
const PAUSES: Pause[] = (schedule as { pauses?: Pause[] }).pauses ?? [];

const utcDay = (iso: string): number => {
  const [y, m, d] = iso.split('-').map(Number);
  return Date.UTC(y, m - 1, d);
};

/** Today's puzzle number (rolls over at midnight US Eastern). Paused days are skipped: the number picks up
 * where it left off, so nobody loses the puzzles that fell inside an outage. */
export function todaysPuzzleNumber(now = new Date(), launchDay = schedule.launch, pauses: Pause[] = PAUSES): number {
  const { year, month, day } = easternDate(now);
  // compare calendar days via UTC midnights, which are always exactly 24h apart (no DST in the way)
  const today = Date.UTC(year, month - 1, day);
  const launch = utcDay(launchDay);
  let skipped = 0;
  for (const p of pauses) {
    const from = utcDay(p.from);
    const to = Math.min(utcDay(p.to), today);
    if (to >= from) skipped += Math.round((to - from) / 86_400_000) + 1;
  }
  return Math.max(1, Math.round((today - launch) / 86_400_000) + 1 - skipped);
}

/** Which puzzle file a number lives in. Daily numbers past the last scheduled one start over from #1
 * until more are generated; practice-only puzzles are their own numbers. */
function fileNumberFor(n: number): number {
  // dev-only: ?file=99 loads web/public/puzzles/99.json, to eyeball a date
  // that isn't in the schedule (never active in production builds)
  if (import.meta.env.DEV) {
    const override = new URLSearchParams(location.search).get('file');
    if (override) return Number(override);
  }
  if (n >= PRACTICE_NUMBER_START) return n;
  return ((n - 1) % DAILY_COUNT) + 1;
}

export interface PracticeOptions {
  /** the puzzle number to avoid repeating straight away */
  exclude?: number;
  /** the player has already finished today's daily, so replaying it can't spoil anything */
  includeToday?: boolean;
  /** puzzles this player has already practised: unseen ones are preferred until all have been seen */
  seen?: number[];
  now?: Date;
}

/** Every puzzle Practice may offer right now: the practice-only set, every daily that is already over,
 * and today's daily only if the player has finished it. Never a future daily. */
export function practicePool({ includeToday = false, now = new Date() }: PracticeOptions = {}): number[] {
  const today = Math.min(todaysPuzzleNumber(now), DAILY_COUNT + 1);
  const over = Array.from({ length: Math.max(0, today - 1) }, (_, i) => i + 1);
  const todays = includeToday && today <= DAILY_COUNT ? [today] : [];
  return [...PRACTICE_ONLY, ...over, ...todays];
}

/** A random puzzle for Practice (see practicePool). Prefers ones the player hasn't seen. */
export function randomPracticePuzzleNumber(options: PracticeOptions = {}): number {
  const pool = practicePool(options).filter((n) => n !== options.exclude);
  const choices = pool.length > 0 ? pool : PRACTICE_ONLY;
  const seen = new Set(options.seen ?? []);
  const unseen = choices.filter((n) => !seen.has(n));
  const from = unseen.length > 0 ? unseen : choices;
  return from[Math.floor(Math.random() * from.length)];
}

/** Resolve a path under public/ against Vite's base, so the site works when
 * hosted from a subpath (e.g. GitHub Pages). */
export function assetUrl(path: string): string {
  return import.meta.env.BASE_URL + path.replace(/^\//, '');
}

export async function loadPuzzle(n: number): Promise<Puzzle> {
  const file = fileNumberFor(n);
  const res = await fetch(assetUrl(`puzzles/${file}.json`));
  if (!res.ok) throw new Error(`failed to load puzzle #${n}: ${res.status}`);
  const raw = (await res.json()) as { n: number; sealed: string; globe: string; undefined_borders?: string };
  // The answer (render date, window, tells) ships sealed, keyed by the file's own puzzle
  // number, so it can't be read at a glance in the JSON or the URL (see seal.ts).
  const answer = unseal<{ render_date: string; window: Window; tells: Tell[] }>(raw.sealed, raw.n);
  return {
    n,
    key: raw.globe,
    ...answer,
    globe: assetUrl(raw.globe),
    undefined_borders: raw.undefined_borders && assetUrl(raw.undefined_borders),
  };
}
