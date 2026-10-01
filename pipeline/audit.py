"""M1: reports, per decade from 1800 to today, what share of world land
area has a dated, CC0-licensed admin_level=2 polygon in OpenHistoricalMap
covering that decade. This decides the launch year range (spec: "a
decade is playable once it passes the audit").

Usage:
    python pipeline/audit.py                      # 1800-2020, step 10
    python pipeline/audit.py --start 1990 --end 2020 --step 10
    python pipeline/audit.py --decades 1850 1900 1950   # specific decades

Raw Overpass responses are cached in data/raw/ohm/<date>.json so re-runs
(or extending the range later) don't re-hit the API for dates already
queried.

A note on geometry correctness, across two iterations:

1. Some OHM relations have self-intersecting or otherwise invalid
   rings (more common in historical data than present-day, since it
   gets far less editing attention). An early version of this script
   silently "fixed" these with Shapely's buffer(0), which can badly
   distort area for a genuinely broken ring — that's how a first pass
   showed >100% coverage: a handful of entities (Ecuador, Sudan,
   Liberia, El Salvador...) came out 3-4x their real size. Invalid
   geometries are now excluded from the trusted coverage number and
   reported separately as needing review.

2. osm2geojson's multipolygon assembly doesn't recognize a way that's
   already a closed ring on its own (e.g. a remote island like the
   Galapagos) as a complete, independent ring — when the *other* ways
   in the relation don't close exactly (a common, minor gap in
   historical boundary mapping), it bridges the gap straight through
   that island way, producing one "valid" polygon that swallows the
   ocean between the mainland and the island. This is what was
   actually inflating Ecuador's area, not an invalid-geometry case
   osm2geojson would have flagged. pipeline/rings.py replaces
   osm2geojson's assembly with the standard OSM multipolygon algorithm
   (match way endpoints; a self-closed way is its own ring
   immediately), which fixes this specific failure mode. It does not
   fix every geometry problem upstream in OHM's own data — some ways
   are simply digitized wrong — those still need a human to look at
   them and are what "invalid_geometry"/large area jumps surface.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

from pyproj import Geod
from shapely.geometry import MultiPolygon, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).parent))
from ohm import fetch_admin0  # noqa: E402
from rings import relation_to_polygons  # noqa: E402

RAW_DIR = Path(__file__).parent.parent / "data" / "raw" / "ohm"
GEOD = Geod(ellps="WGS84")


def entity_name(tags: dict) -> str:
    # OHM's `name` tag is in the local language; `name:en` is what we want
    # for cross-referencing the same country across dates and for display.
    return tags.get("name:en") or tags.get("name") or "?"


def geodesic_area_km2(geom: BaseGeometry) -> float:
    if geom.is_empty:
        return 0.0
    area_m2, _ = GEOD.geometry_area_perimeter(geom)
    return abs(area_m2) / 1_000_000


def fetch_cached(as_of: str) -> dict:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = RAW_DIR / f"{as_of}.json"
    if cache_path.exists():
        return json.loads(cache_path.read_text())
    data = fetch_admin0(as_of)
    cache_path.write_text(json.dumps(data))
    return data


@dataclass
class ConvertedEntities:
    valid_geoms: list[BaseGeometry] = field(default_factory=list)
    valid_names: list[str] = field(default_factory=list)
    dropped_non_cc0: list[str] = field(default_factory=list)
    conversion_failures: list[str] = field(default_factory=list)
    invalid_geometry: list[str] = field(default_factory=list)


def build_geometry(el: dict) -> BaseGeometry | None:
    """Relation members -> a (Multi)Polygon, via pipeline.rings' correct
    ring assembly. Returns None if there's nothing usable (no outer rings,
    or every outer ring is degenerate)."""
    if el.get("type") != "relation":
        return None  # admin_level=2 boundaries are relations; skip anything else

    outer_rings, inner_rings = relation_to_polygons(el.get("members", []))
    outer_polys = [r for r in outer_rings if len(r) >= 4 and r[0] == r[-1]]
    if not outer_polys:
        return None

    holes_by_outer: list[list[list[tuple[float, float]]]] = [[] for _ in outer_polys]
    for inner in inner_rings:
        if len(inner) < 4 or inner[0] != inner[-1]:
            continue
        rep_point = Point(inner[0])
        for i, outer in enumerate(outer_polys):
            if Polygon(outer).contains(rep_point):
                holes_by_outer[i].append(inner)
                break

    polys = [Polygon(outer, holes=holes_by_outer[i]) for i, outer in enumerate(outer_polys)]
    return polys[0] if len(polys) == 1 else MultiPolygon(polys)


def convert_elements(elements: list[dict]) -> ConvertedEntities:
    result = ConvertedEntities()
    for el in elements:
        tags = el.get("tags", {})
        name = entity_name(tags)

        # OHM data is CC0 by default; a license tag only appears when an
        # element carries different terms (see spec's license_filter.py).
        license_tag = tags.get("license")
        if license_tag and "cc0" not in license_tag.lower():
            result.dropped_non_cc0.append(f"{name} ({license_tag})")
            continue

        try:
            geom = build_geometry(el)
        except Exception:
            result.conversion_failures.append(name)
            continue

        if geom is None or geom.is_empty:
            result.conversion_failures.append(name)
            continue
        if not geom.is_valid:
            result.invalid_geometry.append(name)
            continue

        result.valid_geoms.append(geom)
        result.valid_names.append(name)
    return result


@dataclass
class DecadeResult:
    decade: int
    as_of: str
    total_entities: int
    trusted_entities: int
    dropped_non_cc0: list[str]
    conversion_failures: list[str]
    invalid_geometry: list[str]
    covered_km2: float
    coverage_pct: float
    entity_areas_km2: dict[str, float]


def audit_decade(as_of: str, decade: int, reference_km2: float) -> DecadeResult:
    data = fetch_cached(as_of)
    elements = data.get("elements", [])
    converted = convert_elements(elements)

    merged = unary_union(converted.valid_geoms) if converted.valid_geoms else None
    covered_km2 = geodesic_area_km2(merged) if merged is not None else 0.0
    coverage_pct = (covered_km2 / reference_km2 * 100) if reference_km2 else 0.0

    entity_areas_km2: dict[str, float] = {}
    for name, geom in zip(converted.valid_names, converted.valid_geoms):
        entity_areas_km2[name] = entity_areas_km2.get(name, 0.0) + geodesic_area_km2(geom)

    return DecadeResult(
        decade=decade,
        as_of=as_of,
        total_entities=len(elements),
        trusted_entities=len(converted.valid_geoms),
        dropped_non_cc0=converted.dropped_non_cc0,
        conversion_failures=converted.conversion_failures,
        invalid_geometry=converted.invalid_geometry,
        covered_km2=covered_km2,
        coverage_pct=coverage_pct,
        entity_areas_km2=entity_areas_km2,
    )


@dataclass
class AreaJump:
    name: str
    from_decade: int
    to_decade: int
    from_km2: float
    to_km2: float
    ratio: float


def find_area_jumps(results: list[DecadeResult], threshold: float = 1.5) -> list[AreaJump]:
    """Flags entities whose area jumps by more than `threshold`x between
    adjacent decades they both appear in — a candidate list for human
    review, not a verdict. Some jumps are real history (Sudan losing
    South Sudan's area in 2011), others are data/assembly bugs (an
    entity's ring getting mis-stitched); telling those apart is exactly
    the manual-review step the spec calls for, this just surfaces
    candidates instead of requiring someone to eyeball every decade."""
    jumps: list[AreaJump] = []
    by_decade = sorted(results, key=lambda r: r.decade)
    for prev, curr in zip(by_decade, by_decade[1:]):
        shared = set(prev.entity_areas_km2) & set(curr.entity_areas_km2)
        for name in shared:
            a, b = prev.entity_areas_km2[name], curr.entity_areas_km2[name]
            if a <= 0 or b <= 0:
                continue
            ratio = b / a
            if ratio >= threshold or ratio <= 1 / threshold:
                jumps.append(AreaJump(name, prev.decade, curr.decade, a, b, ratio))
    jumps.sort(key=lambda j: max(j.ratio, 1 / j.ratio), reverse=True)
    return jumps


def compute_reference_area(as_of: str = "2024-01-01") -> float:
    """Present-day total CC0 admin_level=2 area (valid geometry only), used
    as the 'world land area' denominator so this script has no external
    dataset dependency."""
    data = fetch_cached(as_of)
    converted = convert_elements(data.get("elements", []))
    merged = unary_union(converted.valid_geoms) if converted.valid_geoms else None
    return geodesic_area_km2(merged) if merged is not None else 0.0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=1800)
    parser.add_argument("--end", type=int, default=2020)
    parser.add_argument("--step", type=int, default=10)
    parser.add_argument(
        "--decades", type=int, nargs="*", help="specific decade-start years, overrides --start/--end/--step"
    )
    parser.add_argument("--out", type=Path, default=Path(__file__).parent.parent / "build" / "audit.json")
    args = parser.parse_args()

    decades = args.decades if args.decades else list(range(args.start, args.end + 1, args.step))

    print("Computing present-day reference area (world land covered by CC0 admin_level=2)...", file=sys.stderr)
    reference_km2 = compute_reference_area()
    print(f"Reference: {reference_km2:,.0f} km^2\n", file=sys.stderr)

    results: list[DecadeResult] = []
    for decade in decades:
        as_of = f"{decade}-07-01"
        print(f"Auditing {decade} (as of {as_of})...", file=sys.stderr)
        result = audit_decade(as_of, decade, reference_km2)
        results.append(result)
        print(
            f"  {result.coverage_pct:5.1f}% covered | "
            f"{result.trusted_entities}/{result.total_entities} entities trusted | "
            f"{len(result.dropped_non_cc0)} dropped (license) | "
            f"{len(result.invalid_geometry)} invalid geometry | "
            f"{len(result.conversion_failures)} failed to convert",
            file=sys.stderr,
        )

    jumps = find_area_jumps(results)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(
            {
                "reference_km2": reference_km2,
                "decades": [r.__dict__ for r in results],
                "area_jumps_for_review": [j.__dict__ for j in jumps],
            },
            indent=2,
        )
    )
    print(f"\nWrote {args.out}", file=sys.stderr)

    print("\ndecade  coverage  trusted/total  dropped  invalid  failed")
    for r in results:
        print(
            f"{r.decade:6d}  {r.coverage_pct:7.1f}%  {r.trusted_entities:5d}/{r.total_entities:<5d}  "
            f"{len(r.dropped_non_cc0):7d}  {len(r.invalid_geometry):7d}  {len(r.conversion_failures):6d}"
        )

    if jumps:
        print(f"\n{len(jumps)} area jumps >=1.5x between adjacent decades (candidates for review, not verdicts):")
        print("name                            decades      from km2        to km2   ratio")
        for j in jumps[:40]:
            print(
                f"{j.name:30s}  {j.from_decade}->{j.to_decade}  {j.from_km2:>12,.0f}  {j.to_km2:>12,.0f}  "
                f"{j.ratio:6.2f}x"
            )
        if len(jumps) > 40:
            print(f"... and {len(jumps) - 40} more in {args.out}")


if __name__ == "__main__":
    main()
