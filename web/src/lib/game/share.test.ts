import { describe, expect, it } from 'vitest';
import { challengeLine, shareBody, shareMessage, shareText } from './share';
import type { Guess } from './types';

describe('shareText', () => {
  it('keeps repeated guesses as their own lines', () => {
    const g: Guess = { year: 1900, band: 'cold', direction: 'later' };
    expect(shareText(1, [g, g], false)).toBe('Yearth #1 X/6\n🟥⬆️\n🟥⬆️');
  });

  it('stacks one line per guess: colored block, then arrow (or 🎉 on a hit)', () => {
    const guesses: Guess[] = [
      { year: 1960, band: 'cold', direction: 'later' },
      { year: 1984, band: 'hot', direction: 'earlier' },
      { year: 1977, band: 'hit', direction: null },
    ];
    expect(shareText(142, guesses, false)).toBe('Yearth #142 3/6\n🟥⬆️\n🟨⬇️\n🟩🎉');
  });

  it('never contains a year, so it cannot hint at the answer to someone who has not played', () => {
    const guesses: Guess[] = [
      { year: 1960, band: 'cold', direction: 'later' },
      { year: 1977, band: 'hit', direction: null },
    ];
    const text = shareText(142, guesses, true);
    expect(text).not.toMatch(/\b(1[89]|20)\d\d\b/); // no 18xx / 19xx / 20xx anywhere
  });

  it('shows X/6 on a loss', () => {
    const guesses: Guess[] = Array.from({ length: 6 }, (): Guess => ({ year: 1900, band: 'cold', direction: 'later' }));
    expect(shareText(1, guesses, false)).toMatch(/^Yearth #1 X\/6\n/);
  });

  it('adds no tag for standard play', () => {
    const guesses: Guess[] = [{ year: 1977, band: 'hit', direction: null }];
    expect(shareText(1, guesses, false)).not.toMatch(/Standard|No labels|★/);
  });

  it('marks Blank mode with a star', () => {
    const guesses: Guess[] = [{ year: 1977, band: 'hit', direction: null }];
    expect(shareText(1, guesses, true)).toContain('1/6 ★ (No labels)');
  });
});

describe('streak in the result line', () => {
  const win: Guess[] = [{ year: 1977, band: 'hit', direction: null }];
  it('shows a streak of two or more after the score', () => {
    expect(shareText(35, win, false, 4)).toBe('Yearth #35 1/6 🔥4\n🟩🎉');
  });
  it('leaves out a streak of one day, or none', () => {
    expect(shareText(35, win, false, 1)).toBe('Yearth #35 1/6\n🟩🎉');
    expect(shareText(35, win, false, 0)).toBe('Yearth #35 1/6\n🟩🎉');
  });
  it('never shows a streak on a loss', () => {
    const loss: Guess[] = Array.from({ length: 6 }, (): Guess => ({ year: 1900, band: 'cold', direction: 'later' }));
    expect(shareText(35, loss, false, 4)).toMatch(/^Yearth #35 X\/6\n/);
  });
  it('sits before the blank-mode star', () => {
    expect(shareText(35, win, true, 3)).toContain('1/6 🔥3 ★ (No labels)');
  });
});

describe('challengeLine', () => {
  it('invites a friend to beat a win, and says the daily globe is shared', () => {
    expect(challengeLine(true)).toBe('Same globe for everyone. Can you beat me?');
  });
  it('does not claim a practice globe is shared', () => {
    expect(challengeLine(true, true)).toBe('Can you beat me?');
  });
  it('is a dare after a loss', () => {
    expect(challengeLine(false)).toBe('This globe beat me. Think you can name the year?');
  });
});

describe('shareMessage', () => {
  const guesses: Guess[] = [
    { year: 1960, band: 'hot', direction: 'later' },
    { year: 1962, band: 'warm', direction: 'earlier' },
    { year: 1977, band: 'hit', direction: null },
  ];
  it('is the result, the challenge line, then the bare site link', () => {
    expect(shareMessage(35, guesses, false, { streak: 4 }, 'yearth.fun')).toBe(
      'Yearth #35 3/6 🔥4\n🟨⬆️\n🟧⬇️\n🟩🎉\nSame globe for everyone. Can you beat me?\nyearth.fun',
    );
  });
  it('drops the streak for a practice globe', () => {
    expect(shareMessage(3, guesses, false, { streak: 4, practice: true }, 'yearth.fun')).toBe(
      'Yearth #3 3/6\n🟨⬆️\n🟧⬇️\n🟩🎉\nCan you beat me?\nyearth.fun',
    );
  });
  it('shareBody leaves the link off, for the share sheet that attaches it separately', () => {
    expect(shareBody(35, guesses, false)).not.toMatch(/yearth\.fun/);
  });
});
