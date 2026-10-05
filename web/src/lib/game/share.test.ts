import { describe, expect, it } from 'vitest';
import { shareMessage, shareText } from './share';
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

describe('shareMessage', () => {
  it('ends with the site link on its own line', () => {
    const guesses: Guess[] = [{ year: 1977, band: 'hit', direction: null }];
    expect(shareMessage(1, guesses, false, 'https://yearth.fun')).toBe('Yearth #1 1/6\n🟩🎉\nhttps://yearth.fun');
  });
});
