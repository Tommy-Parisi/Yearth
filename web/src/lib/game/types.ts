export type Band = 'hit' | 'hot' | 'warm' | 'cold';
export type Direction = 'earlier' | 'later' | null; // null on a hit

export interface Tell {
  date: string;
  text: string;
  entity: string;
}

export interface Window {
  from: string | null;
  to: string | null;
}

export interface Puzzle {
  n: number;
  /** identifies this exact puzzle (its globe's opaque filename); saved progress is only restored against the same key */
  key: string;
  render_date: string;
  window: Window;
  tells: Tell[];
  globe: string;
  /** GeoJSON lines for undefined/disputed borders, drawn dashed */
  undefined_borders?: string;
}

export interface Guess {
  year: number;
  band: Band;
  direction: Direction;
}

export type GameStatus = 'playing' | 'won' | 'lost';

export interface GameState {
  puzzleNumber: number;
  guesses: Guess[];
  status: GameStatus;
  blankMode: boolean;
}
