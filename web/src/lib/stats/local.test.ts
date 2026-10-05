import { beforeEach, describe, expect, it, vi } from 'vitest';
import { loadPracticeSeen, loadStats, loadTodayProgress, markPracticeSeen, recordResult, saveTodayProgress } from './local';

function stubStorage() {
  const data = new Map<string, string>();
  vi.stubGlobal('localStorage', {
    getItem: (k: string) => data.get(k) ?? null,
    setItem: (k: string, v: string) => void data.set(k, v),
    removeItem: (k: string) => void data.delete(k),
  });
}

describe('recordResult', () => {
  beforeEach(stubStorage);

  it('counts a finished puzzle once, however many times it is recorded', () => {
    recordResult(5, true, 3);
    recordResult(5, true, 3); // e.g. the page was reloaded on the results screen
    recordResult(5, true, 3);
    const stats = loadStats();
    expect(stats.played).toBe(1);
    expect(stats.wins).toBe(1);
    expect(stats.distribution[2]).toBe(1);
    expect(stats.currentStreak).toBe(1);
  });

  it('builds a streak across consecutive days and resets it on a loss', () => {
    recordResult(1, true, 2);
    recordResult(2, true, 4);
    expect(loadStats().currentStreak).toBe(2);
    recordResult(3, false, 6);
    const stats = loadStats();
    expect(stats.currentStreak).toBe(0);
    expect(stats.maxStreak).toBe(2);
    expect(stats.played).toBe(3);
  });
});

describe('practice seen list', () => {
  beforeEach(stubStorage);

  it('remembers what was shown and does not duplicate', () => {
    markPracticeSeen(1001);
    markPracticeSeen(1002);
    markPracticeSeen(1001);
    expect(loadPracticeSeen()).toEqual([1001, 1002]);
  });

  it('starts over once everything on offer has been seen, keeping the one just shown', () => {
    markPracticeSeen(1001);
    markPracticeSeen(1002);
    markPracticeSeen(1003, [1001, 1002, 1003]); // 1003 completes the set
    expect(loadPracticeSeen()).toEqual([1003]);
  });

  it('survives corrupt storage', () => {
    localStorage.setItem('yearth:practice-seen', '{not json');
    expect(loadPracticeSeen()).toEqual([]);
  });
});

describe('saved progress is tied to the exact puzzle', () => {
  beforeEach(stubStorage);
  const guesses = [{ year: 1947, band: 'hit' as const, direction: null }];

  it('restores guesses made on the same puzzle', () => {
    saveTodayProgress({ puzzleNumber: 7, puzzleKey: '/globes/aaa.topo.json', guesses, blankMode: false });
    expect(loadTodayProgress(7, '/globes/aaa.topo.json')?.guesses).toEqual(guesses);
  });

  it('ignores them if puzzle #7 is now a different puzzle (the schedule was regenerated)', () => {
    saveTodayProgress({ puzzleNumber: 7, puzzleKey: '/globes/aaa.topo.json', guesses, blankMode: false });
    expect(loadTodayProgress(7, '/globes/bbb.topo.json')).toBeNull();
  });

  it('ignores progress saved without a key when a key is required', () => {
    saveTodayProgress({ puzzleNumber: 7, guesses, blankMode: false });
    expect(loadTodayProgress(7, '/globes/aaa.topo.json')).toBeNull();
  });

  it('still matches by number alone when no key is asked for', () => {
    saveTodayProgress({ puzzleNumber: 7, guesses, blankMode: false });
    expect(loadTodayProgress(7)).not.toBeNull();
    expect(loadTodayProgress(8)).toBeNull();
  });
});
