"""M2: pulls and pins the raw sources the Yearth Atlas is built from —
OpenHistoricalMap (dated country boundaries), Wikidata (names, renames,
inception/dissolution dates), and Natural Earth (present-day anchor).

Unlike audit.py, which asks OHM "what was valid on date X" once per
decade, this pulls every historical version of every admin_level=2
entity that has ever existed in OHM — each tagged with its own
start_date/end_date — so later pipeline steps (snapshot.py, window.py)
can slice by any date locally without hitting Overpass again.

A first version tried to pull all 4,141 relations' full geometry in
one request. That request alone came back as 5.5GB of JSON — about
20x the ~200 entities a single decade-snapshot query returns, each
with full multi-thousand-point boundaries — and the Python process
had to be killed before it exhausted memory parsing it. This version
fetches in two phases instead: a cheap ~10MB tags-only catalog of
every relation (id, name, dates — enough to plan the rest of the
pipeline with), then geometry in small, resumable, cached batches by
relation id (~20 relations and ~20MB per batch; re-running skips
batches already on disk).

Wikidata joins to OHM via the `wikidata` tag already present on ~90% of
OHM relations (1,242 unique QIDs across the 4,141-relation catalog) —
no fuzzy name-matching needed. Fetched the same way: small, resumable,
cached SPARQL batches of ~100 QIDs each.

Usage:
    python pipeline/fetch.py ohm                 # catalog + all geometry batches
    python pipeline/fetch.py ohm --catalog-only   # just the tags-only catalog
    python pipeline/fetch.py wikidata             # requires the OHM catalog already fetched
    python pipeline/fetch.py natural_earth
    python pipeline/fetch.py              # defaults to ohm only

Every fetch is pinned alongside a .meta.json sidecar recording the
fetch timestamp and a sha256 of the payload (spec: "Pin each by date
and checksum").
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent))
from ohm import OVERPASS_URL  # noqa: E402

RAW_DIR = Path(__file__).parent.parent / "data" / "raw"
OHM_DIR = RAW_DIR / "ohm"
CATALOG_PATH = OHM_DIR / "catalog.json"
GEOMETRY_DIR = OHM_DIR / "geometry"
WIKIDATA_DIR = RAW_DIR / "wikidata"

DEFAULT_BATCH_SIZE = 20
DEFAULT_WIKIDATA_BATCH_SIZE = 100
REQUEST_DELAY_S = 0.5  # be a reasonable citizen of a shared, free API

WIKIDATA_SPARQL_URL = "https://query.wikidata.org/sparql"
WIKIDATA_USER_AGENT = "YearthPipeline/0.1 (local dev script; geography-game dated-borders data pipeline)"


def pin(path: Path, payload: bytes) -> None:
    """Writes `payload` to `path` plus a .meta.json sidecar with a fetch
    timestamp and sha256, so downstream steps can tell what they're
    building from and whether a re-fetch actually changed anything."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    meta = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "sha256": hashlib.sha256(payload).hexdigest(),
        "bytes": len(payload),
    }
    path.with_suffix(path.suffix + ".meta.json").write_text(json.dumps(meta, indent=2))


def overpass(query: str, timeout_s: int) -> bytes:
    resp = requests.post(OVERPASS_URL, data={"data": query}, timeout=timeout_s + 60)
    resp.raise_for_status()
    return resp.content


def fetch_ohm_catalog(timeout_s: int = 120) -> list[int]:
    """Tags-only (no geometry) pull of every admin_level=2 relation OHM has
    ever recorded. Returns the list of relation ids for the geometry phase."""
    if CATALOG_PATH.exists():
        print(f"Catalog already cached at {CATALOG_PATH}", file=sys.stderr)
    else:
        print("Fetching OHM catalog (tags only, all history)...", file=sys.stderr)
        query = f"""
        [out:json][timeout:{timeout_s}];
        relation[admin_level=2][boundary=administrative];
        out tags;
        """.strip()
        payload = overpass(query, timeout_s)
        pin(CATALOG_PATH, payload)
        n = len(json.loads(payload).get("elements", []))
        print(f"Catalog: {n} relations -> {CATALOG_PATH} ({len(payload):,} bytes)", file=sys.stderr)

    data = json.loads(CATALOG_PATH.read_bytes())
    return [el["id"] for el in data["elements"]]


def fetch_ohm_geometry_batches(
    relation_ids: list[int], batch_size: int = DEFAULT_BATCH_SIZE, timeout_s: int = 180
) -> None:
    GEOMETRY_DIR.mkdir(parents=True, exist_ok=True)
    batches = [relation_ids[i : i + batch_size] for i in range(0, len(relation_ids), batch_size)]
    print(f"{len(batches)} geometry batches of up to {batch_size} relations each", file=sys.stderr)

    for i, batch_ids in enumerate(batches):
        out_path = GEOMETRY_DIR / f"batch_{i:04d}.json"
        if out_path.exists():
            continue
        id_list = ",".join(str(rid) for rid in batch_ids)
        query = f"[out:json][timeout:{timeout_s}];relation(id:{id_list});out geom;"
        payload = overpass(query, timeout_s)
        pin(out_path, payload)
        print(f"  batch {i + 1}/{len(batches)}: {len(payload):,} bytes -> {out_path.name}", file=sys.stderr)
        time.sleep(REQUEST_DELAY_S)


def fetch_ohm(catalog_only: bool, batch_size: int) -> None:
    relation_ids = fetch_ohm_catalog()
    if catalog_only:
        return
    fetch_ohm_geometry_batches(relation_ids, batch_size=batch_size)


def wikidata_sparql(query: str, timeout_s: int) -> bytes:
    resp = requests.get(
        WIKIDATA_SPARQL_URL,
        params={"query": query, "format": "json"},
        headers={"User-Agent": WIKIDATA_USER_AGENT, "Accept": "application/sparql-results+json"},
        timeout=timeout_s,
    )
    resp.raise_for_status()
    return resp.content


def wikidata_batch_query(qids: list[str]) -> str:
    """One item can show up on many OHM time-period relations (e.g. every
    `Austria` decade-relation tags the same Wikidata item), so this groups
    by item and aggregates multi-valued properties (a colony can have had
    more than one sovereign; an item can replace more than one predecessor)
    with GROUP_CONCAT rather than letting them cross-join into extra rows."""
    values = " ".join(f"wd:{q}" for q in qids)
    return f"""
    SELECT ?item ?itemLabel (SAMPLE(?inception) AS ?inception) (SAMPLE(?dissolved) AS ?dissolved)
           (GROUP_CONCAT(DISTINCT ?country; separator=";") AS ?countries)
           (GROUP_CONCAT(DISTINCT ?replaces; separator=";") AS ?replacesList)
           (GROUP_CONCAT(DISTINCT ?replacedBy; separator=";") AS ?replacedByList)
    WHERE {{
      VALUES ?item {{ {values} }}
      OPTIONAL {{ ?item wdt:P571 ?inception. }}
      OPTIONAL {{ ?item wdt:P576 ?dissolved. }}
      OPTIONAL {{ ?item wdt:P17 ?country. }}
      OPTIONAL {{ ?item wdt:P1365 ?replaces. }}
      OPTIONAL {{ ?item wdt:P1366 ?replacedBy. }}
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
    }}
    GROUP BY ?item ?itemLabel
    """.strip()


def collect_ohm_wikidata_qids() -> list[str]:
    """Unique Wikidata QIDs tagged directly on OHM relations (90% of the
    4,141-relation catalog carries one): the join key between an OHM
    boundary and Wikidata's names/dates/sovereign-relation data, no
    fuzzy name-matching needed."""
    data = json.loads(CATALOG_PATH.read_bytes())
    qids = {
        tag
        for el in data["elements"]
        if re.fullmatch(r"Q\d+", tag := el.get("tags", {}).get("wikidata", ""))
    }
    return sorted(qids, key=lambda q: int(q[1:]))


def fetch_wikidata(batch_size: int = DEFAULT_WIKIDATA_BATCH_SIZE, timeout_s: int = 60) -> None:
    if not CATALOG_PATH.exists():
        raise RuntimeError("OHM catalog not fetched yet -- run `python pipeline/fetch.py ohm --catalog-only` first")

    qids = collect_ohm_wikidata_qids()
    print(f"{len(qids)} unique Wikidata QIDs referenced by the OHM catalog", file=sys.stderr)

    WIKIDATA_DIR.mkdir(parents=True, exist_ok=True)
    batches = [qids[i : i + batch_size] for i in range(0, len(qids), batch_size)]
    print(f"{len(batches)} SPARQL batches of up to {batch_size} items each", file=sys.stderr)

    for i, batch in enumerate(batches):
        out_path = WIKIDATA_DIR / f"batch_{i:04d}.json"
        if out_path.exists():
            continue
        query = wikidata_batch_query(batch)
        payload = wikidata_sparql(query, timeout_s=timeout_s)
        pin(out_path, payload)
        n = len(json.loads(payload).get("results", {}).get("bindings", []))
        print(f"  batch {i + 1}/{len(batches)}: {n} rows -> {out_path.name}", file=sys.stderr)
        time.sleep(REQUEST_DELAY_S)


NATURAL_EARTH_URL = "https://naturalearth.s3.amazonaws.com/50m_cultural/ne_50m_admin_0_countries.zip"


def fetch_natural_earth(out_path: Path, timeout_s: int = 60) -> None:
    """Present-day country polygons (50m resolution — enough detail for a
    present-day anchor without the 10m dataset's much larger size), from
    Natural Earth's official S3 mirror. Pinned as the raw shapefile zip,
    same as OHM/Wikidata raw JSON — parsing happens in a later step."""
    if out_path.exists():
        print(f"Natural Earth data already cached at {out_path}", file=sys.stderr)
        return
    print("Fetching Natural Earth admin-0 countries (50m)...", file=sys.stderr)
    resp = requests.get(NATURAL_EARTH_URL, timeout=timeout_s)
    resp.raise_for_status()
    pin(out_path, resp.content)
    print(f"Natural Earth: {len(resp.content):,} bytes -> {out_path}", file=sys.stderr)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sources", nargs="*", choices=["ohm", "wikidata", "natural_earth"], default=["ohm"])
    parser.add_argument("--catalog-only", action="store_true", help="OHM: fetch only the tags-only catalog, skip geometry")
    parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE, help="OHM: relations per geometry request")
    args = parser.parse_args()

    if "ohm" in args.sources:
        fetch_ohm(catalog_only=args.catalog_only, batch_size=args.batch_size)
    if "wikidata" in args.sources:
        fetch_wikidata()
    if "natural_earth" in args.sources:
        fetch_natural_earth(RAW_DIR / "natural_earth" / "ne_50m_admin_0_countries.zip")


if __name__ == "__main__":
    main()
