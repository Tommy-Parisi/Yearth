"""powers.py: which colonial power a feature belongs to (the sovereign tint).

Usage:
    python -m unittest pipeline.tests.test_powers -v
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from powers import apply_tints, load_powers, tint_for  # noqa: E402

ROOT = Path(__file__).parent.parent.parent


class TintTests(unittest.TestCase):
    def test_a_dependency_takes_its_sovereigns_power(self):
        self.assertEqual(tint_for({"entity_id": "ohm:1", "sovereign_id": "wikidata:Q145"}, {}, {}), ("british", True))
        # "British Empire" and "UK of Great Britain and Ireland" are the same power
        self.assertEqual(tint_for({"entity_id": "ohm:2", "sovereign_id": "wikidata:Q8680"}, {}, {}), ("british", True))
        self.assertEqual(tint_for({"entity_id": "ohm:3", "sovereign_id": "wikidata:Q179023"}, {}, {}), ("french", True))

    def test_the_colony_of_tag_is_used_when_the_wikidata_sovereign_is_unresolved(self):
        props = {"entity_id": "ohm:5", "sovereign_id": None}
        self.assertEqual(tint_for(props, {}, {"ohm:5": "British Empire"}), ("british", True))
        self.assertEqual(tint_for(props, {}, {"ohm:5": "French Empire"}), ("french", True))
        self.assertIsNone(tint_for(props, {}, {"ohm:5": "Duchy of Courland and Semigallia"}))

    def test_the_wikidata_sovereign_wins_over_the_text_tag(self):
        props = {"entity_id": "ohm:6", "sovereign_id": "wikidata:Q142"}
        self.assertEqual(tint_for(props, {}, {"ohm:6": "British Empire"}), ("french", True))

    def test_a_mother_country_is_matched_by_its_own_id(self):
        self.assertEqual(tint_for({"entity_id": "ohm:10", "sovereign_id": None}, {"ohm:10": "Q142"}, {}), ("french", False))

    def test_independent_or_unknown_features_get_no_tint(self):
        self.assertIsNone(tint_for({"entity_id": "ohm:20", "sovereign_id": None}, {"ohm:20": "Q717"}, {}))  # Venezuela
        self.assertIsNone(tint_for({"entity_id": "ohm:21", "sovereign_id": "wikidata:Q99999999"}, {}, {}))
        self.assertIsNone(tint_for({"entity_id": "ohm:22", "sovereign_id": None}, {}, {}))

    def test_apply_tints_writes_the_properties(self):
        fs = [
            {"properties": {"entity_id": "ohm:1", "sovereign_id": "wikidata:Q145"}},
            {"properties": {"entity_id": "ohm:2", "sovereign_id": None}},
        ]
        self.assertEqual(apply_tints(fs), 1)
        self.assertEqual(fs[0]["properties"]["tint"], "british")
        self.assertEqual(fs[0]["properties"]["dep"], 1)
        self.assertNotIn("tint", fs[1]["properties"])

    def test_every_qid_belongs_to_one_power(self):
        seen = {}
        for key, spec in load_powers().items():
            for q in spec["qids"]:
                self.assertNotIn(q, seen, f"{q} is in both {seen.get(q)} and {key}")
                seen[q] = key

    def test_colors_match_the_web_renderer(self):
        ts = (ROOT / "web" / "src" / "lib" / "globe" / "powers.ts").read_text()
        for key, spec in load_powers().items():
            self.assertIn(f"{key}: '{spec['color']}'", ts, f"web/src/lib/globe/powers.ts is out of sync for {key}")


if __name__ == "__main__":
    unittest.main()
