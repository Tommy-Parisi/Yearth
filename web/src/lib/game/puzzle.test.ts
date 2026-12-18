import { describe, expect, it } from 'vitest';
import { DAILY_COUNT, nextPuzzleTime, practicePool, randomPracticePuzzleNumber, todaysPuzzleNumber } from './puzzle';
import schedule from './schedule.json';

// the schedule's own launch day is a real calendar date the tests below don't depend on
const LAUNCH = '2026-10-04';

describe('todaysPuzzleNumber (rolls over at midnight US Eastern)', () => {
  it('is #1 on launch day and #2 the next Eastern day', () => {
    expect(todaysPuzzleNumber(new Date('2026-10-04T12:00:00-04:00'), LAUNCH)).toBe(1);
    expect(todaysPuzzleNumber(new Date('2026-10-05T12:00:00-04:00'), LAUNCH)).toBe(2);
  });

  it('switches exactly at midnight EDT (04:00 UTC), not at midnight UTC', () => {
    expect(todaysPuzzleNumber(new Date('2026-10-05T03:59:59Z'), LAUNCH)).toBe(1); // 23:59:59 EDT on the 4th
    expect(todaysPuzzleNumber(new Date('2026-10-05T04:00:00Z'), LAUNCH)).toBe(2); // 00:00:00 EDT on the 5th
    // 9pm Eastern is already the next day in UTC; it must still be the previous puzzle
    expect(todaysPuzzleNumber(new Date('2026-10-05T01:00:00Z'), LAUNCH)).toBe(1);
  });

  it('switches at midnight EST (05:00 UTC) after the clocks change back on 1 Nov 2026', () => {
    expect(todaysPuzzleNumber(new Date('2026-11-02T04:59:59Z'), LAUNCH)).toBe(29); // 23:59:59 EST on 1 Nov
    expect(todaysPuzzleNumber(new Date('2026-11-02T05:00:00Z'), LAUNCH)).toBe(30); // 00:00:00 EST on 2 Nov
  });

  it('never goes below 1 before launch', () => {
    expect(todaysPuzzleNumber(new Date('2026-01-01T12:00:00Z'), LAUNCH)).toBe(1);
  });
});

describe('paused days (site outage)', () => {
  const pauses = [{ from: '2026-11-05', to: '2026-12-13' }];
  const at = (iso: string) => todaysPuzzleNumber(new Date(`${iso}T12:00:00-05:00`), '2026-10-05', pauses);

  it('is unchanged before the outage', () => {
    expect(at('2026-11-04')).toBe(31);
  });

  it('resumes at the first puzzle nobody saw, then counts on normally', () => {
    expect(at('2026-12-14')).toBe(32);
    expect(at('2026-12-15')).toBe(33);
  });

  it('does not move on during the outage itself', () => {
    expect(at('2026-11-20')).toBe(31);
  });

  it('is what the real schedule uses', () => {
    expect(schedule.pauses).toEqual(pauses);
  });
});

describe('schedule.json', () => {
  it('has a launch day, a daily count and a practice pool that never overlaps the dailies', () => {
    expect(schedule.launch).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    expect(DAILY_COUNT).toBeGreaterThan(0);
    for (const n of schedule.practice) expect(n).toBeGreaterThanOrEqual(1001);
  });
});

describe('practice pool', () => {
  const launchMorning = new Date(`${schedule.launch}T12:00:00-04:00`);
  const daysLater = (n: number) => new Date(launchMorning.getTime() + n * 86_400_000);

  it('on launch day is just the practice-only puzzles, never today or a future daily', () => {
    expect(practicePool({ now: launchMorning }).sort()).toEqual([...schedule.practice].sort());
  });

  it('gains each daily once its day is over', () => {
    const pool = practicePool({ now: daysLater(5) });
    expect(pool).toEqual(expect.arrayContaining([1, 2, 3, 4, 5]));
    expect(pool).not.toContain(6); // today
    expect(pool).not.toContain(7); // the future
  });

  it("includes today's daily only once the player has finished it", () => {
    expect(practicePool({ now: daysLater(5) })).not.toContain(6);
    expect(practicePool({ now: daysLater(5), includeToday: true })).toContain(6);
  });

  it('never offers a future daily, even with includeToday', () => {
    expect(practicePool({ now: launchMorning, includeToday: true })).not.toContain(2);
  });
});

describe('randomPracticePuzzleNumber', () => {
  const launchMorning = new Date(`${schedule.launch}T12:00:00-04:00`);

  it('does not repeat the puzzle it was asked to avoid', () => {
    const [first] = schedule.practice;
    for (let i = 0; i < 200; i++) expect(randomPracticePuzzleNumber({ exclude: first, now: launchMorning })).not.toBe(first);
  });

  it('prefers puzzles the player has not seen yet', () => {
    const [keep, ...rest] = schedule.practice;
    for (let i = 0; i < 200; i++) expect(randomPracticePuzzleNumber({ seen: rest, now: launchMorning })).toBe(keep);
  });

  it('starts over once everything has been seen', () => {
    const picked = randomPracticePuzzleNumber({ seen: schedule.practice, now: launchMorning });
    expect(schedule.practice).toContain(picked);
  });
});

describe('nextPuzzleTime (the next midnight US Eastern)', () => {
  const within1s = (t: number, iso: string) => {
    const want = new Date(iso).getTime();
    expect(t).toBeGreaterThanOrEqual(want);
    expect(t - want).toBeLessThanOrEqual(1000);
  };
  it('is the coming midnight in winter', () => {
    within1s(nextPuzzleTime(new Date('2026-12-17T23:00:00-05:00')), '2026-12-18T00:00:00-05:00');
  });
  it('is the coming midnight in summer', () => {
    within1s(nextPuzzleTime(new Date('2026-07-01T09:30:00-04:00')), '2026-07-02T00:00:00-04:00');
  });
  it('allows for the 23-hour day when the clocks go forward', () => {
    within1s(nextPuzzleTime(new Date('2026-03-08T00:30:00-05:00')), '2026-03-09T00:00:00-04:00');
  });
  it('allows for the 25-hour day when the clocks go back', () => {
    within1s(nextPuzzleTime(new Date('2026-11-01T00:30:00-04:00')), '2026-11-02T00:00:00-05:00');
  });
});
