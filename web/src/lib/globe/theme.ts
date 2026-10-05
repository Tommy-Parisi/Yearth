// Canvas colours. A <canvas> can't read CSS variables, so the globe's colours live here as real values;
// keep them in step with the palette in src/app.css (void navy, indigo, royal blue).
export const GLOBE_THEME = {
  /** the sea: royal blue, so the globe stands out as a lit sphere against the near-black void */
  ocean: '#162e93',
  /** latitude/longitude lines */
  graticule: 'rgba(232, 234, 248, 0.12)',
  /** the thin outline around the whole sphere */
  rim: 'rgba(154, 160, 255, 0.55)',
  /** borders between countries, and the dashed undefined/disputed ones */
  border: '#1a1953',
  /** lightening laid over the country under the pointer */
  hover: 'rgba(255, 255, 255, 0.32)',
} as const;
