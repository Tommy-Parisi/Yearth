"""undefined.py: dashed borders and splitting never-drawn border regions.

Usage:
    python -m unittest pipeline.tests.test_undefined -v
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

from shapely.geometry import box, mapping, shape

sys.path.insert(0, str(Path(__file__).parent.parent))
from undefined import apply_undefined, entries_at, split_gap  # noqa: E402


def feat(name, geom):
    return {"type": "Feature", "properties": {"name": name}, "geometry": mapping(geom)}


class SplitGapTests(unittest.TestCase):
    def test_gap_between_two_owners_is_split_near_the_middle(self):
        left, right, gap = box(0, 0, 4, 4), box(8, 0, 12, 4), box(4, 0, 8, 4)
        pieces = split_gap(gap, {0: left, 1: right})
        self.assertEqual(set(pieces), {0, 1})
        self.assertAlmostEqual(pieces[0].area, 8, delta=0.5)
        self.assertAlmostEqual(pieces[1].area, 8, delta=0.5)
        self.assertAlmostEqual(pieces[0].union(pieces[1]).area, gap.area, places=6)

    def test_gap_touching_one_owner_goes_to_it(self):
        pieces = split_gap(box(4, 0, 8, 4), {0: box(0, 0, 4, 4), 1: box(50, 50, 60, 60)})
        self.assertEqual(set(pieces), {0})


class ApplyUndefinedTests(unittest.TestCase):
    def test_arabia_gap_is_filled_and_dashed_in_1947_but_not_1980(self):
        land = box(40, 16, 62, 24)  # within the region [50, 16, 59, 24]; fills never go beyond it
        # two owners with a never-drawn desert between them
        feats = [feat("Saudi Arabia", box(40, 16, 51, 24)), feat("Sultanate of Muscat and Oman", box(58, 16, 62, 24))]
        out, dashed = apply_undefined(feats, "1947-06-01", land)
        covered = shape(out[0]["geometry"]).union(shape(out[1]["geometry"]))
        self.assertLess(land.difference(covered).area, 1e-6)
        self.assertTrue(dashed)
        out, dashed = apply_undefined(feats, "1980-06-01", land)
        self.assertEqual(dashed, [])

    def test_dashed_line_between_named_groups(self):
        land = box(0, 0, 10, 10)
        feats = [feat("Ethiopia (1942-1952)", box(0, 0, 5, 10)), feat("British Somaliland", box(5, 0, 10, 10))]
        _, dashed = apply_undefined(feats, "1951-01-01", land)
        self.assertTrue(any(d["properties"]["id"] == "ethiopia-somalia-provisional-line" for d in dashed))
        _, dashed = apply_undefined(feats, "1965-01-01", land)  # after the entry's window
        self.assertEqual(dashed, [])


class EntryWindowTests(unittest.TestCase):
    def test_half_open_windows(self):
        ids = lambda d: {e["id"] for e in entries_at(d)}  # noqa: E731
        self.assertIn("ethiopia-somalia-provisional-line", ids("1960-06-30"))
        self.assertNotIn("ethiopia-somalia-provisional-line", ids("1960-07-01"))


if __name__ == "__main__":
    unittest.main()
