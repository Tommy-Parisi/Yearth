// Canvas colours. A <canvas> can't read CSS variables, so the globe's colours live here as real values;
// keep them in step with the palette in src/app.css (forest green, copper, cream).
export const GLOBE_THEME = {
  /** the sea: deeper than the page green so the globe reads as a sphere sitting on it */
  ocean: '#1c2721',
  /** latitude/longitude lines */
  graticule: 'rgba(220, 215, 201, 0.09)',
  /** the thin outline around the whole sphere */
  rim: 'rgba(220, 215, 201, 0.4)',
  /** borders between countries, and the dashed undefined/disputed ones */
  border: '#3f4f44',
  /** lightening laid over the country under the pointer */
  hover: 'rgba(255, 255, 255, 0.32)',
} as const;
