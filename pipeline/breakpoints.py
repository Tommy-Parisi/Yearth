"""M2: every border start/end becomes a dated breakpoint, scored by how
much visible area changed, with low-significance ones dropped (spec's
breakpoints.py).

Rename-breakpoints aren't included yet -- data/names.csv doesn't exist
(same caveat as snapshot.py: the spec wants names hand-checked against
period globes, not fabricated). Only border start/end events feed this
for now.

A single historical event (a decolonization day, a partition) often
changes several entities' borders on the same date, so events are
grouped by date and scored by their combined area -- otherwise the same
real-world breakpoint would show up as several separate low-score
entries instead of one visible one.

Same-name start/end pairs (one relation named "Vietnam" ending, a
different relation also named "Vietnam" starting the same date) are
OHM re-digitizing a boundary, not a real event -- nothing a player
would see change on the globe, regardless of how much the two
relations' areas happen to differ. They're matched and excluded from
scoring wherever they appear, even on a date with other, real events
(e.g. 1977-06-27 has a France/France pair alongside Djibouti's actual
independence -- without matching the France pair specifically, its
larger area would swamp Djibouti's in both the score and the tell
text). Pairs whose areas disagree by a lot (>= DATA_ERROR_RATIO -- 113
of 569 such pairs in this dataset, one as extreme as 2150x) are, on top
of that, almost certainly an OHM geometry bug rather than an ordinary
redigitization (same bug class as the Ecuador ring-assembly fix in M1)
and get written to build/breakpoints_data_errors.json for review.

Usage:
    python pipeline/breakpoints.py
    python pipeline/breakpoints.py --min-area-km2 5000
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

from pyproj import Geod
from shapely.geometry import shape

sys.path.insert(0, str(Path(__file__).parent))
from snapshot import iter_atlas_features, parse_date  # noqa: E402

GEOD = Geod(ellps="WGS84")
BUILD_DIR = Path(__file__).parent.parent / "build"

# Placeholder -- the spec leaves the visibility threshold an open question
# ("What audit threshold makes a decade playable...?" applies here too).
# 1000 km^2 is roughly Trinidad-and-Tobago-sized; tune once windows can
# actually be eyeballed on the rendered globe.
DEFAULT_MIN_AREA_KM2 = 1000.0

# Same threshold M1's audit.py already uses to flag suspect area jumps
# between adjacent decades for the same entity. Applied here to the same
# judgment call in a different shape: when one relation named "Vietnam"
# ends and another named "Vietnam" starts on the same date, a >=1.5x area
# ratio is almost certainly an OHM digitization error (we already found
# and fixed one concrete case of this class for Ecuador in M1; 113 of 569
# same-name pairs in this dataset show the same symptom, e.g. one Chile
# relation at 2150x its neighbor's area), not a real border a globe would
# ever have shown -- so these are excluded from scoring and logged for
# review rather than trusted.
DATA_ERROR_RATIO = 1.5


def geodesic_area_km2(geom) -> float:
    if geom.is_empty:
        return 0.0
    area_m2, _ = GEOD.geometry_area_perimeter(geom)
    return abs(area_m2) / 1_000_000


def collect_events() -> list[dict]:
    """One event per border start/end: {date, type, entity_id, name, area_km2}."""
    events = []
    for feature in iter_atlas_features():
        props = feature["properties"]
        try:
            area_km2 = geodesic_area_km2(shape(feature["geometry"]))
        except Exception:
            continue
        for date_field, event_type in (("valid_from", "start"), ("valid_to", "end")):
            date = props.get(date_field)
            if not date:
                continue
            events.append(
                {
                    "date": date,
                    "type": event_type,
                    "entity_id": props["entity_id"],
                    "name": props["name"],
                    "area_km2": area_km2,
                }
            )
    return events


def match_same_name_pairs(date_events: list[dict]) -> tuple[set[int], list[tuple[dict, dict, float]]]:
    """Greedily matches starts to ends with the same name (same-date,
    regardless of what else is going on that date). Returns (ids of
    events that got paired, [(start, end, area_ratio), ...] for the
    pairs). Duplicate names on one side are rare and this is a
    best-effort heuristic, not exact bookkeeping."""
    ends_by_name: dict[str, list[dict]] = defaultdict(list)
    for e in date_events:
        if e["type"] == "end":
            ends_by_name[e["name"]].append(e)

    paired_ids: set[int] = set()
    pairs: list[tuple[dict, dict, float]] = []
    for s in date_events:
        if s["type"] != "start":
            continue
        candidates = ends_by_name.get(s["name"])
        if not candidates:
            continue
        e = candidates.pop(0)
        paired_ids.add(id(s))
        paired_ids.add(id(e))
        ratio = max(s["area_km2"], e["area_km2"]) / max(min(s["area_km2"], e["area_km2"]), 1e-6)
        pairs.append((s, e, ratio))
    return paired_ids, pairs


def score_breakpoints(events: list[dict]) -> tuple[list[dict], list[dict]]:
    """Returns (breakpoints, likely_data_errors). Same-name start/end
    pairs never contribute to a date's score -- nothing visibly changed,
    so they're not what should drive significance or the tell text --
    but a date with other, real events alongside such a pair still gets
    scored by those. Pairs with a wildly mismatched area (>=
    DATA_ERROR_RATIO) are logged separately for review regardless of
    whether their date ends up visible."""
    by_date: dict[str, list[dict]] = defaultdict(list)
    for e in events:
        by_date[e["date"]].append(e)

    breakpoints = []
    data_errors = []
    for date, date_events in by_date.items():
        paired_ids, pairs = match_same_name_pairs(date_events)
        for s, e, ratio in pairs:
            if ratio >= DATA_ERROR_RATIO:
                data_errors.append({"date": date, "start": s, "end": e, "ratio": ratio})

        unpaired = [e for e in date_events if id(e) not in paired_ids]
        score_km2 = sum(e["area_km2"] for e in unpaired)
        # Unpaired events first, so the biggest *real* change leads the
        # tell text even when a same-name pair's raw area is larger.
        ordered = sorted(date_events, key=lambda e: (id(e) in paired_ids, -e["area_km2"]))
        breakpoints.append({"date": date, "score_km2": score_km2, "events": ordered})

    # Plain string sort breaks on BCE dates ("-0900" would sort after
    # "-0371", even though 900 BCE is chronologically earlier) -- sort by
    # the same parsed (year, month, day) tuple snapshot.py compares dates
    # with.
    breakpoints.sort(key=lambda bp: parse_date(bp["date"]))
    data_errors.sort(key=lambda e: parse_date(e["date"]))
    return breakpoints, data_errors


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--min-area-km2", type=float, default=DEFAULT_MIN_AREA_KM2)
    parser.add_argument("--out", type=Path, default=BUILD_DIR / "breakpoints.json")
    args = parser.parse_args()

    print("Collecting border start/end events from data/atlas/...", file=sys.stderr)
    events = collect_events()
    print(f"{len(events)} events", file=sys.stderr)

    breakpoints, data_errors = score_breakpoints(events)
    visible = [bp for bp in breakpoints if bp["score_km2"] >= args.min_area_km2]
    print(
        f"{len(breakpoints)} distinct dates -> {len(visible)} pass the "
        f">= {args.min_area_km2:,.0f} km^2 visibility threshold "
        f"({len(data_errors)} same-name pairs flagged as likely data errors)",
        file=sys.stderr,
    )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"min_area_km2": args.min_area_km2, "breakpoints": visible}, indent=2))
    print(f"Wrote {args.out}", file=sys.stderr)

    errors_path = BUILD_DIR / "breakpoints_data_errors.json"
    errors_path.write_text(json.dumps(data_errors, indent=2))
    print(f"Wrote {errors_path} ({len(data_errors)} entries for review)", file=sys.stderr)


if __name__ == "__main__":
    main()
