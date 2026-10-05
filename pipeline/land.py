"""Clips atlas borders to Natural Earth land and closes thin gaps between
neighbors (spec: coastlines come from Natural Earth, not OHM).

OHM country relations aren't land-only. Many include territorial waters or
whole-archipelago outlines: the Maldives as one big polygon covering the sea
between its atoms, Ecuador's border swallowing the ocean out to the
Galapagos, Canada's covering Hudson Bay and the Great Lakes. Intersecting
with the union of Natural Earth's modern countries (which leaves out the
sea and the large lakes) gives a printed-globe look.

Neighboring relations also rarely share nodes exactly, so a hairline of
uncovered land can run along a border (China/Mongolia is the obvious one).
Those slivers get absorbed by the neighbor they share the most boundary
with. Large uncovered areas are real data gaps and are deliberately left
empty rather than guessed at.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import geopandas as gpd
import shapely
from shapely.geometry import mapping, shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

NE_COUNTRIES_ZIP = Path(__file__).parent.parent / "data" / "raw" / "natural_earth" / "ne_50m_admin_0_countries.zip"

# An uncovered patch counts as a border sliver when it is thin (mean width
# under this many degrees, ~25 km) and not huge.
SLIVER_MAX_WIDTH_DEG = 0.25
SLIVER_MAX_AREA_SQ_DEG = 20.0
# Gap-neighbor matching tolerance: slivers sit a hair off the border.
TOUCH_TOLERANCE_DEG = 0.02


@lru_cache(maxsize=1)
def load_land() -> BaseGeometry:
    countries = gpd.read_file(f"zip://{NE_COUNTRIES_ZIP}")
    return shapely.make_valid(unary_union(countries.geometry.values))


def _polygonal(geom: BaseGeometry) -> BaseGeometry | None:
    """Keeps only the areal parts (intersections can emit stray lines/points)."""
    if geom.is_empty:
        return None
    if geom.geom_type in ("Polygon", "MultiPolygon"):
        return geom
    parts = [g for g in getattr(geom, "geoms", []) if g.geom_type in ("Polygon", "MultiPolygon")]
    return unary_union(parts) if parts else None


def clip_to_land(features: list[dict], land: BaseGeometry | None = None) -> list[dict]:
    """Intersects every feature with `land`; drops features left with no area."""
    land = land if land is not None else load_land()
    out = []
    for f in features:
        geom = shapely.make_valid(shape(f["geometry"]))
        clipped = _polygonal(geom.intersection(land))
        if clipped is None:
            continue
        out.append({**f, "geometry": mapping(clipped)})
    return out


def _is_sliver(part: BaseGeometry) -> bool:
    if part.area > SLIVER_MAX_AREA_SQ_DEG or part.length == 0:
        return False
    return 2 * part.area / part.length < SLIVER_MAX_WIDTH_DEG


def fill_slivers(features: list[dict], land: BaseGeometry | None = None) -> list[dict]:
    """Merges thin uncovered land (the hairline between neighbors) into the
    adjacent feature that shares the longest boundary with it."""
    land = land if land is not None else load_land()
    if not features:
        return features
    geoms = [shape(f["geometry"]) for f in features]
    uncovered = land.difference(unary_union(geoms))
    additions: dict[int, list[BaseGeometry]] = {}

    for part in shapely.get_parts(uncovered):
        if part.is_empty or not _is_sliver(part):
            continue
        halo = part.buffer(TOUCH_TOLERANCE_DEG)
        best, best_len = None, 0.0
        for i, g in enumerate(geoms):
            if not g.intersects(halo):
                continue
            shared = g.boundary.intersection(halo).length
            if shared > best_len:
                best, best_len = i, shared
        if best is not None:
            additions.setdefault(best, []).append(part)

    out = []
    for i, f in enumerate(features):
        if i in additions:
            merged = _polygonal(unary_union([geoms[i], *additions[i]]))
            out.append({**f, "geometry": mapping(merged)})
        else:
            out.append(f)
    return out


def natural_earth_geometry(names: list[str]) -> BaseGeometry:
    """Union of today's Natural Earth outlines for the named countries."""
    countries = gpd.read_file(f"zip://{NE_COUNTRIES_ZIP}")
    picked = countries[countries["NAME"].isin(names)]
    missing = set(names) - set(picked["NAME"])
    if missing:
        raise ValueError(f"not in Natural Earth: {sorted(missing)}")
    return shapely.make_valid(unary_union(picked.geometry.values))


OVERLAP_MIN_AREA_SQ_DEG = 1e-7  # ignore floating-point dust where polygons merely touch
# Only features this small are treated as enclaves. Larger overlaps are real structure in the
# data (French Equatorial Africa is drawn over its own member colonies; some entities have two
# versions active at once) and are left to mapshaper exactly as before.
ENCLAVE_MAX_AREA_SQ_DEG = 0.5
ENCLAVE_MIN_COVERED = 0.5  # share of the small feature that must sit inside the other one


def resolve_overlaps(features: list[dict]) -> list[dict]:
    """A microstate or enclave drawn on top of its neighbor (Monaco in France) keeps its
    area, and it is cut out of the neighbor. Left to mapshaper's -clean the overlap can come
    back as an inverted ring, and d3 reads an inverted ring as "everything except this
    shape", painting the whole ocean (Monaco at 1947-12-30 did exactly that)."""
    geoms = [shape(f["geometry"]) for f in features]
    areas = [g.area for g in geoms]
    tree = shapely.STRtree(geoms)
    cuts: dict[int, list[BaseGeometry]] = {}
    for i, g in enumerate(geoms):
        for j in tree.query(g):
            j = int(j)
            # handle each pair once; the larger of the two (ties: higher index) is the one that gets cut
            if j == i or (areas[j], j) <= (areas[i], i) or areas[i] > ENCLAVE_MAX_AREA_SQ_DEG:
                continue
            overlap = g.intersection(geoms[j])
            if overlap.area > OVERLAP_MIN_AREA_SQ_DEG and overlap.area >= ENCLAVE_MIN_COVERED * areas[i]:
                cuts.setdefault(j, []).append(overlap)
    if not cuts:
        return features
    out = []
    for i, f in enumerate(features):
        if i in cuts:
            remaining = _polygonal(geoms[i].difference(unary_union(cuts[i])))
            if remaining is None:
                continue
            out.append({**f, "geometry": mapping(remaining)})
        else:
            out.append(f)
    return out


def antarctica_feature() -> dict:
    """Antarctica is on every globe, whatever the date. OHM has no
    admin_level=2 entity for it (claims are suspended by the Antarctic
    Treaty), so it comes straight from Natural Earth, undated."""
    countries = gpd.read_file(f"zip://{NE_COUNTRIES_ZIP}")
    geom = countries[countries["NAME"] == "Antarctica"].geometry.iloc[0]
    return {
        "type": "Feature",
        "properties": {
            "entity_id": "ne:antarctica",
            "sovereign_id": None,
            "name": "Antarctica",
            "valid_from": None,
            "valid_to": None,
            "source": "https://www.naturalearthdata.com/",
        },
        "geometry": mapping(geom),
    }


def prepare_for_globe(
    features: list[dict], date: str | None = None, land: BaseGeometry | None = None, clipped: bool = False
) -> tuple[list[dict], list[dict]]:
    """Clip, close border gaps, add Antarctica. Returns (country features,
    dashed-line features for undefined/disputed borders as of `date`)."""
    from undefined import apply_undefined  # local: undefined.py imports snapshot

    land = land if land is not None else load_land()
    # `clipped=True` means the caller already clipped each feature to land (FeatureCache does this
    # once per feature, since the clip doesn't depend on the date) and it need not be repeated.
    to_fill = features if clipped else clip_to_land(features, land)
    dashed: list[dict] = []
    if date is not None:
        to_fill, dashed = apply_undefined(to_fill, date, land)
    # Antarctica is added after the fill step: no OHM entity covers it, so
    # it would otherwise stay "uncovered" (and is far too big to count as a sliver anyway).
    return [*resolve_overlaps(fill_slivers(to_fill, land)), antarctica_feature()], dashed
