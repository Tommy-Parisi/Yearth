"""Checks the exported puzzle set against the schedule (spec step 7: fail the build on a bad puzzle).

For every scheduled puzzle: the files exist; the sealed answer decodes and agrees with the schedule;
the globe's own year is an accepted answer; the globe fits the size budget; no name a player can
hover reveals a year; and no globe file is left over that nothing refers to.

Usage:
    python pipeline/validate_puzzles.py
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from seal import globe_id, unseal  # noqa: E402
from window import render_year_is_accepted  # noqa: E402

ROOT = Path(__file__).parent.parent
PUBLIC = ROOT / "web" / "public"
SIZE_BUDGET_KB = 300
DIGITS = re.compile(r"\d")

# One node call reads every globe's names (the topology is arcs, not plain GeoJSON).
NAMES_JS = """
import { readFileSync } from 'node:fs';
const out = {};
for (const f of process.argv.slice(1)) {
  const t = JSON.parse(readFileSync(f, 'utf8'));
  out[f] = t.objects.countries.geometries.map((g) => g.properties?.name ?? '');
}
console.log(JSON.stringify(out));
"""


def check() -> list[str]:
    problems: list[str] = []
    schedule = json.loads((ROOT / "build" / "schedule.json").read_text())
    entries = schedule["daily"] + schedule["practice"]
    referenced: set[str] = set()
    globes: dict[str, str] = {}

    for e in entries:
        n = e["n"]
        puzzle_path = PUBLIC / "puzzles" / f"{n}.json"
        if not puzzle_path.exists():
            problems.append(f"#{n}: puzzle file missing")
            continue
        puzzle = json.loads(puzzle_path.read_text())
        if set(puzzle) != {"n", "sealed", "globe", "undefined_borders"}:
            problems.append(f"#{n}: unexpected keys {sorted(puzzle)} (the answer must stay sealed)")
        answer = unseal(puzzle["sealed"], puzzle["n"])
        if answer["render_date"] != e["render_date"]:
            problems.append(f"#{n}: sealed date {answer['render_date']} != scheduled {e['render_date']}")
        if not render_year_is_accepted(answer["render_date"], answer["window"]):
            problems.append(f"#{n}: the globe's own year isn't an accepted answer")
        expected_stem = globe_id(e["render_date"])
        if puzzle["globe"] != f"/globes/{expected_stem}.topo.json":
            problems.append(f"#{n}: globe path {puzzle['globe']} isn't the opaque id for its date")
        globe = PUBLIC / puzzle["globe"].lstrip("/")
        dashed = PUBLIC / puzzle["undefined_borders"].lstrip("/")
        referenced |= {globe.name, dashed.name}
        for path in (globe, dashed):
            if not path.exists():
                problems.append(f"#{n}: {path.name} missing")
        if globe.exists():
            kb = globe.stat().st_size / 1024
            globes[str(globe)] = f"#{n}"
            if kb > SIZE_BUDGET_KB:
                problems.append(f"#{n}: globe is {kb:.0f} KB, over the {SIZE_BUDGET_KB} KB budget")

    if globes:
        names = json.loads(
            subprocess.run(["node", "--input-type=module", "-e", NAMES_JS, *globes], cwd=ROOT / "web", capture_output=True, text=True, check=True).stdout
        )
        for path, label in globes.items():
            bad = sorted({n for n in names[path] if DIGITS.search(n) or not n})
            if bad:
                problems.append(f"{label}: names with a digit or no name: {bad}")

    stale = sorted(p.name for p in (PUBLIC / "globes").glob("*") if p.name not in referenced)
    if stale:
        problems.append(f"{len(stale)} globe file(s) nothing refers to: {stale[:4]}{'...' if len(stale) > 4 else ''}")
    extra = sorted(p.name for p in (PUBLIC / "puzzles").glob("*.json") if int(p.stem) not in {e["n"] for e in entries})
    if extra:
        problems.append(f"puzzle file(s) not in the schedule: {extra}")
    return problems


def main() -> None:
    problems = check()
    schedule = json.loads((ROOT / "build" / "schedule.json").read_text())
    total = len(schedule["daily"]) + len(schedule["practice"])
    if problems:
        print(f"{len(problems)} problem(s) across {total} puzzles:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        sys.exit(1)
    print(f"all {total} puzzles OK", file=sys.stderr)


if __name__ == "__main__":
    main()
