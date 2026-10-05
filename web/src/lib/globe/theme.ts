// Canvas colours. A <canvas> can't read CSS variables, so the globe's colours live here as real values;
// keep them in step with the palette in src/app.css (void navy, indigo, royal blue).
export const GLOBE_THEME = {
  /** the sea: dark navy */
  ocean: '#0b1930',
  /** latitude/longitude lines */
  graticule: 'rgba(255, 255, 255, 0.08)',
  /** the thin outline around the whole sphere */
  rim: 'rgba(255, 255, 255, 0.25)',
  /** borders between countries, and the dashed undefined/disputed ones */
  border: '#5b5143',
  /** lightening laid over the country under the pointer */
  hover: 'rgba(255, 255, 255, 0.32)',
} as const;
