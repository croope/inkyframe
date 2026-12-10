"""
frame_state.py — Runtime frame settings (orientation, display mode), persisted across runs.

config.FRAME_ORIENTATION is only the default orientation; once a button
changes a setting it is stored in config.ORIENTATION_FILE and takes precedence.
"""

from __future__ import annotations

import json

import config


def _load() -> dict:
    try:
        return json.loads(config.ORIENTATION_FILE.read_text())
    except Exception:
        return {}


def _save(data: dict) -> None:
    config.ORIENTATION_FILE.write_text(json.dumps(data))


def get_orientation() -> str:
    value = _load().get("orientation")
    return value if value in ("portrait", "landscape") else config.FRAME_ORIENTATION


def toggle_orientation() -> str:
    new = "landscape" if get_orientation() == "portrait" else "portrait"
    _save({**_load(), "orientation": new})
    return new


def get_auto_advance() -> bool:
    return bool(_load().get("auto_advance"))


def toggle_auto_advance() -> bool:
    new = not get_auto_advance()
    _save({**_load(), "auto_advance": new})
    return new


MODES = ("photo", "immich", "dashboard", "nowplaying", "clock", "calendar", "quote", "artwork")


def get_mode() -> str:
    mode = _load().get("mode")
    return mode if mode in MODES else "photo"


def set_mode(mode: str) -> str:
    _save({**_load(), "mode": mode})
    return mode


def cycle_mode() -> str:
    cycle   = [m for m in config.MODE_CYCLE if m in MODES] or ["photo"]
    current = get_mode()
    return set_mode(cycle[(cycle.index(current) + 1) % len(cycle)] if current in cycle else cycle[0])


def toggle_nowplaying() -> str:
    return set_mode("photo" if get_mode() == "nowplaying" else "nowplaying")
