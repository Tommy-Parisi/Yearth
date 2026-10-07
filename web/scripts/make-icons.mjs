// Draws Yearth's icons from real geography: Natural Earth land (the world-atlas package),
// orthographic projection, centered on Europe/Africa. Run: node scripts/make-icons.mjs
// It writes public/favicon.svg (transparent, tiny) and scratch SVGs the PNG icons are made from.
import { readFileSync, writeFileSync } from 'node:fs';
import { geoOrthographic, geoPath, geoGraticule10 } from 'd3-geo';
import { feature } from 'topojson-client';

const OUT = process.argv[2] ?? '.';
const CENTER = [18, 24]; // lon, lat: Africa, Europe and Arabia face-on, the Americas and Asia on the limbs

function land(file) {
  const topo = JSON.parse(readFileSync(`node_modules/world-atlas/${file}`, 'utf8'));
  return feature(topo, topo.objects.land);
}

/** SVG for a globe of radius r centered at (cx, cy). `detail` picks the land resolution. */
function globe({ cx, cy, r, detail, graticule, id, digits = 1 }) {
  const projection = geoOrthographic().rotate([-CENTER[0], -CENTER[1]]).translate([cx, cy]).scale(r).clipAngle(90).precision(0.2);
  const path = geoPath(projection).digits(digits);
  const landPath = path(land(detail === 'fine' ? 'land-50m.json' : 'land-110m.json'));
  const grat = graticule ? path(geoGraticule10()) : '';
  return `
  <defs>
    <radialGradient id="ocean${id}" cx="36%" cy="30%" r="85%">
      <stop offset="0" stop-color="#4d66e0"/><stop offset=".55" stop-color="#162e93"/><stop offset="1" stop-color="#0a1450"/>
    </radialGradient>
    <radialGradient id="shade${id}" cx="38%" cy="32%" r="75%">
      <stop offset=".55" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".45"/>
    </radialGradient>
    <radialGradient id="glow${id}" cx="50%" cy="50%" r="50%">
      <stop offset=".9" stop-color="#9aa0ff" stop-opacity=".0"/><stop offset="1" stop-color="#9aa0ff" stop-opacity=".42"/>
    </radialGradient>
    <clipPath id="clip${id}"><circle cx="${cx}" cy="${cy}" r="${r}"/></clipPath>
  </defs>
  <circle cx="${cx}" cy="${cy}" r="${r * 1.06}" fill="url(#glow${id})"/>
  <circle cx="${cx}" cy="${cy}" r="${r}" fill="url(#ocean${id})"/>
  <g clip-path="url(#clip${id})">
    ${graticule ? `<path d="${grat}" fill="none" stroke="#fff" stroke-opacity=".13" stroke-width="${(r / 150).toFixed(2)}"/>` : ''}
    <path d="${landPath}" fill="#e8eaf8" stroke="#1a1953" stroke-width="${(r / 200).toFixed(2)}" stroke-linejoin="round"/>
    <circle cx="${cx}" cy="${cy}" r="${r}" fill="url(#shade${id})"/>
    <ellipse cx="${cx - r * 0.34}" cy="${cy - r * 0.42}" rx="${r * 0.3}" ry="${r * 0.16}" fill="#fff" fill-opacity=".10" transform="rotate(-28 ${cx - r * 0.34} ${cy - r * 0.42})"/>
  </g>
  <circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="#9aa0ff" stroke-opacity=".95" stroke-width="${(r / 60).toFixed(2)}"/>`;
}

// favicon: just the globe, transparent corners, coarse land (keeps the file tiny)
writeFileSync(
  `${OUT}/favicon.svg`,
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">${globe({ cx: 32, cy: 32, r: 29, detail: 'coarse', graticule: false, id: 'f', digits: 0 })}\n</svg>\n`,
);

// app icon / share image source: rounded-square tile, fine land and a graticule
writeFileSync(
  `${OUT}/icon.svg`,
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><rect width="512" height="512" rx="104" fill="#1a1953"/>${globe({ cx: 256, cy: 256, r: 196, detail: 'fine', graticule: true, id: 'i' })}\n</svg>\n`,
);

// the globe alone, no tile and fine land: for the share image, where it sits straight on the page color
writeFileSync(
  `${OUT}/globe.svg`,
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">${globe({ cx: 256, cy: 256, r: 214, detail: 'fine', graticule: true, id: 'g' })}\n</svg>\n`,
);
