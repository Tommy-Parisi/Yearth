"""Exports render dates as playable puzzles: borders snapshot + window/tells ->
web/public/globes/<opaque id>.topo.json and web/public/puzzles/<n>.json (answer sealed).

One date by hand, or many at once (schedule.py drives the batch path). The batch path loads the
atlas and clips every feature to land ONCE per worker and reuses it for each globe, which is what
makes generating a hundred-plus levels practical.

Usage:
    python pipeline/export.py 1977-06-01 --n 1
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from shapely.geometry import mapping, shape  # noqa: E402

from land import prepare_for_globe  # noqa: E402
from powers import apply_tints  # noqa: E402
from snapshot import borders_at, iter_atlas_features, parse_date  # noqa: E402
from seal import globe_id, seal  # noqa: E402
from window import load_breakpoints, pick_render_date, render_year_is_accepted, window_for  # noqa: E402

WEB_DIR = Path(__file__).parent.parent / "web"
WEB_PUBLIC_DIR = WEB_DIR / "public"
SIMPLIFY_PERCENT = "1%"  # spec says "about 2%"; measured 2% at 400KB for a
# dense-era (1977) puzzle, over the 300KB budget below -- 1% measured 228KB
# with the same "keep-shapes" protection for small countries
DASHED_SIMPLIFY_DEG = 0.03  # ~3 km: a dashed line doesn't need coastline-grade detail
SIZE_BUDGET_KB = 300  # spec: "under 300 KB of TopoJSON for the globe"


def validate_globe(path: Path) -> None:
    """Spec step 7: fail the build on a bad globe. Today that means a feature whose ring
    winding flipped (it would paint the whole ocean) or a polygon with no name."""
    result = subprocess.run(
        ["node", "scripts/validate-globe.mjs", str(path.resolve())], cwd=WEB_DIR, capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"{path.name} failed validation:\n{result.stderr.strip()}")


class FeatureCache:
    """Every atlas feature that is alive at some date in [first, last], each already clipped to
    land. The clip is the slow part of building a globe and doesn't depend on the date, so a batch
    does it once and slices by date afterwards."""

    def __init__(self, dates: list[str]):
        from land import clip_to_land, load_land  # imported late: geopandas is slow to import

        lo, hi = min(map(parse_date, dates)), max(map(parse_date, dates))
        land = load_land()
        self.items: list[tuple] = []
        for feature in iter_atlas_features():
            props = feature["properties"]
            start = parse_date(props["valid_from"]) if props.get("valid_from") else None
            end = parse_date(props["valid_to"]) if props.get("valid_to") else None
            if (end is not None and end <= lo) or (start is not None and start > hi):
                continue  # never alive in this batch's range
            clipped = clip_to_land([feature], land)
            if clipped:
                self.items.append((start, end, clipped[0]))

    def at(self, date: str) -> list[dict]:
        t = parse_date(date)
        return [f for start, end, f in self.items if (start is None or t >= start) and (end is None or t < end)]


def export_globe(date: str, out_path: Path, undefined_path: Path, cache: "FeatureCache | None" = None) -> None:
    if cache is not None:
        borders, dashed = prepare_for_globe(cache.at(date), date, clipped=True)
    else:
        borders, dashed = prepare_for_globe(borders_at(date), date)
    for f in borders:
        f["properties"]["name"] = display_name(f["properties"]["name"])
    apply_tints(borders)  # colonial-power tint (data/powers.yaml); the renderer reads `tint` / `dep`
    # Undefined/disputed borders ship as a tiny separate file the renderer
    # draws dashed (see undefined.py); 3 decimals is ~100 m, plenty for lines.
    for line in dashed:
        line["geometry"] = mapping(shape(line["geometry"]).simplify(DASHED_SIMPLIFY_DEG))
    undefined_path.write_text(json.dumps(_round_coords({"type": "FeatureCollection", "features": dashed}), separators=(",", ":")))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    # mapshaper occasionally flips the ring of a microscopic feature (Monaco clipped to a 0.07 km2 sliver of
    # the land mask), and d3 reads a flipped ring as "everything except this shape". The validator catches
    # it; if the offenders are all invisibly small they are dropped and the globe rebuilt once. A large
    # offender is a real bug and still fails the export.
    # Dropping one can shift the cleanup enough to flip another (1937: a border-strip sliver, then Monaco), so
    # this repeats a few rounds; a failure that is not purely microscopic features still raises at once.
    for attempt in range(MAX_RESCUE_ROUNDS + 1):
        _run_mapshaper({"type": "FeatureCollection", "features": borders}, out_path)
        try:
            validate_globe(out_path)
            return
        except RuntimeError as err:
            tiny = tiny_inverted_features(borders, str(err))
            if attempt == MAX_RESCUE_ROUNDS or not tiny:
                raise
            print(f"{date}: dropping microscopic feature(s) that mapshaper inverts: {sorted(tiny)}", file=sys.stderr)
            borders = [f for f in borders if f["properties"]["name"] not in tiny]


MAX_RESCUE_ROUNDS = 5
TINY_FEATURE_SQ_DEG = 1e-3  # ~10 km2 at the equator: far below anything visible on a globe


def tiny_inverted_features(borders: list[dict], validator_error: str) -> set[str]:
    """Names the validator reported as inverted, but only if EVERY one of them is microscopic (else empty:
    something big is wrong and the export should fail rather than quietly lose a country)."""
    offenders = set(re.findall(r'inverted winding: "([^"]+)"', validator_error))
    if not offenders:
        return set()
    small = {f["properties"]["name"] for f in borders if shape(f["geometry"]).area < TINY_FEATURE_SQ_DEG}
    return offenders if offenders <= small else set()


def _run_mapshaper(fc: dict, out_path: Path) -> None:
    with tempfile.NamedTemporaryFile(mode="w", suffix=".geojson", delete=False) as f:
        json.dump(fc, f)
        tmp_path = f.name
    try:
        subprocess.run(
            [
                "npx",
                "--yes",
                "mapshaper",
                tmp_path,
                "-simplify",
                SIMPLIFY_PERCENT,
                "keep-shapes",
                "-clean",
                "-rename-layers",
                "countries",
                "-o",
                "format=topojson",
                str(out_path),
            ],
            check=True,
            capture_output=True,
            text=True,
            cwd=WEB_DIR,
        )
    except subprocess.CalledProcessError as e:
        print(e.stdout, file=sys.stderr)
        print(e.stderr, file=sys.stderr)
        raise
    finally:
        Path(tmp_path).unlink(missing_ok=True)


# OHM disambiguates a renamed entity by appending its years, e.g. "Japan (1972-1977)" or
# "Ethiopia (1962-1991)" or "Japan (1977-)". On a globe's hover label that is the answer
# handed over, so it never ships to the player.
_YEAR_SUFFIX = re.compile(r"\s*\(\s*\d{3,4}\s*[-\u2013]\s*(?:\d{3,4})?\s*\)")


def display_name(name: str) -> str:
    """The name as a player should see it: no trailing year range."""
    return _YEAR_SUFFIX.sub("", name).strip()


def _round_coords(obj, ndigits: int = 3):
    if isinstance(obj, float):
        return round(obj, ndigits)
    if isinstance(obj, list):
        return [_round_coords(x, ndigits) for x in obj]
    if isinstance(obj, tuple):
        return [_round_coords(x, ndigits) for x in obj]
    if isinstance(obj, dict):
        return {k: _round_coords(v, ndigits) for k, v in obj.items()}
    return obj


def export_puzzle(
    date: str,
    n: int,
    out_dir: Path = WEB_PUBLIC_DIR,
    force: bool = False,
    cache: "FeatureCache | None" = None,
    reuse_globe: bool = False,
) -> dict:
    breakpoints = load_breakpoints()
    win = window_for(date, breakpoints)

    # A globe drawn at 1991-01-01 must not be marked wrong for the guess "1991". The accepted
    # years are [year(from), year(to) - 1], so the render date has to fall inside them.
    if not force and not render_year_is_accepted(date, win["window"]):
        raise ValueError(
            f"{date}: the globe's own year isn't an accepted answer (window {win['window']}). "
            f"Try {pick_render_date(win['window'])}, or pass --force."
        )

    # Neither the globe's filename nor the puzzle JSON may spell out the answer: filenames
    # are opaque hashes, and the date/window/tells travel sealed (see seal.py).
    stem = globe_id(date)
    globe_rel = f"globes/{stem}.topo.json"
    undefined_rel = f"globes/{stem}.undefined.json"
    (out_dir / globe_rel).parent.mkdir(parents=True, exist_ok=True)
    if not (reuse_globe and (out_dir / globe_rel).exists() and (out_dir / undefined_rel).exists()):
        export_globe(date, out_dir / globe_rel, out_dir / undefined_rel, cache)

    answer = {
        "render_date": date,
        "window": win["window"],
        "tells": [{**t, "text": display_name(t["text"])} for t in win["tells"]],
    }
    puzzle = {
        "n": n,
        "sealed": seal(answer, n),
        "globe": f"/{globe_rel}",
        "undefined_borders": f"/{undefined_rel}",
    }
    puzzle_path = out_dir / "puzzles" / f"{n}.json"
    puzzle_path.parent.mkdir(parents=True, exist_ok=True)
    puzzle_path.write_text(json.dumps(puzzle, indent=2))
    return {**puzzle, **answer}


def _export_chunk(args: tuple) -> list[tuple[int, str, float]]:
    """Worker: builds one FeatureCache for its (chronological) slice of jobs, then exports each."""
    jobs, out_dir, reuse, label = args
    todo = [j for j in jobs if not (reuse and _globe_exists(j["date"], out_dir))]
    cache = FeatureCache([j["date"] for j in todo]) if todo else None
    done = []
    for i, job in enumerate(jobs, 1):
        # a job may be a scheduled puzzle (n) whose globe is shared; always rewrite the puzzle file
        puzzle = export_puzzle(job["date"], job["n"], Path(out_dir), force=job.get("force", False), cache=cache, reuse_globe=reuse)
        size = (Path(out_dir) / puzzle["globe"].lstrip("/")).stat().st_size / 1024
        done.append((job["n"], job["date"], size))
        print(f"[{label}] {i}/{len(jobs)}  #{job['n']} {job['date']}  {size:.0f} KB", file=sys.stderr, flush=True)
    return done


def _globe_exists(date: str, out_dir) -> bool:
    stem = globe_id(date)
    base = Path(out_dir) / "globes"
    return (base / f"{stem}.topo.json").exists() and (base / f"{stem}.undefined.json").exists()


def export_batch(jobs: list[dict], out_dir: Path = WEB_PUBLIC_DIR, workers: int = 6, reuse: bool = True) -> list[tuple]:
    """jobs: [{"n": 12, "date": "1977-06-01"}, ...]. Dates are split into contiguous chronological
    slices, one per worker, so each worker only has to load and clip the part of the atlas it needs."""
    ordered = sorted(jobs, key=lambda j: parse_date(j["date"]))
    workers = max(1, min(workers, len(ordered)))
    size = -(-len(ordered) // workers)
    chunks = [ordered[i : i + size] for i in range(0, len(ordered), size)]
    args = [(chunk, str(out_dir), reuse, f"w{i + 1}") for i, chunk in enumerate(chunks)]
    if len(args) == 1:
        return _export_chunk(args[0])
    with multiprocessing.get_context("spawn").Pool(len(args)) as pool:
        return [row for part in pool.map(_export_chunk, args) for row in part]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("date", help="render date, e.g. 1977-06-01")
    parser.add_argument("--n", type=int, default=1, help="puzzle number")
    parser.add_argument("--out-dir", type=Path, default=WEB_PUBLIC_DIR)
    parser.add_argument("--force", action="store_true", help="skip the render-year-is-accepted check (dev/scratch globes)")
    args = parser.parse_args()

    puzzle = export_puzzle(args.date, args.n, args.out_dir, force=args.force)
    globe_path = args.out_dir / puzzle["globe"].lstrip("/")
    size_kb = globe_path.stat().st_size / 1024
    print(
        f"Exported puzzle #{args.n} ({args.date}): {len(puzzle['tells'])} tells, globe {size_kb:.1f} KB",
        file=sys.stderr,
    )
    if size_kb > SIZE_BUDGET_KB:
        print(f"WARNING: exceeds the spec's {SIZE_BUDGET_KB} KB budget", file=sys.stderr)


if __name__ == "__main__":
    main()
