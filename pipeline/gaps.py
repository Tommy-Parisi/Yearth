"""Finds holes in the atlas: land that no country covers on a given date.

OHM coverage is uneven, and it breaks worst around wars and occupations
(Germany's four zones in 1945-49 are the textbook case: OHM has two of them).
Rather than discovering these one screenshot at a time, this scans a range of
dates and lists every uncovered patch with the modern countries it overlaps,
so each can be triaged: fix in data/overrides.yaml, draw into data/atlas/, or
accept as a known historical ambiguity.

Thin slivers along borders are ignored (land.py closes those automatically),
and so is Antarctica (always drawn as its own feature).

Usage:
    python pipeline/gaps.py 1947-06-01
    python pipeline/gaps.py --scan 1946 2020 --step 1      # one date per year (misses short gaps)
    python pipeline/gaps.py --events 1946 2020             # exhaustive: every gap with start and end
    python pipeline/gaps.py --events 1946 2020 --json build/gaps_events.json

--events is the one to trust. A gap can only open or close on a date when some entity
starts or ends, so it checks exactly those dates, locally around the entities that
changed, and follows each gap until it closes. --scan only samples one date a year.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import geopandas as gpd
import shapely
from shapely.geometry import box, shape
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).parent))
from land import NE_COUNTRIES_ZIP, _is_sliver, load_land  # noqa: E402
from snapshot import iter_atlas_features, parse_date  # noqa: E402

MIN_GAP_AREA_SQ_DEG = 0.5  # ~5,000 km^2 at the equator; smaller is noise or tiny islands


def active_geometries(features: list[dict], date: str) -> list:
    target = parse_date(date)
    out = []
    for f in features:
        props = f["properties"]
        if props.get("valid_from") and target < parse_date(props["valid_from"]):
            continue
        if props.get("valid_to") and target >= parse_date(props["valid_to"]):
            continue
        out.append(f["_geom"])
    return out


def find_gaps(features: list[dict], date: str, land, countries: gpd.GeoDataFrame) -> list[dict]:
    covered = unary_union(active_geometries(features, date))
    uncovered = land.difference(covered)
    gaps = []
    for part in shapely.get_parts(uncovered):
        if part.area < MIN_GAP_AREA_SQ_DEG or _is_sliver(part):
            continue
        near = countries[countries.intersects(part.buffer(0.1))]
        names = near["NAME"].tolist()
        if names == ["Antarctica"]:
            continue
        c = part.centroid
        gaps.append({"area_sq_deg": round(part.area, 1), "lon": round(c.x, 1), "lat": round(c.y, 1), "near": names[:5]})
    return sorted(gaps, key=lambda g: -g["area_sq_deg"])


def _tuple_or_none(value):
    return parse_date(value) if value else None


def uncovered_in(region, land, geoms_active) -> list:
    """Non-sliver, non-Antarctic-only uncovered patches of `land` inside `region`."""
    cov = unary_union(geoms_active) if geoms_active else None
    left = land.intersection(region)
    if cov is not None:
        left = left.difference(cov)
    return [p for p in shapely.get_parts(left) if p.geom_type == "Polygon" and p.area >= MIN_GAP_AREA_SQ_DEG and not _is_sliver(p)]


def scan_events(features: list[dict], land, countries: gpd.GeoDataFrame, y0: int, y1: int) -> list[dict]:
    """Every gap in [y0, y1] with the date it opens and the date it closes."""
    spans = [(_tuple_or_none(f["properties"].get("valid_from")), _tuple_or_none(f["properties"].get("valid_to"))) for f in features]
    geoms = [f["_geom"] for f in features]
    tree = shapely.STRtree(geoms)

    def active_near(region, t):
        out = []
        for i in tree.query(region):
            a, b = spans[i]
            if (a is None or t >= a) and (b is None or t < b):
                out.append(geoms[i])
        return out

    changes: dict[tuple, list[int]] = {}
    for i, (a, b) in enumerate(spans):
        for d in (a, b):
            if d is not None and y0 <= d[0] <= y1:
                changes.setdefault(d, []).append(i)

    start = (y0, 1, 1)
    open_gaps: list[dict] = []
    results: list[dict] = []

    def describe(poly, opened, closed):
        c = poly.centroid
        near = countries[countries.intersects(poly.buffer(0.1))]["NAME"].tolist()
        return {"from": opened, "to": closed, "area_sq_deg": round(poly.area, 1), "lon": round(c.x, 1), "lat": round(c.y, 1), "near": near[:5]}

    # gaps already open when the window starts
    for p in uncovered_in(box(-180, -90, 180, 90), land, active_near(box(-180, -90, 180, 90), start)):
        open_gaps.append({"poly": p, "from": "%04d-%02d-%02d" % start})

    for t in sorted(changes):
        date = "%04d-%02d-%02d" % t
        # close any open gap that is now covered (> 70% of it)
        still = []
        for g in open_gaps:
            left = g["poly"].difference(unary_union(active_near(g["poly"], t))) if active_near(g["poly"], t) else g["poly"]
            if left.area < 0.3 * g["poly"].area:
                results.append(describe(g["poly"], g["from"], date))
            else:
                still.append(g)
        open_gaps = still
        # open new gaps around what just changed
        region = unary_union([geoms[i] for i in changes[t]]).buffer(0.1)
        for p in uncovered_in(region, land, active_near(region, t)):
            if any(g["poly"].intersection(p).area > 0.5 * p.area for g in open_gaps):
                continue
            open_gaps.append({"poly": p, "from": date})

    results += [describe(g["poly"], g["from"], None) for g in open_gaps]
    return [r for r in results if r["near"] != ["Antarctica"]]


def load_features() -> list[dict]:
    features = []
    for f in iter_atlas_features():
        f["_geom"] = shapely.make_valid(shape(f["geometry"]))
        features.append(f)
    return features


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("date", nargs="?", help="a single date, e.g. 1947-06-01")
    parser.add_argument("--scan", nargs=2, type=int, metavar=("FROM_YEAR", "TO_YEAR"))
    parser.add_argument("--events", nargs=2, type=int, metavar=("FROM_YEAR", "TO_YEAR"), help="exhaustive scan")
    parser.add_argument("--step", type=int, default=1, help="years between scanned dates (default 1)")
    parser.add_argument("--json", type=Path, help="also write the full results here")
    args = parser.parse_args()

    if args.events:
        land = load_land()
        countries = gpd.read_file(f"zip://{NE_COUNTRIES_ZIP}")
        gaps = scan_events(load_features(), land, countries, *args.events)
        gaps.sort(key=lambda g: (-g["area_sq_deg"], g["from"]))
        for g in gaps:
            print(f"{g['from']} -> {g['to'] or 'open'}  {g['area_sq_deg']:>7} sq deg at ({g['lon']}, {g['lat']})  {', '.join(g['near'])}", file=sys.stderr)
        print(f"{len(gaps)} gaps", file=sys.stderr)
        if args.json:
            args.json.parent.mkdir(parents=True, exist_ok=True)
            args.json.write_text(json.dumps(gaps, indent=2))
        return

    if args.date:
        dates = [args.date]
    elif args.scan:
        dates = [f"{y}-07-01" for y in range(args.scan[0], args.scan[1] + 1, args.step)]
    else:
        parser.error("give a date or --scan FROM TO")

    land = load_land()
    countries = gpd.read_file(f"zip://{NE_COUNTRIES_ZIP}")
    features = load_features()

    results = {}
    for date in dates:
        gaps = find_gaps(features, date, land, countries)
        results[date] = gaps
        total = sum(g["area_sq_deg"] for g in gaps)
        print(f"{date}: {len(gaps)} gaps, {total:.1f} sq deg", file=sys.stderr)
        for g in gaps[:6]:
            print(f"    {g['area_sq_deg']:>7} at ({g['lon']}, {g['lat']})  {', '.join(g['near'])}", file=sys.stderr)

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(results, indent=2))
        print(f"Wrote {args.json}", file=sys.stderr)


if __name__ == "__main__":
    main()
