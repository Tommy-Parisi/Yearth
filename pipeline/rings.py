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

A handful of relations (large countries with heavily-edited historical
boundaries) have 1,000-2,500 member ways. The first version of this
chained ways by scanning the *entire* remaining open_ways list for each
step and rebuilding the chain with `current + w[1:]` list concatenation
— O(ways) per step and O(points-so-far) per concatenation, so a
2,500-way relation did on the order of points^2 work. On the real
fetched data that meant single relations taking minutes, enough that a
full license_filter.py run over all ~4,100 relations was projected at
~20 hours before being killed. This version indexes ways by endpoint in
a dict (so each step looks up only the handful of ways sharing that
exact endpoint, not every remaining way) and grows each chain with a
deque (O(1) amortized append/appendleft instead of full-list rebuilds).
Output is identical to the original algorithm; only the complexity
changed.
"""

from __future__ import annotations

from collections import deque

Point = tuple[float, float]


def _way_points(member: dict) -> list[Point]:
    return [(p["lon"], p["lat"]) for p in member.get("geometry", []) if "lon" in p and "lat" in p]


def assemble_rings(ways: list[list[Point]], close_gap_tolerance_deg: float = 0.25) -> list[list[Point]]:
    """Chains way segments into closed rings.

    A way that's already self-closed becomes its own ring immediately,
    rather than being offered up as a bridge candidate for other ways.
    The rest are greedily chained by matching either endpoint. A chain
    that ends up short of closing by less than `close_gap_tolerance_deg`
    (~28km at the equator) is force-closed — small gaps are a known,
    common issue in historical boundary mapping, not a reason to
    discard the whole ring. The tolerance was 0.01 (~1km) originally, but
    Argentina's and Chile's mainland rings both stop 0.136 degrees short
    of closing; with the tight tolerance they were silently dropped,
    leaving only their island rings (Chile rendered as two circles, and
    Argentina as a single dot).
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

    n = len(open_ways)
    used = [False] * n
    endpoint_index: dict[Point, list[int]] = {}
    for i, w in enumerate(open_ways):
        endpoint_index.setdefault(w[0], []).append(i)
        endpoint_index.setdefault(w[-1], []).append(i)

    def find_unused_at(point: Point) -> int | None:
        for i in endpoint_index.get(point, ()):
            if not used[i]:
                return i
        return None

    for start_i in range(n):
        if used[start_i]:
            continue
        used[start_i] = True
        chain: deque[Point] = deque(open_ways[start_i])

        changed = True
        while chain[0] != chain[-1] and changed:
            changed = False

            j = find_unused_at(chain[-1])
            if j is not None:
                w = open_ways[j]
                used[j] = True
                if w[0] == chain[-1]:
                    chain.extend(w[1:])
                else:  # w[-1] == chain[-1]
                    chain.extend(reversed(w[:-1]))
                changed = True
                continue

            j = find_unused_at(chain[0])
            if j is not None:
                w = open_ways[j]
                used[j] = True
                if w[-1] == chain[0]:
                    chain.extendleft(reversed(w[:-1]))
                else:  # w[0] == chain[0]
                    chain.extendleft(w[1:])
                changed = True
                continue

        current = list(chain)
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
