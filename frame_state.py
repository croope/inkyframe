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


def get_mode() -> str:
    """Return "photo" or "dashboard"."""
    return "dashboard" if _load().get("mode") == "dashboard" else "photo"


def toggle_mode() -> str:
    new = "photo" if get_mode() == "dashboard" else "dashboard"
    _save({**_load(), "mode": new})
    return new
