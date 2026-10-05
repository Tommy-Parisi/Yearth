# Attribution

Yearth's globes are built only from public-domain or CC0 inputs, so nothing here restricts
ads or a paid tier. The in-game version of this page is `web/public/about.html`.

## Data

- **[OpenHistoricalMap](https://www.openhistoricalmap.org/)** — dated country boundaries
  (admin_level=2). Only elements under CC0 are used; `pipeline/license_filter.py` drops and logs
  anything with another `license=*` tag (none were dropped in the current pull).
- **[Wikidata](https://www.wikidata.org/)** — names, inception/dissolution dates, and which
  sovereign governed each dependency (CC0).
- **[Natural Earth](https://www.naturalearthdata.com/)** — coastlines and lakes (the land mask
  every country is clipped to), Antarctica, and the present-day outlines used where we fill gaps
  (public domain).
- **Yearth's own edits** — `data/overrides.yaml` and `data/undefined_borders.yaml`: date fixes,
  hand-built zones where OHM has no polygon (Germany's four occupation zones, 1945–49; the Italian
  Trust Territory of Somaliland, 1950–60; and similar), and the borders drawn dashed. Released as
  CC0, to be contributed back to OHM.

## Research (read, not copied)

Wikipedia articles were read to establish the status of undefined and disputed borders. The pages
used are linked from the `sources:` lists in `data/undefined_borders.yaml` and from comments in
`data/overrides.yaml`. No text was copied.

## Software

[Svelte](https://svelte.dev/), [d3-geo / d3-drag / d3-zoom](https://d3js.org/),
[TopoJSON](https://github.com/topojson/topojson), [mapshaper](https://github.com/mbloch/mapshaper)
(simplification), and the Python geo stack (shapely, geopandas, pyproj) in `pipeline/`.

## Typeface

The wordmark and headings use **[Cinzel](https://github.com/NDISCOVER/Cinzel)** by the Cinzel Project Authors,
under the SIL Open Font License 1.1 (self-hosted; the licence is at `web/public/fonts/OFL-Cinzel.txt`).

## QA only, never redistributed

CShapes 2.0 (CC BY-NC) and historical-basemaps (GPL-3.0) are used for local comparison only and
never copied into the repo or the build (`pipeline/qa_compare.py`, not yet written).
