// Anonymous play counts. What is sent is a puzzle number and what happened in it, in coarse buckets:
// never an ID, a cookie, or a full list of guesses. The worker (see /worker) only adds the numbers up.
// Does nothing unless VITE_STATS_ENDPOINT is set.

import type { Band, Guess } from '../game/types';

const SENT_KEY = 'yearth:reported';

type Kind = 'start' | 'finish' | 'share' | 'report';
type Sent = Record<Kind, number[]>;

/** How many games the player had finished before this one, as a coarse bucket:
 * 0 = their first, 1 = 1-2, 2 = 3-9, 3 = 10 or more. Says whether people come back, and nothing else. */
export function experienceBucket(gamesBefore: number): 0 | 1 | 2 | 3 {
  if (gamesBefore <= 0) return 0;
  if (gamesBefore <= 2) return 1;
  if (gamesBefore <= 9) return 2;
  return 3;
}

/** How long a round took, in four buckets. */
export function timeBucket(ms: number): '<1m' | '1-3m' | '3-10m' | '10m+' {
  const min = ms / 60_000;
  if (min < 1) return '<1m';
  if (min < 3) return '1-3m';
  if (min < 10) return '3-10m';
  return '10m+';
}

/** The first guess rounded down to its decade (1963 -> 1960). */
export function decadeOf(year: number): number {
  return Math.floor(year / 10) * 10;
}

/** The closest any guess came: a hit if one was inside the window, otherwise the best of hot / warm / cold. */
export function bestBand(guesses: Guess[]): Band {
  for (const b of ['hit', 'hot', 'warm'] as const) if (guesses.some((g) => g.band === b)) return b;
  return 'cold';
}

function loadSent(): Sent {
  const empty: Sent = { start: [], finish: [], share: [], report: [] };
  try {
    const raw = JSON.parse(localStorage.getItem(SENT_KEY) ?? 'null');
    for (const k of Object.keys(empty) as Kind[]) if (Array.isArray(raw?.[k])) empty[k] = raw[k];
  } catch {
    // unreadable: start fresh
  }
  return empty;
}

/** True the first time it is called for this kind and puzzle on this device, so a reload or a second tab can't count twice. */
function firstTime(kind: Kind, puzzle: number): boolean {
  const sent = loadSent();
  if (sent[kind].includes(puzzle)) return false;
  sent[kind] = [...sent[kind], puzzle].slice(-20);
  try {
    localStorage.setItem(SENT_KEY, JSON.stringify(sent));
  } catch {
    // no storage: send anyway rather than lose the count
  }
  return true;
}

function send(body: object): void {
  const endpoint = import.meta.env.VITE_STATS_ENDPOINT as string | undefined;
  if (!endpoint) return;
  // text/plain keeps this a "simple" request, so the browser doesn't need a preflight round trip
  fetch(`${endpoint}/event`, { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: JSON.stringify(body), keepalive: true }).catch(() => {});
}

export function reportStart(puzzle: number): void {
  if (firstTime('start', puzzle)) send({ type: 'start', puzzle });
}

export interface FinishDetails {
  guesses: Guess[];
  won: boolean;
  gamesBefore: number;
  blank: boolean;
  /** how long the round took, when this page watched it from the first guess (not for a game reloaded mid-way) */
  elapsedMs: number | null;
}

export function reportFinish(puzzle: number, d: FinishDetails): void {
  if (!firstTime('finish', puzzle)) return;
  send({
    type: 'finish',
    puzzle,
    won: d.won,
    guesses: d.won ? d.guesses.length : 6,
    bucket: experienceBucket(d.gamesBefore),
    firstGuess: d.guesses.length ? decadeOf(d.guesses[0].year) : undefined,
    best: bestBand(d.guesses),
    mode: d.blank ? 'blank' : 'standard',
    device: window.matchMedia('(pointer: coarse)').matches ? 'mobile' : 'desktop',
    time: d.elapsedMs === null ? undefined : timeBucket(d.elapsedMs),
  });
}

/** A press of Share (once per puzzle per device) or of "Is this globe wrong?" (the same). */
export function reportOnce(metric: 'share' | 'report', puzzle: number, bucket: string): void {
  if (firstTime(metric, puzzle)) send({ type: 'tally', metric, puzzle, bucket });
}

/** Practice rounds: counted every time, and never tied to a puzzle number. */
export function reportPractice(metric: 'practice_start' | 'practice_finish', bucket: string): void {
  send({ type: 'tally', metric, puzzle: 0, bucket });
}
