// Fails (exit 1) if any feature in a globe TopoJSON has a spherical area over a
// hemisphere. d3 reads a ring with the wrong winding as "everything EXCEPT this
// shape", so a single flipped sliver paints the whole ocean. Called by
// pipeline/export.py after mapshaper; usage: node scripts/validate-globe.mjs <file>
import { readFileSync } from 'node:fs';
import { geoArea } from 'd3-geo';
import { feature } from 'topojson-client';

const topology = JSON.parse(readFileSync(process.argv[2], 'utf8'));
const { features } = feature(topology, topology.objects.countries);
const bad = features
  .map((f) => ({ name: f.properties?.name ?? '(unnamed)', share: geoArea(f) / (4 * Math.PI) }))
  .filter((f) => f.share > 0.5);
const unnamed = features.filter((f) => !f.properties?.name);

if (bad.length || unnamed.length) {
  for (const f of bad) console.error(`inverted winding: "${f.name}" covers ${(f.share * 100).toFixed(0)}% of the sphere`);
  if (unnamed.length) console.error(`${unnamed.length} feature(s) have no name`);
  process.exit(1);
}
