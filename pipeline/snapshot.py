"""M2: borders + names + conventions as of a date (spec's snapshot.py).

data/names.csv still doesn't exist (the spec wants renames hand-checked
against period globes for their English exonyms, not auto-generated from
Wikidata labels), so "names" stays an empty stub. data/conventions.yaml
now has one area (africa-interior, researched and cited -- see
data/evidence/) so "conventions" is live; more areas slot in the same way
as they get properly sourced.

Usage:
    python pipeline/snapshot.py 1977-06-01
    python pipeline/snapshot.py 1977-06-01 --out build/snapshot_1977-06-01.json
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path

import yaml
from shapely import make_valid
from shapely.geometry import MultiPolygon, Polygon, mapping, shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

ATLAS_DIR = Path(__file__).parent.parent / "data" / "atlas"
CONVENTIONS_PATH = Path(__file__).parent.parent / "data" / "conventions.yaml"
OVERRIDES_PATH = Path(__file__).parent.parent / "data" / "overrides.yaml"

DATE_RE = re.compile(r"(-?\d+)(?:-(\d{2}))?(?:-(\d{2}))?")


def parse_date(s: str) -> tuple[int, int, int]:
    """'1975-06-25' -> (1975, 6, 25); '1821' -> (1821, 1, 1); '-0900' (900
    BCE, OHM's convention for Sparta etc.) -> (-900, 1, 1). Missing month/day
    default to the 1st, which is also what a bare-year valid_from/valid_to
    implicitly means in the source data."""
    m = DATE_RE.match(s)
    if not m:
        raise ValueError(f"unparseable date: {s!r}")
    year = int(m.group(1))
    month = int(m.group(2)) if m.group(2) else 1
    day = int(m.group(3)) if m.group(3) else 1
    return (year, month, day)


def load_overrides() -> dict:
    """data/overrides.yaml: hand fixes for holes and errors in OHM (spec:
    "hide/merge entities"). Sections: extend_validity, hide, rename, cut,
    fill_from_natural_earth -- see the file for what each is for."""
    if not OVERRIDES_PATH.exists():
        return {}
    return yaml.safe_load(OVERRIDES_PATH.read_text()) or {}


def _synthetic_fill(spec: dict, features_by_id: dict[str, dict]) -> dict:
    """A synthetic atlas feature for stretches where OHM has no usable
    country polygon (e.g. the French and Soviet zones of occupied Germany).
    Geometry is today's Natural Earth outline of `ne_names`, or the polygon
    of an existing OHM entity (`from_entity`), minus `subtract_entities`."""
    if "from_entity" in spec:
        geom = shape(features_by_id[spec["from_entity"]]["geometry"])
        source = features_by_id[spec["from_entity"]]["properties"]["source"]
    else:
        # imported lazily: geopandas is slow to import and most callers never fill
        from land import natural_earth_geometry

        geom = natural_earth_geometry(spec["ne_names"])
        source = "https://www.naturalearthdata.com/"
    geom = make_valid(geom)
    for entity_id in spec.get("subtract_entities", []):
        geom = geom.difference(make_valid(shape(features_by_id[entity_id]["geometry"])))
    min_area = spec.get("min_part_area")
    if min_area is not None:
        parts = [g for g in getattr(geom, "geoms", [geom]) if g.geom_type == "Polygon" and g.area >= min_area]
        geom = unary_union(parts)
    return {
        "type": "Feature",
        "properties": {
            "entity_id": spec["entity_id"],
            "sovereign_id": None,
            "name": spec["name"],
            "valid_from": spec["valid_from"],
            "valid_to": spec.get("valid_to"),
            "source": source,
        },
        "geometry": mapping(geom),
    }


def _cut_out(geometry: dict, entity_ids: list[str]) -> BaseGeometry:
    """`geometry` minus the polygons of the given atlas entities. For entities OHM draws on top of another
    country's shape (Manchukuo inside China): left overlapping, the globe export keeps only one of them."""
    geom = make_valid(shape(geometry))
    for entity_id in entity_ids:
        other = json.loads((ATLAS_DIR / f"{entity_id.removeprefix('ohm:')}.geojson").read_text())
        geom = geom.difference(make_valid(shape(other["geometry"])))
    return geom


def _fill_small_holes(geom, max_hole_area: float):
    """Drops interior rings smaller than `max_hole_area` sq deg from a (Multi)Polygon."""
    polys = getattr(geom, "geoms", [geom])
    kept = [Polygon(p.exterior, [i for i in p.interiors if Polygon(i).area >= max_hole_area]) for p in polys]
    return kept[0] if len(kept) == 1 else MultiPolygon(kept)


def iter_atlas_features() -> Iterator[dict]:
    """Every atlas feature with data/overrides.yaml applied, so the
    snapshot, breakpoints and windows all agree on the corrected data."""
    overrides = load_overrides()
    validity = {o["entity_id"]: o for o in overrides.get("extend_validity", [])}
    hidden = set(overrides.get("hide", []))
    renames = {r["entity_id"]: r["name"] for r in overrides.get("rename", [])}
    cuts = {e: spec["subtract_entities"] for spec in overrides.get("cut", []) for e in spec["entity_ids"]}
    hole_fills = {e: spec["max_hole_area"] for spec in overrides.get("fill_holes", []) for e in spec["entity_ids"]}
    fills = overrides.get("fill_from_natural_earth", [])
    needed_for_subtraction = {
        e for f in fills for e in [*f.get("subtract_entities", []), *([f["from_entity"]] if "from_entity" in f else [])]
    }
    kept_for_subtraction: dict[str, dict] = {}

    for path in ATLAS_DIR.glob("*.geojson"):
        feature = json.loads(path.read_text())
        entity_id = feature["properties"].get("entity_id")
        if entity_id in needed_for_subtraction:
            kept_for_subtraction[entity_id] = feature
        if entity_id in hidden:
            continue
        if entity_id in hole_fills:
            feature["geometry"] = mapping(_fill_small_holes(shape(feature["geometry"]), hole_fills[entity_id]))
        if entity_id in renames:
            feature["properties"]["name"] = renames[entity_id]
        if entity_id in cuts:
            feature["geometry"] = mapping(_cut_out(feature["geometry"], cuts[entity_id]))
        override = validity.get(entity_id)
        if override:
            for key in ("valid_from", "valid_to"):
                if key in override:
                    feature["properties"][key] = override[key]
        yield feature

    for spec in fills:
        yield _synthetic_fill(spec, kept_for_subtraction)


def borders_at(date: str) -> list[dict]:
    """GeoJSON features from data/atlas/ whose [valid_from, valid_to) window
    contains `date` -- half-open to match the spec's window.py convention,
    so an entity that ends the day another begins doesn't show both."""
    target = parse_date(date)
    result = []
    for feature in iter_atlas_features():
        props = feature["properties"]
        valid_from = props.get("valid_from")
        valid_to = props.get("valid_to")
        if valid_from and target < parse_date(valid_from):
            continue
        if valid_to and target >= parse_date(valid_to):
            continue
        result.append(feature)
    return result


def _as_date_tuple(value: str | int | datetime.date | None) -> tuple[int, int, int] | None:
    """PyYAML auto-parses an unquoted ISO date like 1800-01-01 into a
    datetime.date; handles that plus plain strings/ints for robustness."""
    if value is None:
        return None
    if isinstance(value, datetime.date):
        return (value.year, value.month, value.day)
    if isinstance(value, int):
        return (value, 1, 1)
    return parse_date(str(value))


def conventions_at(date: str) -> list[dict]:
    """Entries from data/conventions.yaml whose interval contains `date`,
    same half-open [from, to) rule as borders_at -- for the renderer to
    apply over the raw borders (see SPEC.md's "Printed conventions")."""
    if not CONVENTIONS_PATH.exists():
        return []
    target = parse_date(date)
    areas = yaml.safe_load(CONVENTIONS_PATH.read_text()) or []
    result = []
    for area in areas:
        for interval in area["intervals"]:
            if target < _as_date_tuple(interval["from"]):
                continue
            to_tuple = _as_date_tuple(interval.get("to"))
            if to_tuple is not None and target >= to_tuple:
                continue
            result.append(
                {
                    "area": area["area"],
                    "depict": interval["depict"],
                    "label": interval.get("label"),
                    "evidence": interval.get("evidence", []),
                }
            )
    return result


def snapshot(date: str) -> dict:
    return {
        "date": date,
        "borders": borders_at(date),
        "names": [],  # TODO: data/names.csv doesn't exist yet
        "conventions": conventions_at(date),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("date", help="e.g. 1977-06-01, 1821, or -0900 for 900 BCE")
    parser.add_argument("--out", type=Path, help="write the snapshot JSON here instead of just summarizing")
    args = parser.parse_args()

    snap = snapshot(args.date)
    names = sorted(f["properties"]["name"] for f in snap["borders"])
    print(f"{args.date}: {len(names)} borders", file=sys.stderr)
    for name in names[:20]:
        print(f"  {name}", file=sys.stderr)
    if len(names) > 20:
        print(f"  ... and {len(names) - 20} more", file=sys.stderr)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(snap))
        print(f"\nWrote {args.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
