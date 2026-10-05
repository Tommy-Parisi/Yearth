"""Light obfuscation for a puzzle's answer (spec: "the window is lightly encoded so it
isn't readable at a glance"). This is not security: the client has to decode it, so anyone
willing to read the source can. It only keeps the answer, and the globe's date, out of
plain sight in the network tab and the JSON.

web/src/lib/game/seal.ts is the mirror image. The two MUST stay in sync; both are tested
against the same fixed vector (see tests/test_seal.py and seal.test.ts).
"""

from __future__ import annotations

import base64
import hashlib
import json

SALT = "yearth-v1"
_MASK = 0xFFFFFFFF


def _imul(a: int, b: int) -> int:
    return (a * b) & _MASK


def _seed(n: int) -> int:
    """FNV-1a over '<salt>:<n>' -- cheap and identical in JS."""
    h = 0x811C9DC5
    for byte in f"{SALT}:{n}".encode():
        h = _imul(h ^ byte, 0x01000193)
    return h


def _keystream(n: int):
    """mulberry32 seeded from the puzzle number."""
    a = _seed(n)
    while True:
        a = (a + 0x6D2B79F5) & _MASK
        t = a
        t = _imul(t ^ (t >> 15), t | 1)
        t ^= (t + _imul(t ^ (t >> 7), t | 61)) & _MASK
        yield ((t ^ (t >> 14)) & _MASK) & 0xFF


def seal(payload: dict, n: int) -> str:
    data = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
    stream = _keystream(n)
    xored = bytes(b ^ next(stream) for b in data)
    return base64.urlsafe_b64encode(xored).decode().rstrip("=")


def unseal(sealed: str, n: int) -> dict:
    raw = base64.urlsafe_b64decode(sealed + "=" * (-len(sealed) % 4))
    stream = _keystream(n)
    return json.loads(bytes(b ^ next(stream) for b in raw))


def globe_id(date: str) -> str:
    """Opaque filename stem for a date's globe, so the URL doesn't spell out the year."""
    return hashlib.sha256(f"{SALT}:globe:{date}".encode()).hexdigest()[:12]
