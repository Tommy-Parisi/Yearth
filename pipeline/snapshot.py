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

ATLAS_DIR = Path(__file__).parent.parent / "data" / "atlas"
CONVENTIONS_PATH = Path(__file__).parent.parent / "data" / "conventions.yaml"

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
