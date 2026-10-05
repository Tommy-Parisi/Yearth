// Signature colours of the colonial powers, as on printed globes (British pink, French blue...).
// Keep in step with data/powers.yaml (a pipeline test checks that the colours match).
export const POWER_COLORS: Record<string, string> = {
  british: '#e08fa0',
  french: '#6c9bde',
  portuguese: '#6fbf7f',
  spanish: '#c9805a',
  italian: '#b9c76f',
  belgian: '#e2c94d',
  dutch: '#e8944a',
  german: '#8f98a3',
  danish: '#9fb2d8',
  japanese: '#e06f6f',
  american: '#7fb7a3',
  soviet: '#c0625e',
};

/** How far a dependency is pulled toward its sovereign's colour (the rest is its own base colour). */
export const DEPENDENCY_PULL = 0.8;

function parse(hex: string): [number, number, number] {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

/** Blends `toward` into `base`: amount 0 is all `base`, 1 is all `toward`. Both are #rrggbb. */
export function mixColors(base: string, toward: string, amount: number): string {
  const a = parse(base);
  const b = parse(toward);
  const out = a.map((c, i) => Math.round(c + (b[i] - c) * amount));
  return `#${out.map((c) => c.toString(16).padStart(2, '0')).join('')}`;
}

/**
 * The fill for a country. Mother countries of a listed power take its colour outright; their
 * dependencies are tinted mostly toward it, keeping a little of their own colour so neighbouring
 * colonies of one power still read as separate places. Everyone else keeps their base colour.
 */
export function countryColor(base: string, tint?: string, isDependency?: boolean): string {
  const power = tint ? POWER_COLORS[tint] : undefined;
  if (!power) return base;
  return isDependency ? mixColors(base, power, DEPENDENCY_PULL) : power;
}
