# Yearth

A daily browser game: spin a globe drawn as it would have been printed on a
secret date, and guess the year from its borders and names in six tries.

Full design — gameplay, data model, build pipeline, milestones — is in
[SPEC.md](SPEC.md).

## Status: live at [yearth.fun](https://yearth.fun)

A daily game: Daily and Practice modes, six guesses with hot/warm/cold bands, local stats, share text, Blank
mode, win celebration. 203 daily puzzles (launched 5 Oct 2026) and 15 practice puzzles, 1926-2018, with the
Practice pool growing as dailies finish. Not built yet: the reveal-screen time scrubber, sovereign-tint
coverage for every colony, puzzles before 1920, and real ads (the consent banner and ad slots switch on
automatically once `VITE_ADSENSE_CLIENT` is set).

```
cd web
npm install
npm run dev      # or: npm run build && npm run preview
```

Drag to spin (it coasts), scroll/pinch to zoom, arrow keys and +/- work too.

## Configuration

Copy `web/.env.example` to `web/.env.production` before building. The one setting a launch needs
is `VITE_FEEDBACK_URL` (where feedback reports go); the ad and stats settings can wait.

## Deploying (GitHub Pages)

`.github/workflows/deploy.yml` builds `web/` and publishes it on every push to `main`. One-time setup:

1. Repo **Settings -> Pages -> Source: GitHub Actions**.
2. **Custom domain: `yearth.fun`**, then tick *Enforce HTTPS* once the certificate is issued.
3. At your DNS provider, point the apex domain at GitHub: four `A` records for `yearth.fun` to
   `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153`, and a `CNAME` for `www`
   to `<your-github-username>.github.io`.

The game's data is the finished globes and puzzle files in `web/public`, committed to the repo. The raw
data (`data/atlas`, `data/raw`, ~10 GB) is git-ignored and never leaves your machine; new puzzles are
built locally with the pipeline and committed. Note: Pages from a *private* repo needs a paid GitHub
plan, and the published site is public either way.

## Pipeline

Building the puzzle set, in order (the first two are slow and only need re-running after the data changes):

```
python pipeline/gaps.py --events 1946 2020      # optional: scan the whole timeline for holes in the data
python pipeline/precheck.py [--all]             # measure uncovered land on every candidate render date
python pipeline/schedule.py --launch 2026-10-12 --export   # plan 15 practice + as many dailies as fit, build every globe
python pipeline/validate_puzzles.py             # check the finished set before committing it
```

`precheck.py` is what keeps holey globes out: a date whose globe would leave more than 1 sq deg of land
uncovered is never scheduled. The schedule is deterministic from its seed and the data, so any day's
puzzle can be regenerated exactly. One date by hand: `python pipeline/export.py 1977-06-01 --n 1`.

Unit tests (no raw data needed):

```
python -m unittest pipeline.tests.test_window pipeline.tests.test_land pipeline.tests.test_undefined \
  pipeline.tests.test_seal pipeline.tests.test_export pipeline.tests.test_schedule \
  pipeline.tests.test_powers pipeline.tests.test_suggest_fixes
```

Hand fixes to the data live in `data/overrides.yaml` and `data/undefined_borders.yaml`;
`pipeline/suggest_fixes.py` proposes the routine ones from a gap scan. Puzzle files carry their answer
sealed (`pipeline/seal.py` / `web/src/lib/game/seal.ts`) and globe filenames are opaque hashes, so
neither spells out the date.

## Brand artwork

Colours live in `web/src/app.css` (forest green `#2c3930`, panel green `#3f4f44`, copper `#a27b5c`, cream `#dcd7c9`) and,
for the globe canvas, `web/src/lib/globe/theme.ts`. The icons are drawn from real geography:
`cd web && node scripts/make-icons.mjs <dir>` writes the globe SVGs, `rsvg-convert` makes the PNGs, and
`python scripts/make-og-image.py <dir>/globe.svg` builds the share image (needs `pip install fonttools brotli`).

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
