"""Proposes data/overrides.yaml fixes for "handoff" gaps found by gaps.py --events.

A handoff gap is a hole where one entity ends and its successor starts later, with nothing
covering the interval (Russia for 29 days in 1917, France for 256 days in 1944-45, a country that
OHM ends on "1897" and its successor starts on "1898"). The fix is to extend the predecessor to the
day the successor starts. This only proposes one when the evidence is unambiguous:

  * a predecessor whose valid_to is exactly the gap's first day, whose polygon reaches the hole;
  * a successor whose valid_from is exactly the gap's last day, whose polygon CONTAINS the hole's
    location (so extending the predecessor really does close it, instead of overlapping nothing).

It writes nothing: it prints proposals as ready-to-paste YAML for a human to review, because a
wrong extension would silently paint one country over another.

Usage:
    python pipeline/suggest_fixes.py build/gaps_events_pre1946.json
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import shapely
from shapely.geometry import Point, shape

sys.path.insert(0, str(Path(__file__).parent))
from snapshot import iter_atlas_features, parse_date  # noqa: E402

MIN_AREA_SQ_DEG = 2.0  # smaller holes are islands/specks; not worth a hand fix
MAX_DAYS = 2000  # longer "gaps" are unclaimed territory, not a missing handoff
REACH_DEG = 0.6  # the predecessor must come this close to the hole's center


def _day(s: str) -> date:
    return date(*parse_date(s))


def propose(gaps: list[dict]) -> list[dict]:
    wanted = [
        g
        for g in gaps
        if g["to"]
        and g["area_sq_deg"] >= MIN_AREA_SQ_DEG
        and (_day(g["to"]) - _day(g["from"])).days <= MAX_DAYS
        and g["from"] != "1886-01-01"  # open at the start of the scan: there is no predecessor
    ]
    ends = {parse_date(g["from"]) for g in wanted}
    starts = {parse_date(g["to"]) for g in wanted}

    preds, succs = [], []
    for f in iter_atlas_features():
        props = f["properties"]
        vt = parse_date(props["valid_to"]) if props.get("valid_to") else None
        vf = parse_date(props["valid_from"]) if props.get("valid_from") else None
        if vt in ends:
            preds.append((vt, props, shapely.make_valid(shape(f["geometry"]))))
        if vf in starts:
            succs.append((vf, props, shapely.make_valid(shape(f["geometry"]))))

    out = []
    for g in wanted:
        center = Point(g["lon"], g["lat"])
        end, start = parse_date(g["from"]), parse_date(g["to"])
        before = [(p, geom) for vt, p, geom in preds if vt == end and geom.distance(center) <= REACH_DEG]
        after = [(p, geom) for vf, p, geom in succs if vf == start and geom.contains(center)]
        if not before or not after:
            continue
        # prefer the predecessor that actually contains the hole, then the nearest
        before.sort(key=lambda pg: (not pg[1].contains(center), pg[1].distance(center)))
        pred = before[0][0]
        out.append(
            {
                "entity_id": pred["entity_id"],
                "name": pred["name"],
                "ends": g["from"],
                "extend_to": g["to"],
                "area_sq_deg": g["area_sq_deg"],
                "where": f"({g['lon']}, {g['lat']})",
                "successor": after[0][0]["name"],
            }
        )
    # one entity may close several holes with the same dates; keep one proposal per (entity, new end)
    seen, unique = set(), []
    for p in sorted(out, key=lambda p: -p["area_sq_deg"]):
        key = (p["entity_id"], p["extend_to"])
        if key not in seen:
            seen.add(key)
            unique.append(p)
    return unique


# Pairs reviewed by hand where the successor is the same territory under a new name, so extending the
# predecessor is accurate even though the names differ and the gap is long.
REVIEWED_OK = {
    "ohm:2863618",  # German East Africa -> Tanganyika Territory (occupied, then mandated: same land)
    "ohm:2696300",  # French State -> France (Vichy to the Provisional Government, Aug 1944 - Apr 1945)
    "ohm:2690837",  # Italian Tripolitania -> Italian Libya (year-precision: ends 1933, successor 1934)
    "ohm:2698261",  # Province of Mozambique -> State of Eastern Africa (year-precision)
    "ohm:2698262",  # State of Eastern Africa -> Province of Mozambique (year-precision)
    "ohm:2863628",  # Province of Mozambique -> Colony of Mozambique (year-precision)
}
SHORT_INTERREGNUM_DAYS = 60
SAFE_GAP_MAX_YEARS = 5  # same-name handoffs only; a polity that "ends" and "restarts" 5+ years apart is suspect


def _norm(name: str) -> str:
    return " ".join(name.lower().split())


def classify(p: dict) -> tuple[bool, str]:
    """(accept, reason). Conservative: only handoffs that cannot paint one country over another."""
    days = (_day(p["extend_to"]) - _day(p["ends"])).days
    if p["entity_id"] in REVIEWED_OK:
        return True, "reviewed"
    if _norm(p["name"]) == _norm(p["successor"]):
        return (days <= SAFE_GAP_MAX_YEARS * 366), "same polity"
    if days <= SHORT_INTERREGNUM_DAYS:
        return True, f"short interregnum ({days}d)"
    return False, f"different successor after {days}d: genuine upheaval, left to the scheduler to avoid"


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    only_safe = "--safe" in sys.argv
    gaps = [g for path in args for g in json.loads(Path(path).read_text())]
    proposals = propose(gaps)
    verdicts = [(p, *classify(p)) for p in proposals]
    print(f"# {len(proposals)} proposals from {len(gaps)} gaps; {sum(1 for _, ok, _ in verdicts if ok)} safe", file=sys.stderr)
    for p, ok, why in verdicts:
        if not ok:
            print(f"# REJECTED {p['name']} ({p['ends']} -> {p['extend_to']}, {p['area_sq_deg']} sq deg): {why}", file=sys.stderr)
    for p, ok, _ in verdicts:
        if only_safe and not ok:
            continue
        print(
            f'  - entity_id: "{p["entity_id"]}"          # {p["name"]}, ends {p["ends"]}; '
            f'successor {p["successor"]} starts {p["extend_to"]} ({p["area_sq_deg"]} sq deg at {p["where"]})\n'
            f'    valid_to: "{p["extend_to"]}"'
        )


if __name__ == "__main__":
    main()
