"""
controller.py — Frame actions and the render worker, independent of how they are triggered.

Actions only change saved state and ask for a render; they never block. A
single worker thread renders after the requests have settled, so tapping a
button several times causes one panel refresh (~30s) instead of a queue of
them, and presses made during a refresh are not lost.
"""

from __future__ import annotations

import threading
import time
import traceback
from pathlib import Path
from typing import Callable, Optional

import artwork
import config
import frame_state
import gallery
import main as photoframe

IMAGE_MODES = ("photo", "immich", "artwork")


class Controller:
    def __init__(self, display, lock: Optional[Callable] = None) -> None:
        self._display = display
        self._lock    = lock or photoframe.display_lock
        self._cond    = threading.Condition()
        self._pending: Optional[str] = None   # "current" or "next"
        self._due     = 0.0
        self._busy    = False
        self._last_render = time.monotonic()

        threading.Thread(target=self._worker, daemon=True).start()
        threading.Thread(target=self._scheduler, daemon=True).start()

    # -- actions (called from button handlers) ------------------------------

    def refresh_or_next(self) -> None:
        mode = frame_state.get_mode()
        print(f"Refresh -> {'next image' if mode in IMAGE_MODES else mode}")
        self._request("next" if mode in IMAGE_MODES else "current")

    def toggle_auto_advance(self) -> None:
        on = frame_state.toggle_auto_advance()
        print(f"Auto-advance -> {'on' if on else 'off'}")
        # Only worth a panel refresh if the badge shows the change
        if config.SHOW_STATUS_BADGE and frame_state.get_mode() in IMAGE_MODES:
            self._request("current")

    def toggle_orientation(self) -> None:
        print(f"Orientation -> {frame_state.toggle_orientation()}")
        self._request("current")

    def next_mode(self) -> None:
        print(f"Mode -> {frame_state.cycle_mode()}")
        self._request("current")

    def toggle_status(self) -> None:
        print(f"Mode -> {frame_state.toggle_status()}")
        self._request("current")

    # -- internals ----------------------------------------------------------

    def _request(self, kind: str) -> None:
        with self._cond:
            if self._pending != "next":
                self._pending = kind
            self._due = time.monotonic() + config.BUTTON_SETTLE_SECONDS
            self._cond.notify_all()

    def _worker(self) -> None:
        while True:
            with self._cond:
                while self._pending is None or time.monotonic() < self._due:
                    wait = None if self._pending is None else max(0.0, self._due - time.monotonic())
                    self._cond.wait(wait)
                kind, self._pending = self._pending, None
                self._busy = True
            try:
                self._render(kind)
            except Exception:
                traceback.print_exc()
            finally:
                with self._cond:
                    self._busy = False
                    self._last_render = time.monotonic()

    def _render(self, kind: str) -> None:
        mode = frame_state.get_mode()
        with self._lock():
            if kind == "next" and mode in IMAGE_MODES:
                self._next_image(mode)
            else:
                self._show_current(mode)

    def _next_image(self, mode: str) -> None:
        if mode == "artwork":
            photoframe.render_artwork(self._display)
        elif mode == "immich":
            photoframe.render_immich(self._display, fresh=True)
        elif not photoframe.render_next_photo(self._display):
            print("No photos or artwork to show.")

    def _show_current(self, mode: str) -> None:
        if photoframe.render_mode(self._display, mode):
            return
        path, is_artwork = _current_photo()
        if path is None:
            print("Nothing to re-render yet.")
            return
        photoframe.render_to_display(self._display, path, is_artwork)

    def _scheduler(self) -> None:
        """Auto-advance images and keep the other screens fresh."""
        while True:
            time.sleep(5)
            try:
                with self._cond:
                    if self._pending is not None or self._busy:
                        continue
                    elapsed = time.monotonic() - self._last_render
                mode = frame_state.get_mode()
                if mode in IMAGE_MODES:
                    if frame_state.get_auto_advance() and elapsed >= config.AUTO_ADVANCE_SECONDS:
                        self._request("next")
                elif elapsed >= config.MODE_REFRESH_SECONDS.get(mode, 900):
                    self._request("current")
            except Exception:
                traceback.print_exc()


def _current_photo() -> tuple[Path | None, bool]:
    photo = gallery.current_photo()
    if photo is not None:
        return photo, False
    return artwork.current_artwork(), True
