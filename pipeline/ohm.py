"""Queries for OpenHistoricalMap's date-aware Overpass API.

OHM runs its own Overpass instance (not the regular OSM one) that
understands start_date/end_date tags and can answer "what existed on
date X" directly via the `(if: ...)` filter syntax. See:
https://wiki.openstreetmap.org/wiki/OpenHistoricalMap/Overpass
"""

from __future__ import annotations

import requests

OVERPASS_URL = "https://overpass-api.openhistoricalmap.org/api/interpreter"


def admin0_query(as_of: str, timeout_s: int = 180) -> str:
    """Overpass QL for every admin_level=2 relation valid on `as_of` (YYYY-MM-DD)."""
    return f"""
    [out:json][timeout:{timeout_s}];
    relation[admin_level=2][boundary=administrative](if:
      t['start_date'] <= '{as_of}' &&
      (!is_tag('end_date') || t['end_date'] > '{as_of}')
    );
    out geom;
    """.strip()


def fetch_admin0(as_of: str, timeout_s: int = 180) -> dict:
    """Runs admin0_query against the live OHM Overpass API and returns the parsed JSON."""
    query = admin0_query(as_of, timeout_s=timeout_s)
    resp = requests.post(OVERPASS_URL, data={"data": query}, timeout=timeout_s + 30)
    resp.raise_for_status()
    return resp.json()
