"""export.py: names shown to players must not carry the answer.

Usage:
    python -m unittest pipeline.tests.test_export -v
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from shapely.geometry import box, mapping  # noqa: E402

from export import display_name, tiny_inverted_features  # noqa: E402


class DisplayNameTests(unittest.TestCase):
    def test_strips_trailing_year_ranges(self):
        self.assertEqual(display_name("Japan (1972-1977)"), "Japan")
        self.assertEqual(display_name("Ethiopia (1962–1991)"), "Ethiopia")
        self.assertEqual(display_name("Japan (1977-)"), "Japan")
        self.assertEqual(display_name("Ethiopian–Eritrean Federation (1952-1962)"), "Ethiopian–Eritrean Federation")

    def test_strips_inside_a_sentence(self):
        self.assertEqual(display_name("Empire of Japan becomes Japan (1947-1947)"), "Empire of Japan becomes Japan")

    def test_leaves_ordinary_names_alone(self):
        for name in ("France", "Czechoslovak Republic", "Saint Helena Crown Colony", "Colony of St Vincent and the Grenadines"):
            self.assertEqual(display_name(name), name)


def feat(name, geom):
    return {"type": "Feature", "properties": {"name": name}, "geometry": mapping(geom)}


class TinyInvertedTests(unittest.TestCase):
    borders = [feat("Monaco", box(0, 0, 0.001, 0.001)), feat("France", box(0, 0, 10, 10))]

    def test_a_microscopic_offender_is_reported_for_dropping(self):
        err = 'x.topo.json failed validation:\ninverted winding: "Monaco" covers 100% of the sphere'
        self.assertEqual(tiny_inverted_features(self.borders, err), {"Monaco"})

    def test_a_large_offender_is_never_dropped(self):
        err = 'failed validation:\ninverted winding: "France" covers 100% of the sphere'
        self.assertEqual(tiny_inverted_features(self.borders, err), set())

    def test_one_large_offender_among_tiny_ones_blocks_the_whole_rescue(self):
        err = 'inverted winding: "Monaco" covers 100%\ninverted winding: "France" covers 100%'
        self.assertEqual(tiny_inverted_features(self.borders, err), set())

    def test_other_validation_errors_are_not_rescued(self):
        self.assertEqual(tiny_inverted_features(self.borders, "3 feature(s) have no name"), set())


if __name__ == "__main__":
    unittest.main()
