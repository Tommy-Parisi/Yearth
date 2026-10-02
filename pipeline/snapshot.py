"""M2: borders + names + conventions as of a date (spec's snapshot.py).

Right now this only does borders -- data/names.csv and data/conventions.yaml
don't exist yet (the spec wants names hand-checked against period globes and
conventions cited from 3+ printed globe scans per interval; neither is
something to fabricate). snapshot() returns an empty names/conventions list
so breakpoints.py and window.py have a stable shape to build against now,
and so this file doesn't need a rewrite once those land -- just real data in
the lists.

Usage:
    python pipeline/snapshot.py 1977-06-01
    python pipeline/snapshot.py 1977-06-01 --out build/snapshot_1977-06-01.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path

ATLAS_DIR = Path(__file__).parent.parent / "data" / "atlas"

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


def iter_atlas_features() -> Iterator[dict]:
    for path in ATLAS_DIR.glob("*.geojson"):
        yield json.loads(path.read_text())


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


def snapshot(date: str) -> dict:
    return {
        "date": date,
        "borders": borders_at(date),
        "names": [],  # TODO: data/names.csv doesn't exist yet
        "conventions": [],  # TODO: data/conventions.yaml doesn't exist yet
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
