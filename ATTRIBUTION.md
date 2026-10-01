# Attribution

## Currently in use (M0 spike)

- **[world-atlas](https://github.com/topojson/world-atlas)** /
  **[Natural Earth](https://www.naturalearthdata.com/)** — present-day
  country borders, public domain. Used as a placeholder dataset
  (`web/public/globes/placeholder-present-day.topo.json`) to prove the globe
  renderer before the dated-borders pipeline exists. This is the raw,
  unsimplified 50m resolution file (756 KB) straight from the `world-atlas`
  package — the 110m resolution it ships by default was too coarse, visibly
  blocky on coastlines like the UK. Running it through `mapshaper -simplify`
  (any ratio, any method) corrupted the dissolved `land` polygon's winding
  near the North Pole — either a full-sphere fill or a self-intersecting
  wedge across the Arctic, depending on flags — so for this throwaway
  placeholder we kept the unsimplified file rather than chase it further.
  The real per-puzzle export (`pipeline/export.py`, M2+) targets the 300 KB
  budget from the spec with a single date's borders, not all 241 present-day
  countries, so it starts from a much smaller base and this problem may not
  recur; if it does, the fix is worth revisiting properly rather than
  reapplying these workarounds. Will be replaced by per-puzzle snapshots
  from the Yearth Atlas, and will remain in use as the present-day anchor
  the atlas builds backward from.

## Planned (from M2 onward)

- **[OpenHistoricalMap](https://www.openhistoricalmap.org/)** — dated
  country boundaries (CC0 elements only; see `pipeline/license_filter.py`
  once it exists).
- **[Wikidata](https://www.wikidata.org/)** — country names, renames,
  inception/dissolution dates (CC0).
- Public-domain globe and map scans (Library of Congress, Wikimedia
  Commons) — evidence for printed conventions, pre-1931 US works.
- Yearth's own traced boundary edits (CC0), contributed back to OHM.

Used for QA only, never redistributed: CShapes 2.0 and historical-basemaps
(see `pipeline/qa_compare.py` once it exists).
