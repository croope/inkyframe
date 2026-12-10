#!/usr/bin/env python3
"""
buttons.py — long-running listener for the Inky Impression's four buttons.

    A — toggle portrait / landscape and re-render
    B — cycle photos / Home Assistant dashboard / now playing
    C — toggle now playing (Music Assistant album art) and photos
    D — toggle auto-advance to a new image every AUTO_ADVANCE_SECONDS (photo / artwork modes)

Run it as a service; it also keeps the clock, calendar and other screens fresh, so no timer is needed.
"""

import signal
import sys
import threading
import time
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
_last_render = time.monotonic()
_AUTO_MODES = ("photo", "immich", "artwork")


def _current() -> tuple[Path | None, bool]:
    photo = gallery.current_photo()
    if photo is not None:
        return photo, False
    return artwork.current_artwork(), True


def _rerender() -> None:
    # Ignore presses while a refresh (~30s on e-paper) is already in progress
    if not _busy.acquire(blocking=False):
        return
    global _last_render
    try:
        with photoframe.display_lock():
            if photoframe.render_mode(_display, frame_state.get_mode()):
                return

        path, is_artwork = _current()
        if path is None:
            print("Nothing to re-render yet.")
            return
        with photoframe.display_lock():
            photoframe.render_to_display(_display, path, is_artwork)
    finally:
        _last_render = time.monotonic()
        _busy.release()


def _advance() -> None:
    global _last_render
    mode = frame_state.get_mode()
    if mode not in _AUTO_MODES or not _busy.acquire(blocking=False):
        return
    try:
        with photoframe.display_lock():
            if mode == "artwork":
                photoframe.render_artwork(_display)
            elif mode == "immich":
                photoframe.render_immich(_display, fresh=True)
            elif not photoframe.render_next_photo(_display):
                print("No photos or artwork to show.")
    finally:
        _last_render = time.monotonic()
        _busy.release()


def _refresh_loop() -> None:
    """Advance images while auto-advance is on; periodically refresh the other screens."""
    while True:
        time.sleep(5)
        mode    = frame_state.get_mode()
        elapsed = time.monotonic() - _last_render
        try:
            if mode in _AUTO_MODES:
                if frame_state.get_auto_advance() and elapsed >= config.AUTO_ADVANCE_SECONDS:
                    _advance()
            elif elapsed >= config.MODE_REFRESH_SECONDS.get(mode, 900):
                _rerender()
        except Exception as exc:
            print(f"Refresh failed: {exc!r}")


def on_toggle_orientation() -> None:
    if _busy.locked():
        return
    print(f"Orientation -> {frame_state.toggle_orientation()}")
    _rerender()


def on_cycle_mode() -> None:
    if _busy.locked():
        return
    print(f"Mode -> {frame_state.cycle_mode()}")
    _rerender()


def on_toggle_nowplaying() -> None:
    if _busy.locked():
        return
    print(f"Mode -> {frame_state.toggle_nowplaying()}")
    _rerender()


def on_toggle_auto_advance() -> None:
    if _busy.locked():
        return
    on = frame_state.toggle_auto_advance()
    print(f"Auto-advance -> {'on' if on else 'off'}")
    if on:
        _advance()


ACTIONS = {
    "A": on_toggle_orientation,
    "B": on_cycle_mode,
    "C": on_toggle_nowplaying,
    "D": on_toggle_auto_advance,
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
    threading.Thread(target=_refresh_loop, daemon=True).start()
    signal.pause()


if __name__ == "__main__":
    run()
