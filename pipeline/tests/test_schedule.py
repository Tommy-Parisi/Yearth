"""schedule.py: the spec's scheduling constraints, on synthetic windows (no data files needed).

Usage:
    python -m unittest pipeline.tests.test_schedule -v
"""

from __future__ import annotations

import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from schedule import (  # noqa: E402
    MAX_PER_YEAR,
    NO_OVERLAP_WITHIN_DAYS,
    WEEKDAY_MIN_DAYS,
    Candidate,
    build_candidates,
    date_has_hole,
    select_daily,
    select_practice,
)


def cand(year: int, days: int = 100, span: int = 1, idx: int = 0) -> Candidate:
    # idx makes every synthetic window unique, so "no window used twice" is a real test
    return Candidate(f"{year}-06-{10 + idx % 15:02d}", f"{year}-w{idx}", f"{year}-12-31", days, year, year + span - 1, 50000.0, "a", "b")


def pool(n_wide: int = 120, n_narrow: int = 60) -> list[Candidate]:
    out = []
    for i in range(n_wide):
        out.append(cand(1946 + (i * 7) % 75, days=WEEKDAY_MIN_DAYS + 5 + i, idx=i))
    for i in range(n_narrow):
        out.append(cand(1946 + (i * 11 + 3) % 75, days=2 + i % 20, idx=i + 200))
    return out


class SelectDailyTests(unittest.TestCase):
    launch = date(2026, 10, 12)  # a Monday

    def test_is_deterministic(self):
        a = select_daily(pool(), self.launch, 60)
        b = select_daily(pool(), self.launch, 60)
        self.assertEqual([(d, c.render_date) for d, c in a], [(d, c.render_date) for d, c in b])

    def test_one_per_day_no_window_used_twice(self):
        picks = select_daily(pool(), self.launch, 60)
        self.assertEqual([d for d, _ in picks], [self.launch + timedelta(days=i) for i in range(60)])
        self.assertEqual(len({c.window_from for _, c in picks}), 60)

    def test_weekdays_get_wide_windows_and_weekends_may_be_narrow(self):
        picks = select_daily(pool(), self.launch, 70)
        for day, c in picks:
            if day.weekday() < 5:
                self.assertGreaterEqual(c.days, WEEKDAY_MIN_DAYS, day)
        self.assertTrue(any(c.days < WEEKDAY_MIN_DAYS for d, c in picks if d.weekday() >= 5))

    def test_no_shared_answer_year_within_seven_days(self):
        picks = select_daily(pool(), self.launch, 70)
        for i, (d1, a) in enumerate(picks):
            for d2, b in picks[i + 1 :]:
                if (d2 - d1).days <= NO_OVERLAP_WITHIN_DAYS:
                    self.assertFalse(a.first_year <= b.last_year and b.first_year <= a.last_year, (d1, d2, a, b))

    def test_an_answer_year_is_not_overused(self):
        picks = select_daily(pool(), self.launch, 60)
        counts: dict[int, int] = {}
        for _, c in picks:
            for y in range(c.first_year, c.last_year + 1):
                counts[y] = counts.get(y, 0) + 1
        self.assertLessEqual(max(counts.values()), MAX_PER_YEAR)

    def test_fails_loudly_when_the_pool_runs_dry(self):
        with self.assertRaises(RuntimeError):
            select_daily(pool(n_wide=3, n_narrow=3), self.launch, 40)


def bp(date: str, score: float = 50000.0) -> dict:
    return {"date": date, "score_km2": score, "events": []}


class BuildCandidatesTests(unittest.TestCase):
    def test_the_same_instant_spelled_two_ways_is_one_breakpoint_in_any_order(self):
        # "1960" and "1960-01-01" are the same instant. However the list is ordered, the windows are the same.
        a = [bp("1955-03-01"), bp("1960"), bp("1960-01-01"), bp("1964-06-01")]
        b = [bp("1964-06-01"), bp("1960-01-01"), bp("1960"), bp("1955-03-01")]
        key = lambda cs: [(c.window_from[:4], c.window_to[:4], c.days, c.render_date) for c in cs]  # noqa: E731
        self.assertEqual(key(build_candidates(a, [])), key(build_candidates(b, [])))
        self.assertEqual(len(build_candidates(a, [])), 2)  # 1955-1960 and 1960-1964; never a zero-length window

    def test_a_window_is_weighed_by_the_larger_score_of_a_duplicated_instant(self):
        # one spelling of 1960 is below the visibility threshold, the other is above: the instant counts as visible
        cs = build_candidates([bp("1955-03-01"), bp("1960", 100.0), bp("1960-01-01", 60000.0), bp("1964-06-01")], [])
        self.assertEqual(len(cs), 2)


class CoverageTests(unittest.TestCase):
    gaps = [{"from": "1950-01-01", "to": "1951-01-01", "area_sq_deg": 50.0, "lon": 0.0, "lat": 0.0}]

    def test_the_exact_precheck_wins_when_it_has_the_date(self):
        covered = {"1950-06-01": {"uncovered_sq_deg": 0.2}}
        # the (stale) gap scan says this date is inside a hole; the precheck says it is fully covered
        self.assertFalse(date_has_hole("1950-06-01", self.gaps, covered))
        holey = {"1950-06-01": {"uncovered_sq_deg": 12.5}}
        self.assertTrue(date_has_hole("1950-06-01", [], holey))

    def test_the_threshold_is_one_square_degree(self):
        self.assertFalse(date_has_hole("1960-01-01", [], {"1960-01-01": {"uncovered_sq_deg": 0.99}}))
        self.assertTrue(date_has_hole("1960-01-01", [], {"1960-01-01": {"uncovered_sq_deg": 1.0}}))

    def test_falls_back_to_the_gap_scan_for_dates_the_precheck_did_not_cover(self):
        self.assertTrue(date_has_hole("1950-06-01", self.gaps, {"1999-01-01": {"uncovered_sq_deg": 0.0}}))
        self.assertFalse(date_has_hole("1960-06-01", self.gaps, None))


class SelectPracticeTests(unittest.TestCase):
    def test_never_reuses_a_daily_puzzle(self):
        candidates = pool()
        daily = select_daily(candidates, date(2026, 10, 12), 50)
        used = {c.render_date for _, c in daily}
        practice = select_practice(candidates, used, 30)
        self.assertEqual(len(practice), 30)
        self.assertFalse(used & {c.render_date for c in practice})


if __name__ == "__main__":
    unittest.main()
