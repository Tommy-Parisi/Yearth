// The two things the game reports, and the checks that keep junk out of the counters.
// Nothing here carries an identifier: a puzzle number and what happened in it.

export const MAX_PUZZLE = 400;

/** One counter to bump: a named measure and the bucket it falls in. */
export interface Tally {
  metric: string;
  bucket: string;
}

export type GameEvent =
  | { type: 'start'; puzzle: number }
  | {
      type: 'finish';
      puzzle: number;
      won: boolean;
      /** guesses used, 1-6 (a loss is always 6) */
      guesses: number;
      /** games finished before this one: 0 = first, 1 = 1-2, 2 = 3-9, 3 = 10+ */
      bucket: number;
      /** optional extra measures about this game, already checked against the allowed values */
      tallies: Tally[];
    }
  | { type: 'tally'; puzzle: number; tally: Tally };

const isInt = (v: unknown, min: number, max: number): v is number =>
  typeof v === 'number' && Number.isInteger(v) && v >= min && v <= max;

const oneOf = <T extends string>(v: unknown, allowed: readonly T[]): v is T => typeof v === 'string' && (allowed as readonly string[]).includes(v);

const BANDS = ['hit', 'hot', 'warm', 'cold'] as const;
const MODES = ['standard', 'blank'] as const;
const DEVICES = ['mobile', 'desktop'] as const;
const TIMES = ['<1m', '1-3m', '3-10m', '10m+'] as const;

/** Standalone counters (not tied to finishing a game). puzzle: true means a daily puzzle number is required,
 * false means it must be 0 (the measure isn't about one puzzle). */
const TALLIES: Record<string, { puzzle: boolean; max?: number; buckets: readonly string[] }> = {
  share: { puzzle: true, buckets: ['copied', 'native', 'fallback'] },
  // practice-only globes are numbered 1001 and up, and can be reported too
  report: { puzzle: true, max: 1100, buckets: ['clicked'] },
  practice_start: { puzzle: false, buckets: ['after-daily', 'daily-unplayed'] },
  practice_finish: { puzzle: false, buckets: ['win', 'loss'] },
};

/** The optional fields of a finish event, turned into counters. Anything missing or not allowed is dropped. */
function finishTallies(e: Record<string, unknown>, won: boolean): Tally[] {
  const out: Tally[] = [];
  // the decade of the first guess, e.g. 1960 for 1963: a decade is as precise as this ever gets
  if (isInt(e.firstGuess, 0, 2100) && e.firstGuess % 10 === 0) out.push({ metric: 'first_guess', bucket: String(e.firstGuess) });
  if (oneOf(e.best, BANDS)) out.push({ metric: 'best_band', bucket: e.best });
  if (oneOf(e.mode, MODES)) out.push({ metric: 'mode_result', bucket: `${e.mode}-${won ? 'win' : 'loss'}` });
  if (oneOf(e.device, DEVICES)) out.push({ metric: 'device_result', bucket: `${e.device}-${won ? 'win' : 'loss'}` });
  if (oneOf(e.time, TIMES)) out.push({ metric: 'solve_time', bucket: e.time });
  return out;
}

/** Returns the event if the payload is well formed, otherwise null. Extra fields are ignored. */
export function parseEvent(raw: unknown): GameEvent | null {
  if (typeof raw !== 'object' || raw === null) return null;
  const e = raw as Record<string, unknown>;
  if (e.type === 'tally') {
    if (typeof e.metric !== 'string' || !Object.hasOwn(TALLIES, e.metric)) return null;
    const rule = TALLIES[e.metric];
    if (!oneOf(e.bucket, rule.buckets)) return null;
    if (rule.puzzle ? !isInt(e.puzzle, 1, rule.max ?? MAX_PUZZLE) : e.puzzle !== 0) return null;
    return { type: 'tally', puzzle: e.puzzle as number, tally: { metric: e.metric, bucket: e.bucket } };
  }
  if (!isInt(e.puzzle, 1, MAX_PUZZLE)) return null;
  if (e.type === 'start') return { type: 'start', puzzle: e.puzzle };
  if (e.type === 'finish') {
    if (typeof e.won !== 'boolean') return null;
    if (!isInt(e.guesses, 1, 6) || !isInt(e.bucket, 0, 3)) return null;
    if (!e.won && e.guesses !== 6) return null;
    return { type: 'finish', puzzle: e.puzzle, won: e.won, guesses: e.guesses, bucket: e.bucket, tallies: finishTallies(e, e.won) };
  }
  return null;
}

export interface Row {
  puzzle: number;
  starts: number;
  finishes: number;
  losses: number;
  g1: number; g2: number; g3: number; g4: number; g5: number; g6: number;
  b0: number; b1: number; b2: number; b3: number;
}

/** The shape the game's results screen reads (see web/src/lib/stats/global.ts). */
export function publicStats(row: Row | null, puzzle: number) {
  const r = row ?? ({ finishes: 0, losses: 0, g1: 0, g2: 0, g3: 0, g4: 0, g5: 0, g6: 0 } as Row);
  return {
    puzzleNumber: puzzle,
    totalPlayers: r.finishes,
    distribution: [r.g1, r.g2, r.g3, r.g4, r.g5, r.g6],
    losses: r.losses,
  };
}

/** Per-day numbers for the owner: no rates are stored, so they are worked out here. */
export type Counters = Record<number, Record<string, Record<string, number>>>;

export function groupCounters(rows: { puzzle: number; metric: string; bucket: string; n: number }[]): Counters {
  const out: Counters = {};
  for (const r of rows) ((out[r.puzzle] ??= {})[r.metric] ??= {})[r.bucket] = r.n;
  return out;
}

export function summarize(rows: Row[], counters: Counters = {}) {
  return rows.map((r) => {
    const wins = r.g1 + r.g2 + r.g3 + r.g4 + r.g5 + r.g6;
    const avgGuesses = wins ? (r.g1 + 2 * r.g2 + 3 * r.g3 + 4 * r.g4 + 5 * r.g5 + 6 * r.g6) / wins : null;
    return {
      puzzle: r.puzzle,
      starts: r.starts,
      finishes: r.finishes,
      finishRate: r.starts ? Math.min(100, Math.round((r.finishes / r.starts) * 100)) : null,
      winRate: r.finishes ? Math.round((wins / r.finishes) * 100) : null,
      avgGuessesWhenWon: avgGuesses === null ? null : Math.round(avgGuesses * 100) / 100,
      distribution: [r.g1, r.g2, r.g3, r.g4, r.g5, r.g6],
      losses: r.losses,
      firstGame: r.b0,
      games1to2: r.b1,
      games3to9: r.b2,
      games10plus: r.b3,
      // of the people who finished, how many were still playing at guess 1..6 (a win on guess k ends the game at k)
      stillPlayingAtGuess: [0, 1, 2, 3, 4, 5].map((k) => r.finishes - [r.g1, r.g2, r.g3, r.g4, r.g5, r.g6].slice(0, k).reduce((a, b) => a + b, 0)),
      measures: counters[r.puzzle] ?? {},
      returningShare: r.finishes ? Math.round(((r.b1 + r.b2 + r.b3) / r.finishes) * 100) : null,
    };
  });
}
