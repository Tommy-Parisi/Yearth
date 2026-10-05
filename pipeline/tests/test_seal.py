"""seal.py must agree with web/src/lib/game/seal.ts (same fixed vector in both tests).

Usage:
    python -m unittest pipeline.tests.test_seal -v
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from seal import globe_id, seal, unseal  # noqa: E402

PAYLOAD = {
    "render_date": "1962-01-01",
    "tells": [{"date": "1962", "text": "Ruanda-Urundi ends"}],
    "window": {"from": "1962", "to": "1962-07-01"},
}
# Same string as VECTOR in web/src/lib/game/seal.test.ts
VECTOR = (
    "tzfGAeRxT6YHS8pW4icM0gvxnXCkiC-8ez35bcN-7eqTPd0WXtKd9gcDg2TlASAsPzK69XFvNmMPE0nfnJqLOGUAUjGzd52VpuXJx6gmPduG_3yFFHRLFQ4SU6uyoiEbaHs2f1KApaEwOAOqOjEieO9yJ92XALATFhnna28"
)


class SealTests(unittest.TestCase):
    def test_matches_the_typescript_vector(self):
        self.assertEqual(seal(PAYLOAD, 7), VECTOR)

    def test_round_trip(self):
        self.assertEqual(unseal(seal(PAYLOAD, 3), 3), PAYLOAD)

    def test_the_sealed_text_does_not_contain_the_answer(self):
        self.assertNotIn("1962", seal(PAYLOAD, 7))

    def test_globe_ids_are_opaque_and_stable(self):
        self.assertEqual(globe_id("1977-06-01"), globe_id("1977-06-01"))
        self.assertNotEqual(globe_id("1977-06-01"), globe_id("1977-06-02"))
        self.assertNotIn("1977", globe_id("1977-06-01"))


if __name__ == "__main__":
    unittest.main()
