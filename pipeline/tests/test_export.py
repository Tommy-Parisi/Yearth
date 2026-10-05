"""export.py: names shown to players must not carry the answer.

Usage:
    python -m unittest pipeline.tests.test_export -v
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from export import display_name  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
