"""
frame_state.py — Runtime frame orientation, persisted across runs.

config.FRAME_ORIENTATION is only the default; once a button toggles it the
choice is stored in config.ORIENTATION_FILE and takes precedence.
"""

from __future__ import annotations

import json

import config


def get_orientation() -> str:
    try:
        value = json.loads(config.ORIENTATION_FILE.read_text()).get("orientation")
        if value in ("portrait", "landscape"):
            return value
    except Exception:
        pass
    return config.FRAME_ORIENTATION


def toggle_orientation() -> str:
    new = "landscape" if get_orientation() == "portrait" else "portrait"
    config.ORIENTATION_FILE.write_text(json.dumps({"orientation": new}))
    return new
