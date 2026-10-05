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
import re
import sys
from collections.abc import Iterator
from pathlib import Path

from shapely import make_valid
from shapely.geometry import MultiPolygon, Point, Polygon, mapping
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).parent))
from rings import relation_to_polygons  # noqa: E402

DATA_DIR = Path(__file__).parent.parent / "data"
RAW_OHM_DIR = DATA_DIR / "raw" / "ohm"
CATALOG_PATH = RAW_OHM_DIR / "catalog.json"
GEOMETRY_DIR = RAW_OHM_DIR / "geometry"
WIKIDATA_DIR = DATA_DIR / "raw" / "wikidata"
ATLAS_DIR = DATA_DIR / "atlas"

QID_RE = re.compile(r"Q\d+")


def load_catalog() -> dict[int, dict]:
    data = json.loads(CATALOG_PATH.read_bytes())
    return {el["id"]: el for el in data["elements"]}


def qid_from_uri(uri: str) -> str:
    return uri.rsplit("/", 1)[-1]


def load_wikidata() -> dict[str, dict]:
    """QID -> {label, inception_year, dissolved_year, sovereign_qids},
    merged from every fetch.py SPARQL batch (see wikidata_batch_query)."""
    entities: dict[str, dict] = {}
    for path in sorted(WIKIDATA_DIR.glob("batch_*.json")):
        if path.name.endswith(".meta.json"):
            continue
        data = json.loads(path.read_bytes())
        for row in data["results"]["bindings"]:
            qid = qid_from_uri(row["item"]["value"])
            countries = row.get("countries", {}).get("value", "")
            sovereign_qids = {qid_from_uri(c) for c in countries.split(";") if c}
            entities[qid] = {
                "label": row.get("itemLabel", {}).get("value"),
                "inception_year": year_of(row.get("inception", {}).get("value")),
                "dissolved_year": year_of(row.get("dissolved", {}).get("value")),
                "sovereign_qids": sovereign_qids,
            }
    return entities


def year_of(date_str: str | None) -> int | None:
    if not date_str:
        return None
    m = re.match(r"-?\d+", date_str)
    return int(m.group()) if m else None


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
    geom = polys[0] if len(polys) == 1 else MultiPolygon(polys)
    if not geom.is_valid:
        geom = repair_geometry(polys)
    return geom


def repair_geometry(polys: list[Polygon]) -> BaseGeometry:
    """Dissolves overlapping/nested outer shells instead of dropping the
    relation. Australia's 1901-1983 relations, for example, have an island
    ring nested inside another outer ring ("Nested shells"), which made the
    whole country get discarded as invalid and left it off every globe."""
    merged = unary_union([make_valid(p) for p in polys])
    if merged.geom_type in ("Polygon", "MultiPolygon"):
        return merged
    # make_valid can emit stray lines/points alongside the polygons
    areal = [g for g in getattr(merged, "geoms", []) if g.geom_type in ("Polygon", "MultiPolygon")]
    return unary_union(areal) if areal else merged


def entity_name(tags: dict) -> str:
    return tags.get("name:en") or tags.get("name") or "?"


def resolve_sovereign(
    tags: dict, wikidata: dict[str, dict]
) -> tuple[str | None, str]:
    """sovereign_id from Wikidata's P17 ("country"), joined via the OHM
    `wikidata` tag. Returns (sovereign_id, status) where status is one of
    "self" (independent, no separate sovereign), "assigned", "ambiguous"
    (more than one distinct non-self P17 value), "anachronistic" (the
    candidate sovereign's own Wikidata inception/dissolved dates don't
    overlap this entity's OHM-dated period -- P17 is frequently just "the
    modern country this historical place is in", e.g. ancient Sparta's
    P17 is modern Greece, inception 1821), or "unmatched" (no wikidata
    tag, or the tag's QID wasn't in the fetched data)."""
    wd_tag = tags.get("wikidata", "")
    if not QID_RE.fullmatch(wd_tag):
        return None, "unmatched"
    entity = wikidata.get(wd_tag)
    if entity is None:
        return None, "unmatched"

    sovereign_qids = entity["sovereign_qids"] - {wd_tag}
    if not sovereign_qids:
        return None, "self"
    if len(sovereign_qids) > 1:
        return None, "ambiguous"

    (sovereign_qid,) = sovereign_qids
    sovereign = wikidata.get(sovereign_qid)
    if sovereign is not None:
        entity_start = year_of(tags.get("start_date"))
        entity_end = year_of(tags.get("end_date"))
        sov_start = sovereign["inception_year"]
        sov_end = sovereign["dissolved_year"]
        if entity_end is not None and sov_start is not None and entity_end < sov_start:
            return None, "anachronistic"
        if entity_start is not None and sov_end is not None and entity_start > sov_end:
            return None, "anachronistic"

    return f"wikidata:{sovereign_qid}", "assigned"


def main() -> None:
    ATLAS_DIR.mkdir(parents=True, exist_ok=True)
    catalog = load_catalog()
    wikidata = load_wikidata()
    print(f"Catalog: {len(catalog)} relations; {len(wikidata)} Wikidata entities", file=sys.stderr)

    written = 0
    seen_ids: set[int] = set()
    dropped_non_cc0: list[str] = []
    conversion_failures: list[str] = []
    invalid_geometry: list[str] = []
    sovereign_status_counts: dict[str, int] = {}
    sovereign_anachronistic: list[str] = []
    sovereign_ambiguous: list[str] = []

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

        sovereign_id, sovereign_status = resolve_sovereign(tags, wikidata)
        sovereign_status_counts[sovereign_status] = sovereign_status_counts.get(sovereign_status, 0) + 1
        if sovereign_status == "anachronistic":
            sovereign_anachronistic.append(name)
        elif sovereign_status == "ambiguous":
            sovereign_ambiguous.append(name)

        feature = {
            "type": "Feature",
            "properties": {
                "entity_id": f"ohm:{rel_id}",
                "sovereign_id": sovereign_id,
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
    print(f"sovereign_id status counts: {sovereign_status_counts}", file=sys.stderr)

    log = {
        "written": written,
        "dropped_non_cc0": dropped_non_cc0,
        "no_geometry_fetched": no_geometry_fetched,
        "conversion_failures": conversion_failures,
        "invalid_geometry": invalid_geometry,
        "sovereign_status_counts": sovereign_status_counts,
        "sovereign_anachronistic": sovereign_anachronistic,
        "sovereign_ambiguous": sovereign_ambiguous,
    }
    log_path = Path(__file__).parent.parent / "build" / "license_filter_log.json"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(json.dumps(log, indent=2))
    print(f"Full log -> {log_path}", file=sys.stderr)


if __name__ == "__main__":
    main()
