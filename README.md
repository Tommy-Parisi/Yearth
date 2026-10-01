# Yearth

A daily browser game: spin a globe drawn as it would have been printed on a
secret date, and guess the year from its borders and names in six tries.

Full design — gameplay, data model, build pipeline, milestones — is in the
repo spec (not yet committed here as a doc; ask for it if you need the
rationale behind a decision).

## Status: M0 spike

The dated-borders data pipeline (`pipeline/`) doesn't exist yet. What's here
is the globe renderer, proven against a present-day placeholder dataset
(`world-atlas`'s 110m countries, via Natural Earth) so the interaction and
look are validated before the data work starts.

```
cd web
npm install
npm run dev
```

Drag to spin, scroll/pinch to zoom.

## Repo layout

- `data/` — the Yearth Atlas: dated border polygons, names, printed
  conventions, breakpoints. Empty until M2.
- `pipeline/` — Python: fetch, merge, build breakpoints, schedule puzzles,
  export TopoJSON. Not started.
- `web/` — Vite + TypeScript + Svelte app. `src/lib/globe/Globe.svelte` is
  the orthographic canvas renderer (d3-geo + d3-drag + d3-zoom).

## Milestones

See the spec for the full list (M0–M6). Next up after this spike: M1, an
`audit.py` that reports CC0 OpenHistoricalMap border coverage by decade,
which decides the launch year range.
