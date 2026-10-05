"""M2: tests against hand-checked dates (spec's pipeline/tests/, "known
windows (e.g. 1977 -> 1975..1980)").

Each case below is a breakpoint date whose real-world event I independently
verified against known history while building breakpoints.py/window.py --
not generated from the pipeline's own output. Runs against the committed
build/breakpoints.json snapshot, not a freshly-rebuilt one, so these don't
require data/raw/ or data/atlas/ (both gitignored, multi-GB) to be present --
exactly what lets this run in CI per the spec's ci.yml.

Usage:
    python -m unittest pipeline.tests.test_window -v
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from window import load_breakpoints, window_for  # noqa: E402

# (date, a substring expected in that breakpoint's tell text, what really
# happened -- for a human reading a test failure, not checked by the test)
HAND_CHECKED_BREAKPOINTS = [
    ("1947-12-30", "Romanian People's Republic", "King Michael I's forced abdication"),
    ("1948-01-04", "Burma", "Burmese independence day"),
    ("1918-12-01", "State of Slovenes, Croats and Serbs ends", "merger into the Kingdom of Serbs, Croats and Slovenes"),
    ("1977-06-27", "Djibouti", "Djiboutian independence from France"),
    ("1990-10-03", "Germany", "German reunification (Unity Day)"),
    ("1990-11-15", "Bulgaria", "Bulgaria drops \"People's Republic\" from its name"),
    ("1991-01-26", "Somalia", "Siad Barre's government falls"),
    ("1991-12-26", "Soviet Union ends", "USSR's official dissolution date"),
    ("1947-08-14", "Dominion of Pakistan", "Pakistani independence day"),
    ("1962-07-01", "Ruanda-Urundi ends", "Belgian trust territory splits into Rwanda and Burundi"),
    ("2003-02-04", "Serbia and Montenegro", "Yugoslavia's renaming/restructuring"),
]


class TestWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.breakpoints = load_breakpoints()

    def test_hand_checked_breakpoints_are_present(self):
        """Every hand-checked date is a real breakpoint, and landing a
        render_date exactly on it puts it at the window's lower edge
        (valid_from is inclusive)."""
        for date, expected_substring, event in HAND_CHECKED_BREAKPOINTS:
            with self.subTest(date=date, event=event):
                result = window_for(date, self.breakpoints)
                self.assertEqual(result["window"]["from"], date)
                self.assertTrue(
                    any(expected_substring in t["text"] for t in result["tells"]),
                    f"expected {expected_substring!r} in tells for {date}, got {result['tells']}",
                )

    def test_window_is_half_open(self):
        """A render_date exactly on a breakpoint belongs to the window that
        STARTS there, not the one that ends there (valid_to is exclusive) --
        the day before should still bound the previous window's upper edge."""
        result = window_for("1990-10-02", self.breakpoints)
        self.assertEqual(result["window"]["to"], "1990-10-03")

    def test_unknown_future_date_has_no_upper_bound(self):
        result = window_for("2100-01-01", self.breakpoints)
        self.assertIsNone(result["window"]["to"])




class AcceptedYearTests(unittest.TestCase):
    """The globe's own year must always be an accepted answer."""

    def test_accepted_years_mirror_the_web_rule(self):
        from window import accepted_years

        # the spec's own example: 1975-06-25 .. 1980-04-18 reads "any year 1975-1979"
        self.assertEqual(accepted_years({"from": "1975-06-25", "to": "1980-04-18"}), (1975, 1979))
        # a window inside one calendar year still accepts that year
        self.assertEqual(accepted_years({"from": "1977", "to": "1977-06-27"}), (1977, 1977))

    def test_a_render_date_in_the_last_partial_year_is_rejected(self):
        from window import render_year_is_accepted

        win = {"from": "1990-11-15", "to": "1991-01-26"}
        self.assertFalse(render_year_is_accepted("1991-01-01", win))  # globe says 1991, answer is 1990
        self.assertTrue(render_year_is_accepted("1990-12-20", win))

    def test_pick_render_date_always_lands_on_an_accepted_year(self):
        from window import pick_render_date, render_year_is_accepted

        for win in (
            {"from": "1990-11-15", "to": "1991-01-26"},
            {"from": "1947-12-30", "to": "1948-01-04"},
            {"from": "1975-06-25", "to": "1980-04-18"},
            {"from": "1977", "to": "1977-06-27"},
        ):
            date = pick_render_date(win)
            self.assertTrue(render_year_is_accepted(date, win), (win, date))
            self.assertTrue(win["from"] <= date < win["to"] or win["from"][:4] == date[:4], (win, date))


if __name__ == "__main__":
    unittest.main()
