import { describe, expect, it } from 'vitest';
import { parseEvent, publicStats, summarize, type Row } from '../src/events';

describe('parseEvent', () => {
  it('accepts a start and a finish', () => {
    expect(parseEvent({ type: 'start', puzzle: 34 })).toEqual({ type: 'start', puzzle: 34 });
    expect(parseEvent({ type: 'finish', puzzle: 34, won: true, guesses: 3, bucket: 2 })).toEqual({ type: 'finish', puzzle: 34, won: true, guesses: 3, bucket: 2, tallies: [] });
    expect(parseEvent({ type: 'finish', puzzle: 34, won: false, guesses: 6, bucket: 0 })).not.toBeNull();
  });
  it('drops extra fields', () => {
    expect(parseEvent({ type: 'start', puzzle: 5, ip: '1.2.3.4' })).toEqual({ type: 'start', puzzle: 5 });
  });
  it('rejects junk', () => {
    for (const bad of [null, 'x', 5, {}, { type: 'start' }, { type: 'start', puzzle: 0 }, { type: 'start', puzzle: 401 }, { type: 'start', puzzle: 1.5 }, { type: 'start', puzzle: '3' },
      { type: 'nope', puzzle: 3 }, { type: 'finish', puzzle: 3, won: 'yes', guesses: 2, bucket: 0 }, { type: 'finish', puzzle: 3, won: true, guesses: 7, bucket: 0 },
      { type: 'finish', puzzle: 3, won: true, guesses: 0, bucket: 0 }, { type: 'finish', puzzle: 3, won: true, guesses: 2, bucket: 4 },
      { type: 'finish', puzzle: 3, won: false, guesses: 3, bucket: 0 }]) {
      expect(parseEvent(bad)).toBeNull();
    }
  });
});

const row = (o: Partial<Row>): Row => ({ puzzle: 1, starts: 0, finishes: 0, losses: 0, g1: 0, g2: 0, g3: 0, g4: 0, g5: 0, g6: 0, b0: 0, b1: 0, b2: 0, b3: 0, ...o });

describe('extra measures', () => {
  const fin = { type: 'finish', puzzle: 5, won: true, guesses: 2, bucket: 0 };
  it('turns the optional fields on a finish into counters', () => {
    const ev = parseEvent({ ...fin, firstGuess: 1960, best: 'hit', mode: 'blank', device: 'mobile', time: '1-3m' });
    expect(ev && ev.type === 'finish' && ev.tallies).toEqual([
      { metric: 'first_guess', bucket: '1960' }, { metric: 'best_band', bucket: 'hit' }, { metric: 'mode_result', bucket: 'blank-win' },
      { metric: 'device_result', bucket: 'mobile-win' }, { metric: 'solve_time', bucket: '1-3m' },
    ]);
  });
  it('drops values that are not on the allowed lists instead of storing them', () => {
    const ev = parseEvent({ ...fin, firstGuess: 1963, best: 'sorta', mode: '<script>', device: 'toaster', time: 'forever' });
    expect(ev && ev.type === 'finish' && ev.tallies).toEqual([]);
  });
  it('accepts allowed standalone tallies', () => {
    expect(parseEvent({ type: 'tally', metric: 'share', puzzle: 5, bucket: 'copied' })).toEqual({ type: 'tally', puzzle: 5, tally: { metric: 'share', bucket: 'copied' } });
    expect(parseEvent({ type: 'tally', metric: 'practice_start', puzzle: 0, bucket: 'after-daily' })).not.toBeNull();
  });
  it('rejects unknown measures, buckets, and a wrong puzzle number', () => {
    for (const bad of [{ type: 'tally', metric: 'toString', puzzle: 5, bucket: 'x' }, { type: 'tally', metric: 'share', puzzle: 5, bucket: 'texted' },
      { type: 'tally', metric: 'share', puzzle: 0, bucket: 'copied' }, { type: 'tally', metric: 'practice_start', puzzle: 5, bucket: 'after-daily' }]) {
      expect(parseEvent(bad)).toBeNull();
    }
  });
});

describe('publicStats', () => {
  it('maps a row to the shape the game reads', () => {
    expect(publicStats(row({ finishes: 10, losses: 2, g2: 3, g4: 5 }), 7)).toEqual({ puzzleNumber: 7, totalPlayers: 10, distribution: [0, 3, 0, 5, 0, 0], losses: 2 });
  });
  it('returns zeros for a puzzle nobody has played', () => {
    expect(publicStats(null, 9)).toEqual({ puzzleNumber: 9, totalPlayers: 0, distribution: [0, 0, 0, 0, 0, 0], losses: 0 });
  });
});

describe('summarize', () => {
  it('works out rates and the returning share', () => {
    const [s] = summarize([row({ puzzle: 3, starts: 20, finishes: 10, losses: 2, g2: 4, g4: 4, b0: 5, b1: 3, b2: 1, b3: 1 })]);
    expect(s.finishRate).toBe(50);
    expect(s.winRate).toBe(80);
    expect(s.avgGuessesWhenWon).toBe(3);
    expect(s.returningShare).toBe(50);
  });
  it('works out how many were still playing at each guess', () => {
    const [s] = summarize([row({ finishes: 10, g1: 1, g2: 2, g3: 3, losses: 4 })]);
    expect(s.stillPlayingAtGuess).toEqual([10, 9, 7, 4, 4, 4]);
  });
  it('does not divide by zero', () => {
    const [s] = summarize([row({})]);
    expect(s.finishRate).toBeNull();
    expect(s.winRate).toBeNull();
    expect(s.avgGuessesWhenWon).toBeNull();
    expect(s.returningShare).toBeNull();
  });
});
