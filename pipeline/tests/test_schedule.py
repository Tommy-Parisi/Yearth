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
