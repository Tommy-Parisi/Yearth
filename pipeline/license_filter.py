"""M2: turns fetch.py's raw OHM pull into data/atlas/ features — one
GeoJSON file per entity-period, keeping only CC0-licensed elements and
logging anything else dropped (spec: "The pipeline keeps only CC0
elements and logs anything else it drops").

Reads data/raw/ohm/catalog.json (tags for every relation) and
data/raw/ohm/geometry/batch_*.json (their geometry, fetched in
batches), assembles correct polygons via pipeline.rings (the same
fix validated in M1's audit — osm2geojson's naive ring-stitching
mishandles disconnected island rings), and writes one feature per
relation to data/atlas/<relation_id>.geojson.

The 208 geometry batches total ~7.8GB of raw JSON. An earlier version
of this script loaded every batch into one big dict up front before
processing anything. On an 8GB machine that parses out to well more
than physical RAM, and the OS started swapping — individual relations
that build in milliseconds in isolation were taking 100+ seconds (wall
clock, not CPU time — the giveaway that it was swap I/O, not actual
computation). This version processes one batch file at a time, holding
only that batch's ~20 relations in memory, and discards it before
moving to the next — peak memory is ~tens of MB instead of the whole
dataset.

Usage:
    python pipeline/license_filter.py
"""

from __future__ import annotations

import json
import sys
from collections.abc import Iterator
from pathlib import Path

from shapely.geometry import MultiPolygon, Point, Polygon, mapping
from shapely.geometry.base import BaseGeometry

sys.path.insert(0, str(Path(__file__).parent))
from rings import relation_to_polygons  # noqa: E402

RAW_OHM_DIR = Path(__file__).parent.parent / "data" / "raw" / "ohm"
CATALOG_PATH = RAW_OHM_DIR / "catalog.json"
GEOMETRY_DIR = RAW_OHM_DIR / "geometry"
ATLAS_DIR = Path(__file__).parent.parent / "data" / "atlas"


def load_catalog() -> dict[int, dict]:
    data = json.loads(CATALOG_PATH.read_bytes())
    return {el["id"]: el for el in data["elements"]}


def iter_geometry_batches() -> Iterator[tuple[int, list[dict]]]:
    """Yields (relation_id, members) one batch file at a time, so the
    caller never holds more than one batch's geometry in memory."""
    for path in sorted(GEOMETRY_DIR.glob("batch_*.json")):
        data = json.loads(path.read_bytes())
        for el in data.get("elements", []):
            if el.get("type") == "relation" and "members" in el:
                yield el["id"], el["members"]


def build_geometry(members: list[dict]) -> BaseGeometry | None:
    """Same approach as audit.py's build_geometry: assemble outer/inner
    rings via pipeline.rings (handles disconnected-island relations
    correctly, unlike osm2geojson), pair holes with their outer ring."""
    outer_rings, inner_rings = relation_to_polygons(members)
    outer_polys = [r for r in outer_rings if len(r) >= 4 and r[0] == r[-1]]
    if not outer_polys:
        return None

    holes_by_outer: list[list] = [[] for _ in outer_polys]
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


def entity_name(tags: dict) -> str:
    return tags.get("name:en") or tags.get("name") or "?"


def main() -> None:
    ATLAS_DIR.mkdir(parents=True, exist_ok=True)
    catalog = load_catalog()
    print(f"Catalog: {len(catalog)} relations", file=sys.stderr)

    written = 0
    seen_ids: set[int] = set()
    dropped_non_cc0: list[str] = []
    conversion_failures: list[str] = []
    invalid_geometry: list[str] = []

    for idx, (rel_id, members) in enumerate(iter_geometry_batches()):
        seen_ids.add(rel_id)
        el = catalog.get(rel_id)
        tags = el.get("tags", {}) if el else {}
        name = entity_name(tags)

        license_tag = tags.get("license")
        if license_tag and "cc0" not in license_tag.lower():
            dropped_non_cc0.append(f"{name} ({license_tag})")
            continue

        try:
            geom = build_geometry(members)
        except Exception:
            conversion_failures.append(name)
            continue

        if geom is None or geom.is_empty:
            conversion_failures.append(name)
            continue
        if not geom.is_valid:
            invalid_geometry.append(name)
            continue

        feature = {
            "type": "Feature",
            "properties": {
                "entity_id": f"ohm:{rel_id}",
                "sovereign_id": None,  # TODO: needs Wikidata P1001/dependency data, not yet fetched
                "name": name,
                "valid_from": tags.get("start_date"),
                "valid_to": tags.get("end_date"),
                "source": f"https://www.openhistoricalmap.org/relation/{rel_id}",
            },
            "geometry": mapping(geom),
        }
        (ATLAS_DIR / f"{rel_id}.geojson").write_text(json.dumps(feature))
        written += 1

        if (idx + 1) % 200 == 0:
            print(f"  ...{idx + 1} processed, {written} written", file=sys.stderr)

    no_geometry_fetched = [entity_name(el.get("tags", {})) for rid, el in catalog.items() if rid not in seen_ids]

    print(f"\nWrote {written} atlas features to {ATLAS_DIR}", file=sys.stderr)
    print(f"Dropped (non-CC0): {len(dropped_non_cc0)}", file=sys.stderr)
    print(f"No geometry fetched: {len(no_geometry_fetched)}", file=sys.stderr)
    print(f"Conversion failures: {len(conversion_failures)}", file=sys.stderr)
    print(f"Invalid geometry: {len(invalid_geometry)}", file=sys.stderr)

    log = {
        "written": written,
        "dropped_non_cc0": dropped_non_cc0,
        "no_geometry_fetched": no_geometry_fetched,
        "conversion_failures": conversion_failures,
        "invalid_geometry": invalid_geometry,
    }
    log_path = Path(__file__).parent.parent / "build" / "license_filter_log.json"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(json.dumps(log, indent=2))
    print(f"Full log -> {log_path}", file=sys.stderr)


if __name__ == "__main__":
    main()
