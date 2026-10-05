import { describe, expect, it } from 'vitest';
import { adsAreOn } from './consent';

describe('adsAreOn', () => {
  it('is off in production until an ad network is configured', () => {
    expect(adsAreOn({})).toBe(false);
    expect(adsAreOn({ VITE_ADSENSE_CLIENT: '' })).toBe(false);
  });
  it('turns on once an ad network is configured', () => {
    expect(adsAreOn({ VITE_ADSENSE_CLIENT: 'ca-pub-1234567890' })).toBe(true);
  });
  it('is always on in the dev server so the slots stay testable', () => {
    expect(adsAreOn({ DEV: true })).toBe(true);
  });
});
