import { describe, expect, it } from 'vitest';
import { percentileFasterThan, type GlobalStats } from './global';

describe('percentileFasterThan', () => {
  const stats: GlobalStats = {
    puzzleNumber: 1,
    totalPlayers: 100,
    // won in 1..6 guesses
    distribution: [10, 20, 30, 20, 10, 5],
    losses: 5,
  };

  it('a guessCount of 1 beats everyone else (90 of 100 finished worse)', () => {
    expect(percentileFasterThan(stats, 1)).toBe(90);
  });

  it('a guessCount of 6 only beats losses (5 of 100)', () => {
    expect(percentileFasterThan(stats, 6)).toBe(5);
  });

  it('returns null when nothing has finished yet', () => {
    const empty: GlobalStats = { puzzleNumber: 1, totalPlayers: 0, distribution: [0, 0, 0, 0, 0, 0], losses: 0 };
    expect(percentileFasterThan(empty, 3)).toBeNull();
  });
});
