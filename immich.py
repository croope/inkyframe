"""
immich.py — Pick photos from an Immich server.

Each new photo comes from a weighted choice of sources (config.IMMICH_WEIGHTS):
the same calendar day in earlier years, favourites, and a shared album that
family members add to from the Immich app. Recently shown photos are skipped.

Immich's preview-size JPEG is downloaded (plenty for the panel, and always a
JPEG even if the original is HEIC) into a small rolling cache, which is also
used when the server can't be reached.

The API key needs the asset.read, asset.view and album.read permissions.
"""

from __future__ import annotations

import json
import os
import random
import re
import threading
import urllib.error
import urllib.request
from datetime import date, timedelta
from pathlib import Path
from typing import List, Optional, Tuple

import config

Asset = Tuple[str, str]  # (id, localDateTime)

_lock  = threading.Lock()
_INDEX = config.IMMICH_CACHE_DIR / "index.json"
_ID    = re.compile(r"[0-9a-fA-F-]+")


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


def _assets(items) -> List[Asset]:
    # Ids become file names, so ignore anything that isn't a plain id
    return [(a["id"], a.get("localDateTime", "")) for a in items if _ID.fullmatch(a.get("id", ""))]


def _on_this_day() -> List[Asset]:
    today = date.today()
    found: List[Asset] = []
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
        found += _assets(result["assets"]["items"])
    return found


def _favourites() -> List[Asset]:
    return _assets(json.loads(_request("/search/random", {"type": "IMAGE", "isFavorite": True, "size": 100})))


def _frame_album() -> List[Asset]:
    match = next((a for a in json.loads(_request("/albums")) if a.get("albumName") == config.IMMICH_FRAME_ALBUM), None)
    if match is None:
        return []
    album = json.loads(_request(f"/albums/{match['id']}"))
    return _assets(a for a in album.get("assets", []) if a.get("type") == "IMAGE")


def _random_any() -> List[Asset]:
    return _assets(json.loads(_request("/search/random", {"type": "IMAGE", "size": 1})))


_POOLS = {"on_this_day": _on_this_day, "favourites": _favourites, "album": _frame_album}


def _choose(recent: List[str]) -> Optional[Asset]:
    """Weighted pick of a source, then a random photo from it that wasn't shown recently."""
    weights = {n: w for n, w in config.IMMICH_WEIGHTS.items()
               if w > 0 and n in _POOLS and (n != "album" or config.IMMICH_FRAME_ALBUM)}
    order: List[str] = []
    while weights:
        name = random.choices(list(weights), weights=list(weights.values()))[0]
        order.append(name)
        del weights[name]

    errors: List[Exception] = []
    fallback: List[Asset] = []
    for name in order:
        try:
            candidates = _POOLS[name]()
        except (urllib.error.HTTPError, ValueError, KeyError) as exc:
            # The server answered but this source failed (e.g. a missing permission): try the others.
            # Anything else means it is unreachable, so let the caller use the cache.
            errors.append(exc)
            continue
        fresh = [c for c in candidates if c[0] not in recent]
        if fresh:
            return random.choice(fresh)
        fallback = fallback or candidates
    if fallback:
        return random.choice(fallback)
    if errors and len(errors) == len(order):
        raise errors[-1]
    any_photo = _random_any()
    return random.choice(any_photo) if any_photo else None


# ---------------------------------------------------------------------------
# Rolling cache
# ---------------------------------------------------------------------------

def _load_index() -> dict:
    try:
        return json.loads(_INDEX.read_text())
    except Exception:
        return {}


def _save_index(index: dict) -> None:
    config.IMMICH_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = _INDEX.with_suffix(".tmp")
    tmp.write_text(json.dumps(index))
    os.replace(tmp, _INDEX)


def _path(asset_id: str) -> Path:
    return config.IMMICH_CACHE_DIR / f"{asset_id}.jpg"


def _download(asset_id: str) -> None:
    config.IMMICH_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = _path(asset_id).with_suffix(".tmp")
    tmp.write_bytes(_request(f"/assets/{asset_id}/thumbnail?size=preview"))
    os.replace(tmp, _path(asset_id))


def _from_cache(index: dict, recent: List[str]) -> Optional[Asset]:
    cached = [(i, p.get("taken", "")) for i, p in index.get("photos", {}).items() if _path(i).exists()]
    fresh = [c for c in cached if c[0] not in recent]
    pool = fresh or cached
    return random.choice(pool) if pool else None


def _evict(index: dict) -> None:
    """Drop the least recently used photos beyond IMMICH_CACHE_MAX (never the current one)."""
    files = sorted(config.IMMICH_CACHE_DIR.glob("*.jpg"), key=lambda p: p.stat().st_mtime)
    for path in files[:max(0, len(files) - config.IMMICH_CACHE_MAX)]:
        if path.stem != index.get("current"):
            path.unlink(missing_ok=True)
            index.get("photos", {}).pop(path.stem, None)


def current() -> Optional[Path]:
    """The photo chosen today, if there is one (a new day gets a new photo)."""
    index = _load_index()
    asset_id = index.get("current")
    if index.get("shown") == date.today().isoformat() and asset_id and _path(asset_id).exists():
        return _path(asset_id)
    return None


def photo_date() -> Optional[str]:
    """Capture date of the current photo, e.g. "9 Dec 2019"."""
    index = _load_index()
    try:
        taken = date.fromisoformat(index["photos"][index["current"]]["taken"][:10])
        return f"{taken.day} {taken:%b %Y}"
    except Exception:
        return None


def fetch_new() -> Optional[Path]:
    """Choose and download a new photo (or reuse a cached one if Immich is unreachable)."""
    with _lock:
        index  = _load_index()
        recent = index.get("recent", [])
        try:
            pick = _choose(recent)
            if pick is None:
                return None
            if _path(pick[0]).exists():
                os.utime(_path(pick[0]))
            else:
                _download(pick[0])
        except Exception as exc:
            pick = _from_cache(index, recent)
            if pick is None:
                raise
            print(f"Immich unavailable ({type(exc).__name__}); using a cached photo.")
            os.utime(_path(pick[0]))

        asset_id, taken = pick
        index.setdefault("photos", {})[asset_id] = {"taken": taken}
        index["current"] = asset_id
        index["shown"]   = date.today().isoformat()
        index["recent"]  = ([r for r in recent if r != asset_id] + [asset_id])[-config.IMMICH_NO_REPEAT:]
        _evict(index)
        _save_index(index)
        return _path(asset_id)
