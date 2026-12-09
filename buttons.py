#!/usr/bin/env python3
"""
buttons.py — long-running listener for the Inky Impression's four buttons.

    A — toggle portrait / landscape and re-render
    B — toggle between photos and the Home Assistant weather/heating dashboard

Run it as a service alongside the timer-driven main.py (see README/systemd).
"""

import signal
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from gpiozero import Button  # type: ignore

import artwork
import config
import frame_state
import gallery
import main as photoframe

_busy = threading.Lock()
_display = None


def _current() -> tuple[Path | None, bool]:
    photo = gallery.current_photo()
    if photo is not None:
        return photo, False
    return artwork.current_artwork(), True


def _rerender() -> None:
    # Ignore presses while a refresh (~30s on e-paper) is already in progress
    if not _busy.acquire(blocking=False):
        return
    try:
        if frame_state.get_mode() == "dashboard":
            with photoframe.display_lock():
                photoframe.render_dashboard(_display)
            return

        path, is_artwork = _current()
        if path is None:
            print("Nothing to re-render yet.")
            return
        with photoframe.display_lock():
            photoframe.render_to_display(_display, path, is_artwork)
    finally:
        _busy.release()


def on_toggle_orientation() -> None:
    if _busy.locked():
        return
    print(f"Orientation -> {frame_state.toggle_orientation()}")
    _rerender()


def on_toggle_mode() -> None:
    if _busy.locked():
        return
    print(f"Mode -> {frame_state.toggle_mode()}")
    _rerender()


ACTIONS = {
    "A": on_toggle_orientation,
    "B": on_toggle_mode,
}


def run() -> None:
    global _display
    from inky.auto import auto  # type: ignore
    _display = auto()

    buttons = []
    for label, action in ACTIONS.items():
        btn = Button(config.BUTTON_PINS[label], pull_up=True, bounce_time=0.1)
        btn.when_pressed = lambda a=action: threading.Thread(target=a, daemon=True).start()
        buttons.append(btn)

    print("Listening for button presses.")
    signal.pause()


if __name__ == "__main__":
    run()
