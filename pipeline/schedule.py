"""Picks which globe goes on which day (spec's schedule.py), then exports them.

Every puzzle is one window: the stretch between two consecutive visible border changes
(breakpoints). So the supply of possible puzzles is the number of windows, and the scheduler
chooses among them under the spec's constraints:

* eligible only if the render date has no hole in the data (gaps.py) and both bounding
  changes are big enough to be a fair tell (MIN_TELL_KM2);
* accepted answer spans 1 to 15 years (a globe's own year always counts, see window.py);
* difficulty bump: weekdays need a window at least WEEKDAY_MIN_DAYS wide, weekends may be
  narrower, so the hardest puzzles land on Saturday and Sunday;
* no two puzzles within 7 days of each other may share an accepted year, and no accepted year
  is used more than MAX_PER_YEAR times overall;
* weighted toward the older eras, where antique globes are most collected.

The choice is deterministic from SEED, so any day's puzzle can be regenerated exactly.
A second pool of PRACTICE puzzles, never used as a daily, feeds Practice mode so it can't
spoil an upcoming day.

Usage:
    python pipeline/schedule.py --launch 2026-10-12                 # plan only: 15 practice + as many dailies as fit
    python pipeline/schedule.py --launch 2026-10-12 --export        # ...and build every globe
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from snapshot import parse_date  # noqa: E402
from window import accepted_years, pick_render_date, render_year_is_accepted, window_for  # noqa: E402

ROOT = Path(__file__).parent.parent
BREAKPOINTS_PATH = ROOT / "build" / "breakpoints.json"
# gaps.py --events results for each audited stretch; every one that exists is used
GAPS_PATHS = [ROOT / "build" / "gaps_events.json", ROOT / "build" / "gaps_events_pre1946.json"]
SCHEDULE_PATH = ROOT / "build" / "schedule.json"
WEB_SCHEDULE_PATH = ROOT / "web" / "src" / "lib" / "game" / "schedule.json"

SEED = "yearth-schedule-v1"
FIRST_YEAR, LAST_YEAR = 1886, 2020  # the audited range; 1886 is where the spec's 'unexplored interior' conventions end
MIN_TELL_KM2 = 5000.0  # both bounding changes must move at least this much land (or relabel it)
MAX_ANSWER_YEARS = 15  # spec: windows between 1 and 15 years wide
WEEKDAY_MIN_DAYS = 30  # weekday windows at least this wide; Sat/Sun may be narrower
NO_OVERLAP_WITHIN_DAYS = 7  # spec
MAX_PER_YEAR = 3  # no accepted year more than this many times across the whole schedule
OLD_ERA_BEFORE = 1990
OLD_ERA_WEIGHT = 1.5
NARROW_FOR_WEEKEND = 4.0  # on a weekend, favour narrow windows so the wide ones stay for weekdays
GAP_MIN_AREA_SQ_DEG = 1.0
PRACTICE_NUMBER_START = 1001
COVERAGE_PATH = ROOT / "build" / "coverage_check.json"  # from precheck.py: exact uncovered land per render date
COVERAGE_MAX_SQ_DEG = 1.0


@dataclass(frozen=True)
class Candidate:
    render_date: str
    window_from: str
    window_to: str
    days: int  # how long the window lasts
    first_year: int  # accepted answers are first_year..last_year
    last_year: int
    min_score_km2: float
    tell_from: str
    tell_to: str

    @property
    def weight(self) -> float:
        return OLD_ERA_WEIGHT if self.first_year < OLD_ERA_BEFORE else 1.0


def _d(s: str) -> date:
    return date(*parse_date(s))


def load_gaps(paths: list[Path] | None = None) -> list[dict]:
    """Holes in the data from gaps.py --events, minus those the undefined-borders fill already covers."""
    from undefined import load_entries

    paths = GAPS_PATHS if paths is None else paths
    raw = [g for path in paths if path.exists() for g in json.loads(path.read_text())]

    regions = [
        (e, box)
        for e in load_entries()
        if e["kind"] == "undefined_region"
        for box in e["regions"]
    ]
    out = []
    for g in raw:
        if g["area_sq_deg"] < GAP_MIN_AREA_SQ_DEG:
            continue
        covered = any(
            box[0] <= g["lon"] <= box[2]
            and box[1] <= g["lat"] <= box[3]
            and _d(e["from"] if isinstance(e["from"], str) else e["from"].isoformat()) <= _d(g["from"])
            for e, box in regions
        )
        if not covered:
            out.append(g)
    return out


def load_coverage(path: Path = COVERAGE_PATH) -> dict | None:
    """precheck.py's exact per-date coverage, if it has been run."""
    return json.loads(path.read_text()) if path.exists() else None


def date_has_hole(render_date: str, gaps: list[dict], coverage: dict | None) -> bool:
    """True if the globe for this date would have a visible hole. precheck.py's exact answer wins when
    it covers the date; otherwise fall back to the (slower, staler) gap scan."""
    if coverage is not None and render_date in coverage:
        return coverage[render_date]["uncovered_sq_deg"] >= COVERAGE_MAX_SQ_DEG
    return in_gap(render_date, gaps)


def in_gap(render_date: str, gaps: list[dict]) -> bool:
    t = _d(render_date)
    return any(_d(g["from"]) <= t and (g["to"] is None or t < _d(g["to"])) for g in gaps)


def build_candidates(breakpoints: list[dict], gaps: list[dict], coverage: dict | None = None) -> list[Candidate]:
    """One candidate per window between consecutive breakpoints that passes the eligibility rules."""
    # Breakpoints are keyed by date STRING, and the same instant can be spelled two ways ("1960" and
    # "1960-01-01"). Collapse each instant to one point, with the most precise spelling and the larger
    # score, and walk the instants in order. (Sorting a set of strings by date alone left ties in
    # hash-randomised order, so two runs could form different windows.)
    instants: dict[tuple, list[dict]] = {}
    for b in breakpoints:
        t = parse_date(b["date"])
        if FIRST_YEAR <= t[0] <= LAST_YEAR:
            instants.setdefault(t, []).append(b)
    points = sorted(instants)
    label = {t: max((b["date"] for b in group), key=lambda d: (len(d), d)) for t, group in instants.items()}
    score = {t: max(b["score_km2"] for b in group) for t, group in instants.items()}
    out = []
    for t0, t1 in zip(points, points[1:]):
        a, b = label[t0], label[t1]
        window = {"from": a, "to": b}
        if _d(b) <= _d(a):
            continue  # '1960' and '1960-01-01' are the same day written two ways: not a window
        first, last = accepted_years(window)
        if not 1 <= last - first + 1 <= MAX_ANSWER_YEARS:
            continue
        weakest = min(score[t0], score[t1])
        if weakest < MIN_TELL_KM2:
            continue
        render = pick_render_date(window)
        if not render_year_is_accepted(render, window) or date_has_hole(render, gaps, coverage):
            continue
        out.append(Candidate(render, a, b, (_d(b) - _d(a)).days, first, last, weakest, a, b))
    return out


def _overlaps(a: Candidate, b: Candidate) -> bool:
    return a.first_year <= b.last_year and b.first_year <= a.last_year


def select_daily(candidates: list[Candidate], launch: date, days: int, seed: str = SEED) -> list[tuple[date, Candidate]]:
    """One candidate per day for `days` days from `launch`, honouring the schedule constraints."""
    rng = random.Random(seed)
    unused = list(candidates)
    rng.shuffle(unused)  # a fixed shuffle makes ties deterministic
    chosen: list[tuple[date, Candidate]] = []
    year_use: dict[int, int] = {}

    def acceptable(c: Candidate, day: date, strict: bool) -> bool:
        weekend = day.weekday() >= 5
        if not weekend and c.days < WEEKDAY_MIN_DAYS:
            return False
        for prev_day, prev in chosen:
            if abs((day - prev_day).days) <= NO_OVERLAP_WITHIN_DAYS and _overlaps(c, prev):
                return False
        if strict and any(year_use.get(y, 0) >= MAX_PER_YEAR for y in range(c.first_year, c.last_year + 1)):
            return False
        return True

    for i in range(days):
        day = launch + timedelta(days=i)
        weekend = day.weekday() >= 5
        for strict in (True, False):  # relax the per-year cap only if the pool runs dry
            pool = [c for c in unused if acceptable(c, day, strict)]
            if pool:
                break
        if not pool:
            raise RuntimeError(f"no eligible window for {day} ({'weekend' if weekend else 'weekday'}); lower --days")
        weights = [c.weight * (NARROW_FOR_WEEKEND if weekend and c.days < WEEKDAY_MIN_DAYS else 1.0) for c in pool]
        pick = rng.choices(pool, weights=weights, k=1)[0]
        unused.remove(pick)
        chosen.append((day, pick))
        for y in range(pick.first_year, pick.last_year + 1):
            year_use[y] = year_use.get(y, 0) + 1
    return chosen


def select_practice(candidates: list[Candidate], used: set[str], count: int, seed: str = SEED) -> list[Candidate]:
    """Practice puzzles: windows no daily uses, spread over the eras (no accepted year more than twice)."""
    rng = random.Random(seed + ":practice")
    pool = [c for c in candidates if c.render_date not in used]
    rng.shuffle(pool)
    picked, year_use = [], {}
    # narrow windows can only be weekend dailies, so practice takes them first and leaves the wide ones for weekdays
    for c in sorted(pool, key=lambda c: -c.weight * rng.random() * (2.0 if c.days < WEEKDAY_MIN_DAYS else 1.0)):
        if len(picked) >= count:
            break
        if any(year_use.get(y, 0) >= 2 for y in range(c.first_year, c.last_year + 1)):
            continue
        picked.append(c)
        for y in range(c.first_year, c.last_year + 1):
            year_use[y] = year_use.get(y, 0) + 1
    if len(picked) < count:  # not enough variety: top up without the per-year cap
        rest = [c for c in pool if c not in picked]
        picked += rest[: count - len(picked)]
    return picked


def max_feasible_days(candidates: list[Candidate], launch: date, cap: int) -> int:
    """The largest number of daily puzzles the constraints allow (up to `cap`)."""
    lo, hi = 1, cap
    while lo < hi:  # select_daily either succeeds for n days or raises; feasibility only gets harder as n grows
        mid = (lo + hi + 1) // 2
        try:
            select_daily(candidates, launch, mid)
            lo = mid
        except RuntimeError:
            hi = mid - 1
    return lo


def plan(launch: date, days: int | None, practice: int, cap: int = 400) -> dict:
    breakpoints = json.loads(BREAKPOINTS_PATH.read_text())["breakpoints"]
    candidates = build_candidates(breakpoints, load_gaps(), load_coverage())
    # Practice is chosen first, so the daily run can't use them up: everything else is fair game for daily
    practice_picks = select_practice(candidates, set(), practice)
    taken = {id(c) for c in practice_picks}
    rest = [c for c in candidates if id(c) not in taken]
    days = days if days is not None else max_feasible_days(rest, launch, cap)
    daily = select_daily(rest, launch, days)

    def entry(n: int, c: Candidate, day: date | None) -> dict:
        info = window_for(c.render_date, breakpoints)
        row = {"n": n, "render_date": c.render_date, "window": info["window"], "answer_years": [c.first_year, c.last_year],
               "window_days": c.days, "tells": [t["text"] for t in info["tells"]]}
        if day is not None:
            row["day"] = day.isoformat()
            row["weekday"] = day.strftime("%a")
        return row

    return {
        "seed": SEED,
        "launch": launch.isoformat(),
        "years": [FIRST_YEAR, LAST_YEAR],
        "candidates": len(candidates),
        "daily": [entry(i + 1, c, day) for i, (day, c) in enumerate(daily)],
        "practice": [entry(PRACTICE_NUMBER_START + i, c, None) for i, c in enumerate(practice_picks)],
    }


def summarize(schedule: dict) -> str:
    daily = schedule["daily"]
    weekday = [p for p in daily if p["weekday"] not in ("Sat", "Sun")]
    weekend = [p for p in daily if p["weekday"] in ("Sat", "Sun")]
    avg = lambda rows: sum(r["window_days"] for r in rows) / max(1, len(rows))  # noqa: E731
    decades: dict[int, int] = {}
    for p in daily + schedule["practice"]:
        d = p["answer_years"][0] // 10 * 10
        decades[d] = decades.get(d, 0) + 1
    return "\n".join(
        [
            f"{schedule['candidates']} eligible windows -> {len(daily)} daily + {len(schedule['practice'])} practice",
            f"launch {schedule['launch']}, last daily {daily[-1]['day']}",
            f"weekday windows avg {avg(weekday):.0f} days (min {min(r['window_days'] for r in weekday)}), "
            f"weekend windows avg {avg(weekend):.0f} days (min {min(r['window_days'] for r in weekend)})",
            "puzzles by decade: " + ", ".join(f"{d}s: {n}" for d, n in sorted(decades.items())),
        ]
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--launch", default="2026-10-12", help="first daily puzzle's date (US Eastern calendar day)")
    parser.add_argument("--days", type=int, default=None, help="daily puzzles to schedule (default: as many as the rules allow)")
    parser.add_argument("--practice", type=int, default=15, help="practice-only puzzles; finished dailies join Practice later")
    parser.add_argument("--export", action="store_true", help="also build the globes and puzzle files")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--rebuild", action="store_true", help="re-export globes that already exist")
    args = parser.parse_args()

    schedule = plan(date.fromisoformat(args.launch), args.days, args.practice)
    SCHEDULE_PATH.parent.mkdir(parents=True, exist_ok=True)
    SCHEDULE_PATH.write_text(json.dumps(schedule, indent=2))
    # outages are history, not something the planner can derive: carry them over from the file being replaced
    pauses = json.loads(WEB_SCHEDULE_PATH.read_text()).get("pauses", []) if WEB_SCHEDULE_PATH.exists() else []
    # the web app only needs the counts and the launch day, and bundles them (no extra request)
    WEB_SCHEDULE_PATH.write_text(
        json.dumps(
            {
                "launch": schedule["launch"],
                "pauses": pauses,
                "years": schedule["years"],
                "daily": len(schedule["daily"]),
                "practice": [p["n"] for p in schedule["practice"]],
            },
            indent=2,
        )
        + "\n"
    )
    print(summarize(schedule), file=sys.stderr)
    print(f"wrote {SCHEDULE_PATH} and {WEB_SCHEDULE_PATH}", file=sys.stderr)

    if args.export:
        from export import export_batch

        jobs = [{"n": p["n"], "date": p["render_date"]} for p in schedule["daily"] + schedule["practice"]]
        done = export_batch(jobs, workers=args.workers, reuse=not args.rebuild)
        biggest = max(done, key=lambda r: r[2])
        over = [r for r in done if r[2] > 300]
        print(f"exported {len(done)} puzzles; largest globe {biggest[2]:.0f} KB (#{biggest[0]}); over 300 KB: {len(over)}", file=sys.stderr)


if __name__ == "__main__":
    main()
