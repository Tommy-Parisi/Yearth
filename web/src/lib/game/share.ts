import { MAX_GUESSES, isWin } from './logic';
import type { Band, Direction, Guess } from './types';

const BAND_EMOJI: Record<Band, string> = { hit: '🟩', hot: '🟨', warm: '🟧', cold: '🟥' };
// direction='later' means the true answer is later than the guess, i.e. aim
// higher next time; 'earlier' means aim lower.
export const BAND_BLOCK = BAND_EMOJI;
export const HIT_MARK = '🎉'; // where an arrow would go: the answer was right
export const DIRECTION_ARROW: Record<Exclude<Direction, null>, string> = { later: '⬆️', earlier: '⬇️' };

export function shareText(puzzleNumber: number, guesses: Guess[], blankMode: boolean): string {
  const won = guesses.length > 0 && isWin(guesses[guesses.length - 1]);
  const result = won ? `${guesses.length}/${MAX_GUESSES}` : `X/${MAX_GUESSES}`;
  const star = blankMode ? ' ★' : '';
  const tag = blankMode ? ' (No labels)' : ''; // standard play gets no tag
  // One stacked line per guess: colored block, then arrow (or 🎉 on a hit). Never the year itself:
  // the years someone guessed would hint at the answer to a friend who hasn't played yet.
  const rows = guesses.map((g) => `${BAND_EMOJI[g.band]}${g.direction ? DIRECTION_ARROW[g.direction] : HIT_MARK}`);
  return [`Yearth #${puzzleNumber} ${result}${star}${tag}`, ...rows].join('\n');
}

export const SITE_URL = ((import.meta.env.VITE_SITE_URL as string | undefined) || 'https://yearth.fun').replace(/\/$/, '');

/** What the Share button copies or hands to the share sheet: the result, then the link, so whoever gets it can play. */
export function shareMessage(puzzleNumber: number, guesses: Guess[], blankMode: boolean, url: string = SITE_URL): string {
  return `${shareText(puzzleNumber, guesses, blankMode)}\n${url}`;
}
