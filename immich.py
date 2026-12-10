"""
immich.py — Pull a random "on this day" photo from an Immich server.

Looks through the same calendar day in each previous year, picks one photo at
random, and downloads Immich's preview-size JPEG (plenty for the panel, and
always a JPEG even if the original is HEIC). Falls back to a random photo from
the whole library when nothing was taken on this day.

The API key needs the asset.read and asset.view permissions.
"""

from __future__ import annotations

import json
import os
import random
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import List, Optional, Tuple

import config

_DATE_FILE = config.IMMICH_CACHE_FILE.with_suffix(".json")


def _request(path: str, body: Optional[dict] = None) -> bytes:
    headers = {"x-api-key": config.IMMICH_API_KEY, "Accept": "application/json"}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(
        f"{config.IMMICH_URL.rstrip('/')}/api{path}", data=data, headers=headers,
        method="POST" if body is not None else "GET",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read(30_000_000)


def _on_this_day() -> List[Tuple[str, str]]:
    today = date.today()
    found: List[Tuple[str, str]] = []
    for year in range(today.year - 1, today.year - 1 - config.IMMICH_YEARS_BACK, -1):
        try:
            start = date(year, today.month, today.day)
        except ValueError:  # 29 Feb in a non-leap year
            continue
        result = json.loads(_request("/search/metadata", {
            "type":        "IMAGE",
            "takenAfter":  f"{start}T00:00:00.000Z",
            "takenBefore": f"{start + timedelta(days=1)}T00:00:00.000Z",
            "size":        100,
        }))
        found += [(a["id"], a.get("localDateTime", "")) for a in result["assets"]["items"]]
    return found


def _random_any() -> List[Tuple[str, str]]:
    result = json.loads(_request("/search/random", {"type": "IMAGE", "size": 1}))
    return [(a["id"], a.get("localDateTime", "")) for a in result]


def current() -> Optional[Path]:
    """Return the cached photo if it was fetched today."""
    path = config.IMMICH_CACHE_FILE
    try:
        if datetime.fromtimestamp(path.stat().st_mtime).date() == date.today():
            return path
    except OSError:
        pass
    return None


def photo_date() -> Optional[str]:
    """Capture date of the cached photo, e.g. "9 Dec 2019"."""
    try:
        taken = date.fromisoformat(json.loads(_DATE_FILE.read_text())["taken"][:10])
        return f"{taken.day} {taken:%b %Y}"
    except Exception:
        return None


def fetch_new() -> Optional[Path]:
    """Download a new random photo into the cache file; None if Immich has nothing to show."""
    candidates = _on_this_day() or _random_any()
    if not candidates:
        return None

    asset_id, taken = random.choice(candidates)
    data = _request(f"/assets/{asset_id}/thumbnail?size=preview")
    tmp  = config.IMMICH_CACHE_FILE.with_suffix(".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, config.IMMICH_CACHE_FILE)
    _DATE_FILE.write_text(json.dumps({"taken": taken}))
    return config.IMMICH_CACHE_FILE
