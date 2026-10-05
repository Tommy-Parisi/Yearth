"""M2: date -> [from, to) window + bounding tells (spec's window.py).

For a render date, finds the nearest breakpoint on each side from
build/breakpoints.json (run pipeline/breakpoints.py first) -- that pair
is the window a player needs to guess inside, and each bounding
breakpoint becomes a tell for the reveal screen.

Tell text is generated, not hand-written: a breakpoint with exactly one
entity ending and one starting on the same date (the common case --
independence, a rename, a succession) reads as "{old} becomes {new}".
Anything messier (multiple simultaneous changes, or a change with no
obvious counterpart) falls back to a plainer "{name} appears/ends".

Usage:
    python pipeline/breakpoints.py   # build build/breakpoints.json first
    python pipeline/window.py 1977-06-01
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from snapshot import parse_date  # noqa: E402

BUILD_DIR = Path(__file__).parent.parent / "build"
BREAKPOINTS_PATH = BUILD_DIR / "breakpoints.json"


def load_breakpoints() -> list[dict]:
    if not BREAKPOINTS_PATH.exists():
        raise RuntimeError(f"{BREAKPOINTS_PATH} not found -- run pipeline/breakpoints.py first")
    return json.loads(BREAKPOINTS_PATH.read_text())["breakpoints"]


def describe_breakpoint(bp: dict) -> str:
    starts = [e for e in bp["events"] if e["type"] == "start"]
    ends = [e for e in bp["events"] if e["type"] == "end"]

    if len(starts) == 1 and len(ends) == 1:
        return f"{ends[0]['name']} becomes {starts[0]['name']}"
    if len(starts) == 1 and not ends:
        return f"{starts[0]['name']} appears"
    if len(ends) == 1 and not starts:
        return f"{ends[0]['name']} ends"

    lead = bp["events"][0]  # already sorted by -area_km2 in breakpoints.py
    verb = "appears" if lead["type"] == "start" else "ends"
    extra = len(bp["events"]) - 1
    suffix = f" (+{extra} more change{'s' if extra != 1 else ''})" if extra else ""
    return f"{lead['name']} {verb}{suffix}"


def window_for(render_date: str, breakpoints: list[dict]) -> dict:
    target = parse_date(render_date)
    before = [bp for bp in breakpoints if parse_date(bp["date"]) <= target]
    after = [bp for bp in breakpoints if parse_date(bp["date"]) > target]

    lower = max(before, key=lambda bp: parse_date(bp["date"])) if before else None
    upper = min(after, key=lambda bp: parse_date(bp["date"])) if after else None

    tells = []
    for bp in (lower, upper):
        if bp is not None:
            tells.append({"date": bp["date"], "text": describe_breakpoint(bp), "entity": bp["events"][0]["entity_id"]})

    return {
        "render_date": render_date,
        "window": {"from": lower["date"] if lower else None, "to": upper["date"] if upper else None},
        "tells": tells,
    }


MIN_YEAR = 1800  # mirror of web/src/lib/game/logic.ts


def accepted_years(window: dict, max_year: int = 2100) -> tuple[int, int]:
    """The years a player can name and win with. Mirrors validYearRange in
    web/src/lib/game/logic.ts: the window is [from, to), so the last accepted year is the
    one before `to`'s year, and never earlier than `from`'s year."""
    first = parse_date(window["from"])[0] if window["from"] else MIN_YEAR
    last = max(first, parse_date(window["to"])[0] - 1) if window["to"] else max_year
    return first, last


def render_year_is_accepted(render_date: str, window: dict) -> bool:
    """A globe drawn at 1991-01-01 must not be marked wrong for the guess '1991'."""
    first, last = accepted_years(window)
    return first <= parse_date(render_date)[0] <= last


def pick_render_date(window: dict) -> str:
    """The middle of the part of the window that falls inside the accepted years, so the
    globe's own year always counts as correct (and the date isn't hugging a breakpoint)."""
    from datetime import date as _date

    first, last = accepted_years(window)
    lo = _date(*parse_date(window["from"])) if window["from"] else _date(first, 1, 1)
    hi = _date(*parse_date(window["to"])) if window["to"] else _date(last, 12, 31)
    lo = max(lo, _date(first, 1, 1))
    hi = min(hi, _date(last, 12, 31))
    mid = lo + (hi - lo) / 2
    return mid.isoformat()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("render_date", help="e.g. 1977-06-01")
    args = parser.parse_args()

    breakpoints = load_breakpoints()
    result = window_for(args.render_date, breakpoints)
    result["accepted_years"] = list(accepted_years(result["window"]))
    result["render_year_accepted"] = render_year_is_accepted(args.render_date, result["window"])
    if not result["render_year_accepted"]:
        result["suggested_render_date"] = pick_render_date(result["window"])
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
