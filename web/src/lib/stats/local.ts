import type { Band, Guess } from '../game/types';

export interface LocalStats {
  played: number;
  wins: number;
  currentStreak: number;
  maxStreak: number;
  /** count of wins by guess number, 1-6 */
  distribution: [number, number, number, number, number, number];
  lastWonPuzzle: number | null;
  /** the last puzzle whose result was recorded, so reloading a finished game can't count it again */
  lastRecordedPuzzle: number | null;
}

export interface TodayProgress {
  puzzleNumber: number;
  /** Puzzle.key of the puzzle these guesses were made on (guards against the number now meaning a different puzzle) */
  puzzleKey?: string;
  guesses: Guess[];
  blankMode: boolean;
}

const STATS_KEY = 'yearth:stats';
const PROGRESS_KEY = 'yearth:progress';
const PRACTICE_SEEN_KEY = 'yearth:practice-seen';

function emptyStats(): LocalStats {
  return { played: 0, wins: 0, currentStreak: 0, maxStreak: 0, distribution: [0, 0, 0, 0, 0, 0], lastWonPuzzle: null, lastRecordedPuzzle: null };
}

// Browser storage can throw (private browsing, blocked site data, cleared
// mid-session) and isn't guaranteed to be there at all -- every read/write
// is wrapped so a storage failure degrades to "no stats remembered", not a
// crash.
export function loadStats(): LocalStats {
  try {
    const raw = localStorage.getItem(STATS_KEY);
    return raw ? { ...emptyStats(), ...JSON.parse(raw) } : emptyStats();
  } catch {
    return emptyStats();
  }
}

function saveStats(stats: LocalStats): void {
  try {
    localStorage.setItem(STATS_KEY, JSON.stringify(stats));
  } catch {
    // best-effort; nothing more to do if storage isn't available
  }
}

/** Call once, when a puzzle ends (won or lost). guessCount is ignored on a
 * loss (not added to the win distribution). */
export function recordResult(puzzleNumber: number, won: boolean, guessCount: number): LocalStats {
  const stats = loadStats();
  if (stats.lastRecordedPuzzle === puzzleNumber) return stats; // already counted (reload / mode switch)
  stats.lastRecordedPuzzle = puzzleNumber;
  stats.played += 1;
  if (won) {
    stats.wins += 1;
    stats.currentStreak = stats.lastWonPuzzle === puzzleNumber - 1 ? stats.currentStreak + 1 : 1;
    stats.maxStreak = Math.max(stats.maxStreak, stats.currentStreak);
    stats.lastWonPuzzle = puzzleNumber;
    if (guessCount >= 1 && guessCount <= 6) stats.distribution[guessCount - 1] += 1;
  } else {
    stats.currentStreak = 0;
  }
  saveStats(stats);
  return stats;
}

/** Saved guesses for this puzzle number. With `puzzleKey`, they are only returned if they were made on that exact
 * puzzle: if the schedule is ever regenerated, an old "solved" for #12 must not show against a new #12. */
export function loadTodayProgress(puzzleNumber: number, puzzleKey?: string): TodayProgress | null {
  try {
    const raw = localStorage.getItem(PROGRESS_KEY);
    if (!raw) return null;
    const progress: TodayProgress = JSON.parse(raw);
    if (progress.puzzleNumber !== puzzleNumber) return null;
    if (puzzleKey !== undefined && progress.puzzleKey !== puzzleKey) return null;
    return progress;
  } catch {
    return null;
  }
}

export function saveTodayProgress(progress: TodayProgress): void {
  try {
    localStorage.setItem(PROGRESS_KEY, JSON.stringify(progress));
  } catch {
    // best-effort
  }
}

export function bandFromGuesses(guesses: Guess[]): Band | null {
  return guesses.length > 0 ? guesses[guesses.length - 1].band : null;
}

/** Practice puzzles this player has already been shown, so Practice can prefer fresh ones. */
export function loadPracticeSeen(): number[] {
  try {
    const raw = localStorage.getItem(PRACTICE_SEEN_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.filter((n) => Number.isInteger(n)) : [];
  } catch {
    return [];
  }
}

export function markPracticeSeen(puzzleNumber: number, resetIfAllSeen?: number[]): void {
  try {
    let seen = loadPracticeSeen();
    if (!seen.includes(puzzleNumber)) seen.push(puzzleNumber);
    // once everything on offer has been seen, start the list over (keeping the one just shown)
    if (resetIfAllSeen && resetIfAllSeen.every((n) => seen.includes(n))) seen = [puzzleNumber];
    localStorage.setItem(PRACTICE_SEEN_KEY, JSON.stringify(seen));
  } catch {
    // best-effort
  }
}
