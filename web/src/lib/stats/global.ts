export interface GlobalStats {
  puzzleNumber: number;
  totalPlayers: number;
  /** count of players who won in N guesses, index 0 = won in 1 guess ... index 5 = won in 6 */
  distribution: [number, number, number, number, number, number];
  losses: number;
}

/**
 * No backend exists yet -- the spec files this under "Later, optional: a
 * Cloudflare Worker + KV for global stats ('38% solved in 3')." This
 * returns null until VITE_STATS_ENDPOINT is configured; callers must hide
 * the comparison UI on null rather than invent numbers. Real players
 * deserve a real comparison or no comparison, not a plausible-looking fake
 * one. The GlobalStats shape above is what that future backend should
 * return, so wiring it in later is a config change, not a rewrite.
 */
export async function fetchGlobalStats(puzzleNumber: number): Promise<GlobalStats | null> {
  const endpoint = import.meta.env.VITE_STATS_ENDPOINT as string | undefined;
  if (!endpoint) return null;
  try {
    const res = await fetch(`${endpoint}/puzzles/${puzzleNumber}/stats`);
    if (!res.ok) return null;
    return (await res.json()) as GlobalStats;
  } catch {
    return null;
  }
}

/** % of finished games (won or lost) that did strictly worse than this
 * player's guessCount -- "faster than 68% of players". null if there's
 * nothing finished yet to compare against. */
export function percentileFasterThan(stats: GlobalStats, guessCount: number): number | null {
  if (guessCount < 1 || guessCount > 6) return null;
  const finished = stats.distribution.reduce((a, b) => a + b, 0) + stats.losses;
  if (finished === 0) return null;
  const slower = stats.distribution.slice(guessCount).reduce((a, b) => a + b, 0) + stats.losses;
  return Math.round((slower / finished) * 100);
}
