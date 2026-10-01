"""Assembles OSM/OHM multipolygon relation members into correct rings.

osm2geojson's ring-stitcher doesn't recognize a way that's already a
closed loop on its own (first point == last point, e.g. a remote
island like the Galapagos) as a complete, independent ring. When the
*other* ways in the relation don't close exactly (a common, minor gap
in historical boundary mapping), it bridges the gap straight through
that island way instead — producing one "valid" polygon that swallows
the entire ocean between the mainland and the island. Ecuador's OHM
relation for ~1970-2010 does exactly this, inflating its area ~4x.

This is the standard, well-understood OSM multipolygon assembly
algorithm (match way endpoints until rings close), just careful about
that one edge case osm2geojson misses.
"""

from __future__ import annotations

Point = tuple[float, float]


def _way_points(member: dict) -> list[Point]:
    return [(p["lon"], p["lat"]) for p in member.get("geometry", []) if "lon" in p and "lat" in p]


def assemble_rings(ways: list[list[Point]], close_gap_tolerance_deg: float = 0.01) -> list[list[Point]]:
    """Chains way segments into closed rings.

    A way that's already self-closed becomes its own ring immediately,
    rather than being offered up as a bridge candidate for other ways.
    The rest are greedily chained by matching either endpoint. A chain
    that ends up short of closing by less than `close_gap_tolerance_deg`
    (~1km at the equator) is force-closed — small gaps are a known,
    common issue in historical boundary mapping, not a reason to
    discard the whole ring.
    """
    rings: list[list[Point]] = []
    open_ways: list[list[Point]] = []

    for w in ways:
        if len(w) < 2:
            continue
        if w[0] == w[-1]:
            rings.append(w)
        else:
            open_ways.append(list(w))

    while open_ways:
        current = open_ways.pop(0)
        changed = True
        while current[0] != current[-1] and changed:
            changed = False
            for i, w in enumerate(open_ways):
                if w[0] == current[-1]:
                    current = current + w[1:]
                elif w[-1] == current[-1]:
                    current = current + list(reversed(w))[1:]
                elif w[-1] == current[0]:
                    current = w[:-1] + current
                elif w[0] == current[0]:
                    current = list(reversed(w))[:-1] + current
                else:
                    continue
                open_ways.pop(i)
                changed = True
                break

        if current[0] != current[-1]:
            gap = max(abs(current[0][0] - current[-1][0]), abs(current[0][1] - current[-1][1]))
            if gap <= close_gap_tolerance_deg:
                current.append(current[0])
        rings.append(current)

    return rings


def relation_to_polygons(members: list[dict]) -> tuple[list[list[Point]], list[list[Point]]]:
    """Returns (outer_rings, inner_rings) for a relation's members."""
    outer_ways = [_way_points(m) for m in members if m.get("role") == "outer" and m.get("type") == "way"]
    inner_ways = [_way_points(m) for m in members if m.get("role") == "inner" and m.get("type") == "way"]
    return assemble_rings(outer_ways), assemble_rings(inner_ways)
