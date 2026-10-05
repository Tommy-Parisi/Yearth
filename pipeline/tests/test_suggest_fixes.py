"""suggest_fixes.py: only handoffs that cannot paint one country over another are accepted.

Usage:
    python -m unittest pipeline.tests.test_suggest_fixes -v
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from suggest_fixes import REVIEWED_OK, classify  # noqa: E402


def proposal(name="X", successor="X", ends="1950-01-01", extend_to="1951-01-01", entity_id="ohm:1"):
    return {"entity_id": entity_id, "name": name, "successor": successor, "ends": ends, "extend_to": extend_to, "area_sq_deg": 10.0}


class ClassifyTests(unittest.TestCase):
    def test_the_same_polity_restarting_is_accepted(self):
        ok, why = classify(proposal("Province of Mozambique", "Province of Mozambique", "1897-01-01", "1898-01-01"))
        self.assertTrue(ok, why)

    def test_names_are_compared_ignoring_case_and_spacing(self):
        self.assertTrue(classify(proposal("Kingdom  of Romania", "kingdom of romania"))[0])

    def test_a_short_interregnum_between_different_names_is_accepted(self):
        ok, why = classify(proposal("Russian Republic", "Russian Soviet Federative Socialist Republic", "1917-11-07", "1917-12-06"))
        self.assertTrue(ok, why)

    def test_a_long_handoff_to_a_different_state_is_rejected(self):
        # Austria-Hungary -> Hungary after almost three years is real upheaval, not a date typo
        ok, why = classify(proposal("Austria-Hungary", "Kingdom of Hungary", "1918-10-31", "1921-07-26", "ohm:99"))
        self.assertFalse(ok)
        self.assertIn("upheaval", why)

    def test_a_same_name_gap_of_many_years_is_still_rejected(self):
        self.assertFalse(classify(proposal("Siam", "Siam", "1880-01-01", "1900-01-01"))[0])

    def test_hand_reviewed_pairs_are_accepted_even_when_long_and_renamed(self):
        for entity_id in REVIEWED_OK:
            self.assertTrue(classify(proposal("A", "B", "1900-01-01", "1905-01-01", entity_id))[0], entity_id)


if __name__ == "__main__":
    unittest.main()
