# Yearth — Repo Spec

Sep 30, 2026 · @Tommy

## Overview

Yearth is a daily browser game: you get a spinnable globe drawn as it would have been printed on a secret date, and you have six guesses to name the year. It turns the collector's hobby of dating globes from their borders and names into a Wordle-style puzzle.

The core loop is short. Spin and zoom the globe, spot the tells (a USSR, a Zaire, a British Gold Coast, one Germany or two), guess a year, get earlier/later feedback, repeat. After the game, a reveal explains exactly which features pinned the date.

What makes it different from Date The Map (an Android app using scanned David Rumsey maps) and photo games like TimeGuessr: every globe is rendered from a dated borders dataset, so each puzzle has a provable answer window and a machine-generated list of tells. Clean, uniform rendering means borders and names are the only clues, which is exactly the skill globe collectors use.

## Gameplay and scoring

The answer is a window, not a single year: the span during which that exact set of borders and names existed. Any guess inside the window wins, which mirrors real globe dating and avoids "right era, wrong year" frustration.

### Rules

- One puzzle per day, identical for everyone, rolling over at midnight US Eastern (EST in winter, EDT in summer). Puzzle number = days since launch.
- Six guesses. Year range 1800 to the present (launch range set by the data audit), entered by slider or typed.
- Each miss returns a direction (earlier/later) and a distance band to the nearest edge of the window. The bands are never spelled out to the player (no "within 5 years"); the colors are only described as getting closer: far, closer, close, correct.
- The window shown at the end, e.g. "Correct: any year 1975–1979".

| Band | Distance from window | Share emoji |
|------|----------------------|-------------|
| Hit  | inside                | 🟩 |
| Hot  | 1–10 years            | 🟨 |
| Warm | 11–30 years           | 🟧 |
| Cold | 31+ years             | 🟥 |

### Hints

None. Earlier drafts switched names on after miss 3 in Blank mode and pulsed a tell region after miss 5; both were dropped (2026-10-04). Blank mode stays borders-only for the whole game.

### Modes

- **Standard**: borders plus period-correct country names, as on a real globe.
- **Blank (hard)**: borders only. Chosen before the first guess; marked with a ★ in the share text.
- **Practice**: unlimited random dates, no streak.

### Reveal screen

- The window, plus the two events that bound it ("after Mozambique's independence, 1975; before Zimbabwe, 1980").
- A time scrubber to watch the globe change across nearby years.
- Each tell links to its Wikipedia article.

### Share text

```
Yearth #142 3/6
🟥⬆️ 🟨⬇️ 🟩
```

Stats stay in the browser: played, win %, current and max streak, guess distribution. No accounts in v1.

## Data sources

We build our own dataset, the Yearth Atlas, from public-domain inputs only, so ads and any paid tier are allowed with no permission needed. OpenHistoricalMap is the backbone, and the boundaries we draw ourselves go into it so the community can help close gaps.

| Source | License | What we take | Coverage |
|---|---|---|---|
| OpenHistoricalMap | CC0, except elements tagged with another `license=*` | Dated country boundaries (admin_level=2) with start_date/end_date | Global but uneven; must be audited per decade |
| Wikidata | CC0 | Country names, renames, inception and dissolution dates, sovereign of each dependency | Very good for 1800–present |
| Natural Earth | Public domain | Coastlines, land, modern borders as the present-day anchor | Present day |
| Public-domain globe and map scans (Library of Congress, Wikimedia Commons) | Public domain (pre-1931 US works) | Evidence for how globes actually printed borders, names and disputes; traced where OHM has nothing | Strongest for 1800–1930 |
| Yearth edits | CC0, pushed to OHM | Boundaries we draw to fill gaps | Wherever the audit finds holes |

OHM's copyright page says its data may be used for any purpose without restriction, apart from a minority of elements with their own open license. The pipeline keeps only CC0 elements and logs anything else it drops. OHM's own coastlines came from OpenStreetMap under CC BY-SA, which is why coastlines come from Natural Earth instead.

Used for QA only, never copied: CShapes 2.0 (CC BY-NC, bars ads) and historical-basemaps (GPL-3.0, which would force the whole derived dataset to stay GPL, and only has ~50 snapshot years so it can't produce windows). A QA script diffs our snapshots against them and flags big disagreements for human review.

I'm not a lawyer; it's worth a quick legal check on the QA-comparison use before launch.

## Data model

Four inputs feed every puzzle: dated border polygons, a dated names table, a printed-conventions layer, and a breakpoint list derived from all three.

**Borders (`data/atlas/`).** One GeoJSON feature per entity per period, built from OHM plus our own traced edits, with `entity_id`, `sovereign_id` (for colonies), `valid_from`, `valid_to`, and `source` on every feature. Including dependencies matters: "French West Africa" vs. ten independent states is a classic globe tell. Target range is 1800 to today; the audit decides launch range.

**Printed conventions (`data/conventions.yaml`).** Globes don't show the world as it legally was; they show what map publishers agreed to print. For each disputed or ambiguous area we record how most globes of that period drew it, with dated intervals and at least three cited printed examples per interval. The renderer applies these over the raw borders, so the puzzle shows the globe a collector would actually hold.

```yaml
- area: kashmir
  intervals:
    - from: 1947-10-26
      to: null
      depict: dashed_line        # disputed boundary, as most globes print it
      label: "Jammu and Kashmir (disputed)"
      evidence: [loc-1955-globe, wikimedia-1972-replogle, loc-1988-rand]
- area: africa-interior
  intervals:
    - from: 1800-01-01
      to: 1890-01-01
      depict: unexplored         # blank interior, coastal claims only
```

Pre-1886 conventions include blank "unexplored" interiors, coast-only colonial claims, and features like the Mountains of Kong. They're tells in their own right.

**Present-day anchor.** Natural Earth supplies today's borders; the atlas only stores what changed going backward from there.

**Names table (`data/names.csv`).** Renames without border changes are some of the best tells (Ceylon → Sri Lanka 1972, Burma → Myanmar 1989, Zaire 1971–1997, Swaziland → Eswatini 2018). They're pulled from Wikidata, then hand-checked against period globes, since globes used English exonyms (Persia, Siam, Abyssinia, Formosa) that Wikidata may label differently:

| Column | Example |
|---|---|
| entity_id (Wikidata QID) | Q854 |
| name | Ceylon |
| valid_from | 1948-02-04 |
| valid_to | 1972-05-22 |
| source_url | Wikipedia link |

**Breakpoints (`build/breakpoints.json`).** Every polygon start/end and every rename becomes a dated breakpoint with a significance score (area changed, whether a label changed, whether a new entity appears). Breakpoints below a visibility threshold are dropped; otherwise tiny boundary tweaks would shrink windows to weeks nobody could spot.

**Puzzle (`puzzles/2026-10-15.json`):**

```json
{
  "n": 142,
  "render_date": "1977-06-01",
  "window": { "from": "1975-06-25", "to": "1980-04-18" },
  "tells": [
    { "date": "1975-06-25", "text": "Mozambique independent", "entity": 541 },
    { "date": "1980-04-18", "text": "Rhodesia becomes Zimbabwe", "entity": 552 }
  ],
  "globe": "globes/1977-06-01.topo.json"
}
```

Dependencies are tinted toward their sovereign's color (British pink, French blue), the way printed globes were. That color is itself a tell, and it's computed from each feature's `sovereign_id`.

## Tech stack and architecture

Ship it as a fully static site: a Python pipeline precomputes every puzzle and globe file, and the browser does the rest. No server, no database, near-zero hosting cost.

| Layer | Choice | Why |
|---|---|---|
| Data pipeline | Python 3.12, geopandas, shapely, pandas | Reads OHM extracts (osmium), Wikidata SPARQL results and Natural Earth; date filtering is one line |
| Simplification | mapshaper (npm CLI) | Best-in-class topology-preserving simplify; outputs TopoJSON |
| Frontend | Vite + TypeScript + Svelte | Small bundle, simple state for a single-screen game |
| Globe rendering | d3-geo orthographic projection on canvas | Crisp borders and labels, print-globe look, ~30 KB; WebGL is overkill |
| Interaction | d3-drag + d3-zoom with inertial spin | Feels like turning a real globe |
| Storage | localStorage | Stats, streaks, today's guesses |
| Hosting | Cloudflare Pages (or GitHub Pages) | Free, global CDN, deploy on push |
| CI | GitHub Actions | Runs tests, rebuilds puzzles, deploys |

Target payload per day: under 300 KB of TopoJSON for the globe, plus the app bundle cached after first visit.

**Ads.** One display network (AdSense to start) behind Google's certified consent message (EU/UK and US-state opt-outs). Ads sit below the guess bar and on the reveal screen, never over the globe, and load after the puzzle renders so they don't slow the first spin. The `lib/ads/` component keeps the network swappable.

The client loads the puzzle for today's Eastern date, renders its globe, and checks guesses locally. Answers are visible to anyone who opens dev tools; Wordle accepted the same trade, and the window is lightly encoded so it isn't readable at a glance.

Later, optional: a Cloudflare Worker + KV for global stats ("38% solved in 3").

## Repo layout

One repo, two halves: `pipeline/` turns raw data into static files, `web/` plays them.

```
yearth/
├── data/
│   ├── raw/                 # OHM extract, Wikidata dump, Natural Earth (gitignored, fetched)
│   ├── atlas/               # our CC0 border edits, one GeoJSON per entity-period
│   ├── names.csv            # renames + period exonyms, Wikidata QIDs, sources
│   ├── conventions.yaml     # how printed globes showed disputes, unexplored areas
│   ├── evidence/            # index of public-domain globe/map scans cited above
│   └── overrides.yaml       # hand fixes: hide/merge entities, label positions
├── pipeline/
│   ├── fetch.py             # pulls + pins OHM, Wikidata, Natural Earth
│   ├── license_filter.py    # keeps CC0 OHM elements, logs the rest
│   ├── snapshot.py          # borders + names + conventions as of a date
│   ├── audit.py             # coverage % by decade -> launch range
│   ├── qa_compare.py        # diffs vs CShapes/historical-basemaps (local only)
│   ├── breakpoints.py       # builds + scores the breakpoint list
│   ├── window.py            # date -> [from, to) window + bounding tells
│   ├── schedule.py          # picks render dates for the next N days
│   ├── export.py            # simplify via mapshaper, write TopoJSON + puzzle JSON
│   ├── ohm_upload.md        # how atlas edits get contributed back to OHM
│   └── tests/               # known windows (e.g. 1977 -> 1975..1980)
├── web/
│   ├── src/
│   │   ├── lib/globe/       # d3-geo renderer, drag/zoom, labels, tints, dashed disputes
│   │   ├── lib/game/        # guess logic, bands, share text
│   │   ├── lib/stats/       # localStorage streaks + distribution
│   │   ├── lib/ads/         # ad slot component
│   │   ├── routes/          # daily, practice, about
│   │   └── App.svelte
│   ├── public/
│   │   ├── puzzles/         # generated: YYYY-MM-DD.json
│   │   └── globes/          # generated: YYYY-MM-DD.topo.json
│   └── vite.config.ts
├── .github/workflows/
│   ├── ci.yml               # pipeline tests + web build on PR
│   └── deploy.yml           # weekly: extend schedule, rebuild, deploy
├── ATTRIBUTION.md           # OHM, Wikidata, Natural Earth credits
└── README.md
```

`qa_compare.py` reads the NC/GPL datasets from a local path and never writes them into the repo or build output.

## Build pipeline and puzzle generation

The pipeline is a straight run from raw data to dated files, rerun weekly by CI to keep about 60 days of puzzles queued.

1. **Fetch.** Pull the latest OHM planet extract (country boundaries only, CC0 elements only), Wikidata country items via SPARQL, and Natural Earth. Pin each by date and checksum.
2. **Merge.** Layer our atlas edits over OHM, join names by entity and date, then apply printed conventions.
3. **Breakpoints.** Collect every start/end/rename date, score significance, drop invisible ones.
4. **Schedule.** Pick render dates for upcoming days with these constraints:
   - Only dates in decades that passed the coverage audit; weighted toward the 1800s–1900s, where antique globes are most collected.
   - Windows between 1 and 15 years wide (very short is unfair, very long is trivial).
   - No two puzzles within 7 days whose windows overlap.
   - Weekend difficulty bump: allow narrower windows Sat/Sun.
5. **Window.** For each render date, find the nearest breakpoint on each side; record both as tells.
6. **Export.** Snapshot the borders, run mapshaper to about 2% of vertices, write the TopoJSON and the puzzle JSON.
7. **Validate.** Fail the build if a globe file exceeds 300 KB, a window is empty, or a polygon is missing a name.

The schedule is deterministic from a seed in the repo, so any day's puzzle can be regenerated exactly.

## Milestones and open questions

A playable prototype is still a weekend, but building our own dataset makes data the long pole: plan on about two months of weekends to launch, then keep extending backward toward 1800.

- [x] **M0 Spike**: render one OHM snapshot on a d3-geo globe with drag-to-spin. Proves data access + look.
- [x] **M1 Audit**: `audit.py` reports, per decade 1800–today, the share of land area covered by CC0 country polygons and which entities are missing.
- [x] **M2 Pipeline**: snapshot, conventions, breakpoints, windows, tests against 10 hand-checked dates. (Conventions coverage itself stays thin until M4 -- "conventions for the major disputes" is explicitly that milestone's job; M2 built the mechanism and one real, cited example.)
- [x] **M3 Game**: six guesses, bands, share text, local stats, practice mode, ad slots (ads themselves wait on AdSense approval).
- [ ] **M4 Data build, 1946–today**: fill audit gaps, names for the ~150 best-known renames, conventions for the major disputes. Contribute edits to OHM.
- [x] **M5 Launch** (live 2026-10-05; 203 dailies scheduled): attribution page, deploy; posting to Reddit and elsewhere is ongoing.
- [ ] **M6 Extend backward**: 1886–1945, then 1800–1885, one decade at a time; each decade goes live once it passes the audit and has conventions cited from period globes.

### Open questions

- What audit threshold makes a decade playable (e.g. 98% of land area with a dated CC0 polygon)?
- When globes disagree with each other on a dispute, is "most printed globes" judged by count of surveyed globes, or weighted toward the big makers (Rand McNally, Replogle, Cram, Andrews)?
- Globe makers lagged real events by a year or more. Should windows start at the event date, or at the first globe that showed it?
- Should Blank mode be a separate daily with its own streak, or a toggle on the same puzzle?

## Sources

- OpenHistoricalMap license (OSM wiki)
- OpenHistoricalMap copyright and acknowledgements
- OpenHistoricalMap date tags (OSM wiki)
- CShapes 2.0 record with license (KOPS, Universität Konstanz)
- historical-basemaps (GitHub)
