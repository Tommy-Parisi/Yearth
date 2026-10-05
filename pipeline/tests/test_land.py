"""land.py: clip to land, close border slivers, always include Antarctica.

Usage:
    python -m unittest pipeline.tests.test_land -v
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

from shapely.geometry import box, mapping, shape

sys.path.insert(0, str(Path(__file__).parent.parent))
from land import NE_COUNTRIES_ZIP, clip_to_land, fill_slivers, prepare_for_globe, resolve_overlaps  # noqa: E402


def feat(name, geom):
    return {"type": "Feature", "properties": {"name": name}, "geometry": mapping(geom)}


class LandTests(unittest.TestCase):
    def test_clip_removes_water_and_drops_all_water_features(self):
        land = box(0, 0, 10, 10)
        out = clip_to_land([feat("Wet", box(-5, -5, 5, 5)), feat("Ocean", box(20, 20, 30, 30))], land)
        self.assertEqual([f["properties"]["name"] for f in out], ["Wet"])
        self.assertTrue(shape(out[0]["geometry"]).equals(box(0, 0, 5, 5)))

    def test_thin_gap_between_neighbors_is_absorbed(self):
        land = box(0, 0, 10, 10)
        a, b = box(0, 0, 4.9, 10), box(5.0, 0, 10, 10)  # 0.1-degree hairline between them
        out = fill_slivers([feat("A", a), feat("B", b)], land)
        covered = shape(out[0]["geometry"]).union(shape(out[1]["geometry"]))
        self.assertLess(covered.symmetric_difference(land).area, 1e-9)

    def test_large_uncovered_area_is_left_empty(self):
        land = box(0, 0, 10, 10)
        out = fill_slivers([feat("A", box(0, 0, 2, 10))], land)
        self.assertTrue(shape(out[0]["geometry"]).equals(box(0, 0, 2, 10)))

    def test_the_smaller_feature_keeps_an_overlap(self):
        france, monaco = box(0, 0, 10, 10), box(4, 4, 4.5, 4.5)  # an enclave drawn on top of its neighbor
        out = resolve_overlaps([feat("France", france), feat("Monaco", monaco)])
        got = {f["properties"]["name"]: shape(f["geometry"]) for f in out}
        self.assertTrue(got["Monaco"].equals(monaco))
        self.assertAlmostEqual(got["France"].area, france.area - monaco.area, places=6)
        self.assertEqual(got["France"].intersection(got["Monaco"]).area, 0)

    def test_large_overlaps_are_structure_not_enclaves_and_are_left_alone(self):
        # a federation drawn over its member: both well above the enclave size
        federation, member = box(0, 0, 10, 10), box(2, 2, 8, 8)
        out = resolve_overlaps([feat("Federation", federation), feat("Member", member)])
        self.assertTrue(shape(out[0]["geometry"]).equals(federation))

    def test_touching_features_are_left_alone(self):
        a, b = box(0, 0, 5, 5), box(5, 0, 10, 5)
        out = resolve_overlaps([feat("A", a), feat("B", b)])
        self.assertTrue(shape(out[0]["geometry"]).equals(a) and shape(out[1]["geometry"]).equals(b))

    @unittest.skipUnless(NE_COUNTRIES_ZIP.exists(), "needs data/raw/natural_earth (gitignored)")
    def test_antarctica_always_present(self):
        out, dashed = prepare_for_globe([], None, box(0, 0, 1, 1))
        self.assertEqual([f["properties"]["name"] for f in out], ["Antarctica"])
        self.assertEqual(dashed, [])


if __name__ == "__main__":
    unittest.main()
