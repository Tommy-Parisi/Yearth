"""Which colonial power (if any) a feature belongs to, for the sovereign tint (data/powers.yaml).

The atlas stores a dependency's sovereign as a Wikidata id (`sovereign_id`), but not any entity's
own Wikidata id; that lives in the OHM catalog, so the mother country is matched through it.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).parent.parent
POWERS_PATH = ROOT / "data" / "powers.yaml"
CATALOG_PATH = ROOT / "data" / "raw" / "ohm" / "catalog.json"


@lru_cache(maxsize=1)
def load_powers() -> dict[str, dict]:
    return yaml.safe_load(POWERS_PATH.read_text())


@lru_cache(maxsize=1)
def _power_by_qid() -> dict[str, str]:
    out: dict[str, str] = {}
    for key, spec in load_powers().items():
        for qid in spec["qids"]:
            out.setdefault(qid, key)
    return out


@lru_cache(maxsize=1)
def _power_by_name() -> dict[str, str]:
    out: dict[str, str] = {}
    for key, spec in load_powers().items():
        for name in spec.get("names", []):
            out.setdefault(name, key)
    return out


@lru_cache(maxsize=1)
def colony_texts() -> dict[str, str]:
    """OHM entity id -> the plain-text sovereign OHM tagged it with (colony_of / dependency_of /
    protectorate_of), for dependencies whose Wikidata sovereign wasn't resolved."""
    if not CATALOG_PATH.exists():
        return {}
    catalog = json.loads(CATALOG_PATH.read_text())
    elements = catalog["elements"] if isinstance(catalog, dict) else catalog
    out = {}
    for e in elements:
        tags = e.get("tags", {})
        text = tags.get("colony_of") or tags.get("protectorate_of") or tags.get("dependency_of")
        if text:
            out[f"ohm:{e['id']}"] = text
    return out


@lru_cache(maxsize=1)
def own_qids() -> dict[str, str]:
    """OHM entity id ('ohm:123') -> that entity's own Wikidata id, from the catalog."""
    if not CATALOG_PATH.exists():
        return {}
    catalog = json.loads(CATALOG_PATH.read_text())
    elements = catalog["elements"] if isinstance(catalog, dict) else catalog
    return {f"ohm:{e['id']}": e["tags"]["wikidata"] for e in elements if e.get("tags", {}).get("wikidata")}


def tint_for(
    properties: dict, own: dict[str, str] | None = None, texts: dict[str, str] | None = None
) -> tuple[str, bool] | None:
    """(power key, is_dependency) for a feature, or None if it belongs to no listed power.

    A dependency takes its sovereign's power: first via its resolved Wikidata sovereign_id, then via
    the plain-text colony_of / dependency_of tag OHM gives it. Otherwise the feature is a candidate
    mother country: it gets a power only if its own Wikidata id is one of that power's.
    """
    by_qid = _power_by_qid()
    sovereign = properties.get("sovereign_id")
    if sovereign and sovereign.startswith("wikidata:"):
        power = by_qid.get(sovereign.split(":", 1)[1])
        if power:
            return power, True
    texts = colony_texts() if texts is None else texts
    text = texts.get(properties.get("entity_id", ""))
    if text:
        power = _power_by_name().get(text)
        if power:
            return power, True
    own = own_qids() if own is None else own
    qid = own.get(properties.get("entity_id", ""))
    power = by_qid.get(qid) if qid else None
    return (power, False) if power else None


def apply_tints(features: list[dict]) -> int:
    """Writes `tint` (power key) and, for dependencies, `dep: 1` onto each feature's properties.
    Returns how many features were tinted."""
    own, texts = own_qids(), colony_texts()
    n = 0
    for f in features:
        result = tint_for(f["properties"], own, texts)
        if result:
            f["properties"]["tint"] = result[0]
            if result[1]:
                f["properties"]["dep"] = 1
            n += 1
    return n
