"""
frame_state.py — Runtime frame settings (orientation, display mode), persisted across runs.

config.FRAME_ORIENTATION is only the default orientation; once a button
changes a setting it is stored in config.ORIENTATION_FILE and takes precedence.
"""

from __future__ import annotations

import functools
import json
import os
import threading
from datetime import datetime

import config

# Button threads and the render worker both read-modify-write the state file
_lock = threading.RLock()


def _locked(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        with _lock:
            return fn(*args, **kwargs)
    return wrapper


def _load() -> dict:
    try:
        return json.loads(config.ORIENTATION_FILE.read_text())
    except Exception:
        return {}


def _save(data: dict) -> None:
    tmp = config.ORIENTATION_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    os.replace(tmp, config.ORIENTATION_FILE)


def get_orientation() -> str:
    value = _load().get("orientation")
    return value if value in ("portrait", "landscape") else config.FRAME_ORIENTATION


@_locked
def toggle_orientation() -> str:
    new = "landscape" if get_orientation() == "portrait" else "portrait"
    _save({**_load(), "orientation": new})
    return new


def get_auto_advance() -> bool:
    return bool(_load().get("auto_advance"))


@_locked
def toggle_auto_advance() -> bool:
    new = not get_auto_advance()
    _save({**_load(), "auto_advance": new})
    return new


MODES = ("photo", "immich", "dashboard", "nowplaying", "weather", "calendar", "artwork", "status")
PHOTO_MODES = ("photo", "immich", "artwork")

MODE_LABELS = {
    "photo": "Photos", "immich": "Immich", "dashboard": "Dashboard", "nowplaying": "Now playing",
    "weather": "Weather", "calendar": "Calendar", "artwork": "Artwork", "status": "Status",
}


def _with_mode(state: dict, mode: str) -> dict:
    """State with a new mode; photo modes are remembered as the one to return to."""
    return {**state, "mode": mode, **({"home_mode": mode} if mode in PHOTO_MODES else {})}


@_locked
def mark_rendered(image_hash: str | None = None) -> None:
    state = {**_load(), "last_render": datetime.now().isoformat(timespec="seconds")}
    if image_hash is not None:
        state["image_hash"] = image_hash
    _save(state)


def get_image_hash() -> str | None:
    return _load().get("image_hash")


def get_last_render() -> datetime | None:
    try:
        return datetime.fromisoformat(_load()["last_render"])
    except Exception:
        return None


def get_mode() -> str:
    mode = _load().get("mode")
    return mode if mode in MODES else "photo"


@_locked
def set_mode(mode: str) -> str:
    _save(_with_mode(_load(), mode))
    return mode


def get_previous_mode() -> str:
    """The mode that was active before Status was opened."""
    return _load().get("previous_mode", "photo")


def get_home_mode() -> str:
    """The photo mode last used, which info screens return to."""
    mode = _load().get("home_mode")
    return mode if mode in PHOTO_MODES else "photo"


@_locked
def go_home() -> str:
    return set_mode(get_home_mode())


@_locked
def cycle_mode() -> str:
    cycle = [m for m in config.MODE_CYCLE if m in MODES] or ["photo"]
    state = _load()
    current = get_mode()
    if current == "status":
        # Continue from where we were before Status was opened
        current = state.get("previous_mode", "photo")
    new = cycle[(cycle.index(current) + 1) % len(cycle)] if current in cycle else cycle[0]
    _save(_with_mode(state, new))
    return new


@_locked
def toggle_status() -> str:
    """Open the Status screen, or return to the mode it was opened from."""
    state = _load()
    if get_mode() == "status":
        new = state.get("previous_mode", "photo")
        _save(_with_mode(state, new))
        return new
    _save({**state, "previous_mode": get_mode(), "mode": "status"})
    return "status"


@_locked
def start_demo() -> None:
    """Remember where to return to; the demo itself steps through modes with set_mode."""
    _save({**_load(), "demo_restore": {"mode": get_mode(), "home_mode": get_home_mode()}})


def in_demo() -> bool:
    return "demo_restore" in _load()


@_locked
def end_demo() -> str:
    """Put the mode back as it was before the demo and return it."""
    state = _load()
    saved = state.pop("demo_restore", None) or {}
    if saved.get("mode") in MODES:
        state["mode"] = saved["mode"]
    if saved.get("home_mode") in PHOTO_MODES:
        state["home_mode"] = saved["home_mode"]
    _save(state)
    return state["mode"] if state.get("mode") in MODES else "photo"
