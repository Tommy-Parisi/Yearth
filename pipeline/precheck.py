"""Exact coverage check for every candidate render date (run before schedule.py).

gaps.py --events finds holes by scanning the whole timeline, which takes an hour for the early
decades and goes stale the moment the data changes. This builds each candidate globe's land cover
the same way the real export does (clip, undefined-border fill, slivers, overlaps) and measures
what is still uncovered, so it always reflects the current data and fixes. schedule.py skips any
date whose uncovered land is over the threshold.

Usage:
    python pipeline/precheck.py                  # dates not yet checked, 6 workers (add --all after a data change)
    python pipeline/precheck.py --workers 8
Writes build/coverage_check.json: {render_date: {"uncovered_sq_deg": 0.0, "worst": [lon, lat, area]}}
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from snapshot import parse_date  # noqa: E402

ROOT = Path(__file__).parent.parent
COVERAGE_PATH = ROOT / "build" / "coverage_check.json"
MIN_PART_SQ_DEG = 0.3  # smaller uncovered bits are specks and islands, not a hole a player would notice


def _check_chunk(args: tuple) -> dict:
    dates, label = args
    import shapely
    from shapely.geometry import shape
    from shapely.ops import unary_union

    from export import FeatureCache
    from land import _is_sliver, load_land, prepare_for_globe

    land = load_land()
    cache = FeatureCache(dates)
    out = {}
    for i, date in enumerate(dates, 1):
        features, _ = prepare_for_globe(cache.at(date), date, clipped=True)
        covered = unary_union([shape(f["geometry"]) for f in features])
        parts = [
            p
            for p in shapely.get_parts(land.difference(covered))
            if p.geom_type == "Polygon" and p.area >= MIN_PART_SQ_DEG and not _is_sliver(p)
        ]
        worst = max(parts, key=lambda p: p.area) if parts else None
        out[date] = {
            "uncovered_sq_deg": round(sum(p.area for p in parts), 2),
            "worst": [round(worst.centroid.x, 1), round(worst.centroid.y, 1), round(worst.area, 1)] if worst else None,
        }
        print(f"[{label}] {i}/{len(dates)} {date}: {out[date]['uncovered_sq_deg']} sq deg uncovered", file=sys.stderr, flush=True)
    return out


def check_dates(dates: list[str], workers: int = 6) -> dict:
    ordered = sorted(set(dates), key=parse_date)
    workers = max(1, min(workers, len(ordered)))
    size = -(-len(ordered) // workers)
    chunks = [(ordered[i : i + size], f"w{i // size + 1}") for i in range(0, len(ordered), size)]
    if len(chunks) == 1:
        return _check_chunk(chunks[0])
    with multiprocessing.get_context("spawn").Pool(len(chunks)) as pool:
        merged: dict = {}
        for part in pool.map(_check_chunk, chunks):
            merged.update(part)
        return merged


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--all", action="store_true", help="re-check every date, even ones already in the file (after a data change)")
    args = parser.parse_args()

    from schedule import BREAKPOINTS_PATH, build_candidates

    breakpoints = json.loads(BREAKPOINTS_PATH.read_text())["breakpoints"]
    # every window that would otherwise qualify, with no gap filtering: that is what we are about to measure
    dates = [c.render_date for c in build_candidates(breakpoints, [], None)]
    previous = {} if args.all or not COVERAGE_PATH.exists() else json.loads(COVERAGE_PATH.read_text())
    todo = [d for d in dates if d not in previous]
    print(f"{len(dates)} candidate render dates; {len(previous)} already checked, checking {len(todo)} with {args.workers} workers", file=sys.stderr)
    result = {**previous, **(check_dates(todo, args.workers) if todo else {})}
    COVERAGE_PATH.write_text(json.dumps(result, indent=1, sort_keys=True))
    ok = sum(1 for d, v in result.items() if d in set(dates) and v["uncovered_sq_deg"] < 1.0)
    print(f"{ok} of {len(result)} dates are fully covered (< 1 sq deg uncovered); wrote {COVERAGE_PATH}", file=sys.stderr)


if __name__ == "__main__":
    main()
