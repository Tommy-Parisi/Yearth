import { MAX_GUESSES, isWin } from './logic';
import type { Band, Direction, Guess } from './types';

const BAND_EMOJI: Record<Band, string> = { hit: '🟩', hot: '🟨', warm: '🟧', cold: '🟥' };
// direction='later' means the true answer is later than the guess, i.e. aim
// higher next time; 'earlier' means aim lower.
export const BAND_BLOCK = BAND_EMOJI;
export const HIT_MARK = '🎉'; // where an arrow would go: the answer was right
export const DIRECTION_ARROW: Record<Exclude<Direction, null>, string> = { later: '⬆️', earlier: '⬇️' };

/** A streak is only worth showing once it is more than a single day. */
export const MIN_SHARED_STREAK = 2;

export function shareText(puzzleNumber: number, guesses: Guess[], blankMode: boolean, streak = 0): string {
  const won = guesses.length > 0 && isWin(guesses[guesses.length - 1]);
  const result = won ? `${guesses.length}/${MAX_GUESSES}${streak >= MIN_SHARED_STREAK ? ` 🔥${streak}` : ''}` : `X/${MAX_GUESSES}`;
  const star = blankMode ? ' ★' : '';
  const tag = blankMode ? ' (No labels)' : ''; // standard play gets no tag
  // One stacked line per guess: colored block, then arrow (or 🎉 on a hit). Never the year itself:
  // the years someone guessed would hint at the answer to a friend who hasn't played yet.
  const rows = guesses.map((g) => `${BAND_EMOJI[g.band]}${g.direction ? DIRECTION_ARROW[g.direction] : HIT_MARK}`);
  return [`Yearth #${puzzleNumber} ${result}${star}${tag}`, ...rows].join('\n');
}

export const SITE_URL = ((import.meta.env.VITE_SITE_URL as string | undefined) || 'https://yearth.fun').replace(/\/$/, '');
/** The link as it is written at the bottom of a copied result: no scheme, so the result stays short. */
const SITE_LABEL = SITE_URL.replace(/^https?:\/\//, '');

/** The line that turns a result into an invitation. A practice globe is not everyone's globe, so it makes no such claim. */
export function challengeLine(won: boolean, practice = false): string {
  if (!won) return 'This globe beat me. Think you can name the year?';
  return practice ? 'Can you beat me?' : 'Same globe for everyone. Can you beat me?';
}

export interface ShareOptions {
  /** the player's current daily streak (daily wins only) */
  streak?: number;
  practice?: boolean;
}

/** The result and the challenge line, without the link: what goes in the share sheet's text field, which carries the link separately. */
export function shareBody(puzzleNumber: number, guesses: Guess[], blankMode: boolean, { streak = 0, practice = false }: ShareOptions = {}): string {
  const won = guesses.length > 0 && isWin(guesses[guesses.length - 1]);
  return `${shareText(puzzleNumber, guesses, blankMode, practice ? 0 : streak)}\n${challengeLine(won, practice)}`;
}

/** What the Share button copies: the result, the challenge line, then the link, so whoever gets it can play. */
export function shareMessage(puzzleNumber: number, guesses: Guess[], blankMode: boolean, options: ShareOptions = {}, label: string = SITE_LABEL): string {
  return `${shareBody(puzzleNumber, guesses, blankMode, options)}\n${label}`;
}
