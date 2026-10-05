import { describe, expect, it } from 'vitest';
import { countryColor, mixColors, POWER_COLORS } from './powers';

describe('mixColors', () => {
  it('returns the base at 0 and the target at 1', () => {
    expect(mixColors('#000000', '#ffffff', 0)).toBe('#000000');
    expect(mixColors('#000000', '#ffffff', 1)).toBe('#ffffff');
    expect(mixColors('#000000', '#ffffff', 0.5)).toBe('#808080');
  });
});

describe('countryColor', () => {
  const base = '#9fba8c';
  it('leaves untinted countries alone', () => {
    expect(countryColor(base)).toBe(base);
    expect(countryColor(base, 'not-a-power')).toBe(base);
  });
  it("paints a mother country in its power's colour", () => {
    expect(countryColor(base, 'british', false)).toBe(POWER_COLORS.british);
  });
  it("tints a dependency toward, but not all the way to, its sovereign's colour", () => {
    const dep = countryColor(base, 'french', true);
    expect(dep).not.toBe(base);
    expect(dep).not.toBe(POWER_COLORS.french);
  });
});
