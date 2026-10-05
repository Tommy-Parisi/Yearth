"""Undefined / provisional / disputed borders -> dashed lines (see
data/undefined_borders.yaml for the entries and their sources).

Two kinds, both applied after clipping to land:

* `undefined_region`: land no OHM entity covers because the border was never
  drawn (Arabia's Empty Quarter). It is split among the bordering entities,
  each piece going to its nearest owner (a Voronoi split seeded along the
  edges the owners share with the gap), and the lines where different owners'
  pieces meet become dashed.
* `dashed_line`: the shared boundary between two named groups of entities.

Returns the new features plus the dashed lines as GeoJSON line features.
"""

from __future__ import annotations

import fnmatch
from functools import lru_cache
from pathlib import Path

import shapely
import yaml
from shapely.geometry import MultiPoint, box, mapping, shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from snapshot import parse_date, _as_date_tuple  # noqa: E402

UNDEFINED_PATH = Path(__file__).parent.parent / "data" / "undefined_borders.yaml"

MIN_REGION_GAP_SQ_DEG = 0.3  # smaller uncovered bits are left to land.fill_slivers
SEED_SPACING_DEG = 0.1  # spacing of Voronoi seeds along a gap's edge
TOUCH_TOLERANCE_DEG = 0.05  # how close an owner must be to count as bordering a gap


@lru_cache(maxsize=1)
def load_entries() -> list[dict]:
    return yaml.safe_load(UNDEFINED_PATH.read_text()) or []


def entries_at(date: str) -> list[dict]:
    target = parse_date(date)
    out = []
    for e in load_entries():
        if target < _as_date_tuple(e["from"]):
            continue
        to = _as_date_tuple(e.get("to"))
        if to is not None and target >= to:
            continue
        out.append(e)
    return out


def _matches(name: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatchcase(name, p) for p in patterns)


def split_gap(gap: BaseGeometry, owners: dict[int, BaseGeometry]) -> dict[int, BaseGeometry]:
    """Splits `gap` among `owners` (index -> geometry): each point of the gap
    goes to the nearest owner along the gap's own edge."""
    near = {i: g for i, g in owners.items() if g.distance(gap) <= TOUCH_TOLERANCE_DEG}
    if len(near) <= 1:
        return {next(iter(near)): gap} if near else {}

    seeds, labels = [], []
    boundary = shapely.segmentize(gap.boundary, SEED_SPACING_DEG)
    for line in shapely.get_parts(boundary):
        for x, y in line.coords:
            p = shapely.Point(x, y)
            dists = {i: g.distance(p) for i, g in near.items()}
            i = min(dists, key=dists.get)
            if dists[i] <= TOUCH_TOLERANCE_DEG:  # seed only edges that touch an owner
                seeds.append((x, y))
                labels.append(i)
    if len({*labels}) <= 1:
        return {labels[0]: gap} if labels else {}

    cells = shapely.get_parts(shapely.voronoi_polygons(MultiPoint(seeds), extend_to=gap.envelope.buffer(2)))
    tree = shapely.STRtree(cells)
    cell_for_seed = {}
    for (x, y), label in zip(seeds, labels):
        pt = shapely.Point(x, y)
        for idx in tree.query(pt, predicate="intersects"):
            cell_for_seed.setdefault(label, []).append(cells[idx])
            break
    pieces = {}
    for label, cs in cell_for_seed.items():
        piece = unary_union(cs).intersection(gap)
        if not piece.is_empty:
            pieces[label] = piece
    return pieces


def _line_features(geom: BaseGeometry, entry: dict) -> list[dict]:
    lines = [g for g in shapely.get_parts(shapely.line_merge(geom)) if g.geom_type == "LineString" and g.length > 0.01]
    return [
        {"type": "Feature", "properties": {"id": entry["id"], "label": entry["label"]}, "geometry": mapping(g)}
        for g in lines
    ]


def apply_undefined(features: list[dict], date: str, land: BaseGeometry) -> tuple[list[dict], list[dict]]:
    entries = entries_at(date)
    if not entries or not features:
        return features, []

    geoms = [shape(f["geometry"]) for f in features]
    dashed: list[dict] = []

    for entry in (e for e in entries if e["kind"] == "undefined_region"):
        uncovered = land.difference(unary_union(geoms))
        for region in entry["regions"]:
            for part in shapely.get_parts(uncovered.intersection(box(*region))):
                if part.geom_type != "Polygon" or part.area < MIN_REGION_GAP_SQ_DEG:
                    continue
                pieces = split_gap(part, dict(enumerate(geoms)))
                cuts = []
                items = list(pieces.items())
                for a in range(len(items)):
                    for b in range(a + 1, len(items)):
                        cuts.append(items[a][1].boundary.intersection(items[b][1].boundary))
                for i, piece in pieces.items():
                    geoms[i] = unary_union([geoms[i], piece])
                dashed += _line_features(unary_union(cuts), entry) if cuts else []

    for entry in (e for e in entries if e["kind"] == "dashed_line"):
        side_a = [g for f, g in zip(features, geoms) if _matches(f["properties"]["name"], entry["between"][0])]
        side_b = [g for f, g in zip(features, geoms) if _matches(f["properties"]["name"], entry["between"][1])]
        if not side_a or not side_b:
            continue
        a, b = unary_union(side_a), unary_union(side_b)
        shared = a.boundary.intersection(b.buffer(TOUCH_TOLERANCE_DEG))
        if not shared.is_empty:
            dashed += _line_features(shared, entry)

    out = [{**f, "geometry": mapping(shapely.make_valid(g))} for f, g in zip(features, geoms)]
    return out, dashed
