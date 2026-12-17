"""
controller.py — Frame actions and the render worker, independent of how they are triggered.

Actions only change saved state and ask for a render; they never block. A
single worker thread renders after the requests have settled, so tapping a
button several times causes one panel refresh (~30s) instead of a queue of
them, and presses made during a refresh are not lost.
"""

from __future__ import annotations

import functools
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

import artwork
import config
import frame_state
import gallery
import hints
import main as photoframe

IMAGE_MODES = frame_state.PHOTO_MODES


def _ends_demo(method):
    """A button press during a demo only stops it, rather than also doing its usual action."""
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        if not self.stop_demo("button pressed"):
            return method(self, *args, **kwargs)
    return wrapper


class Controller:
    def __init__(self, display, lock: Optional[Callable] = None) -> None:
        self._display = display
        self._lock    = lock or photoframe.display_lock
        self._cond    = threading.Condition()
        self._pending: Optional[str] = None   # "current" or "next"
        self._force   = False                 # a person asked for this render
        self._due     = 0.0
        self._busy    = False
        self._last_render      = time.monotonic()
        self._last_render_wall = datetime.now()
        self._last_interaction = time.monotonic()
        self._quiet_seen       = False
        self._demo: Optional[dict] = None

        if frame_state.in_demo():   # the service restarted mid-demo
            print(f"Ended a leftover demo -> {frame_state.end_demo()}")

        threading.Thread(target=self._worker, daemon=True).start()
        threading.Thread(target=self._scheduler, daemon=True).start()

    # -- actions (called from button handlers) ------------------------------

    @_ends_demo
    def refresh_or_next(self) -> None:
        mode = frame_state.get_mode()
        print(f"Refresh -> {'next image' if mode in IMAGE_MODES else mode}")
        self._request("next" if mode in IMAGE_MODES else "current", by_user=True)

    @_ends_demo
    def toggle_auto_advance(self) -> None:
        on = frame_state.toggle_auto_advance()
        print(f"Auto-advance -> {'on' if on else 'off'}")
        # Only worth a panel refresh if the badge shows the change
        if config.SHOW_STATUS_BADGE and frame_state.get_mode() in IMAGE_MODES:
            self._request("current", by_user=True)
        else:
            self._touch()

    @_ends_demo
    def toggle_orientation(self) -> None:
        print(f"Orientation -> {frame_state.toggle_orientation()}")
        self._request("current", by_user=True)

    @_ends_demo
    def next_mode(self) -> None:
        print(f"Mode -> {frame_state.cycle_mode()}")
        self._request("current", by_user=True)

    @_ends_demo
    def toggle_status(self) -> None:
        print(f"Mode -> {frame_state.toggle_status()}")
        self._request("current", by_user=True)

    def toggle_demo(self) -> None:
        if not self.stop_demo("button pressed"):
            self.start_demo()

    def start_demo(self) -> None:
        modes = [m for m in config.DEMO_MODES if m in frame_state.MODES]
        if not modes:
            print("DEMO_MODES has no usable screens.")
            return
        with self._cond:
            frame_state.start_demo()
            self._demo = {"until": time.monotonic() + config.DEMO_DURATION_SECONDS, "modes": modes, "index": -1}
        print(f"Demo started: {len(modes)} screens for up to {config.DEMO_DURATION_SECONDS}s; any button stops it")
        self._demo_step()

    def stop_demo(self, reason: str) -> bool:
        """End a running demo and restore the earlier screen; False if none was running."""
        with self._cond:
            if self._demo is None:
                return False
            self._demo = None
            mode = frame_state.end_demo()
        print(f"Demo stopped ({reason}) -> {mode}")
        self._request("current", by_user=True)
        return True

    def _demo_step(self) -> None:
        with self._cond:
            if self._demo is None:
                return
            demo = self._demo
            demo["index"] = (demo["index"] + 1) % len(demo["modes"])
            mode = demo["modes"][demo["index"]]
        frame_state.set_mode(mode)
        print(f"Demo -> {mode}")
        self._request("next" if mode in IMAGE_MODES else "current", by_user=True)

    # -- internals ----------------------------------------------------------

    def _touch(self) -> None:
        self._last_interaction = time.monotonic()

    def _request(self, kind: str, by_user: bool = False) -> None:
        with self._cond:
            if by_user:
                self._touch()
                self._force = True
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
                force, self._force = self._force, False
                self._busy = True
            try:
                self._render(kind, force)
            except Exception:
                traceback.print_exc()
            finally:
                with self._cond:
                    self._busy = False
                    self._last_render      = time.monotonic()
                    self._last_render_wall = datetime.now()

    def _render(self, kind: str, force: bool) -> None:
        mode = frame_state.get_mode()
        with self._lock():
            photoframe.set_force_refresh(force)
            try:
                if kind == "next" and mode in IMAGE_MODES:
                    self._next_image(mode)
                else:
                    self._show_current(mode)
            finally:
                photoframe.set_force_refresh(False)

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

    def _go_home(self, reason: str) -> None:
        print(f"Mode -> {frame_state.go_home()} ({reason})")
        self._request("current")

    def _scheduler(self) -> None:
        """Auto-advance images, keep the other screens fresh, and send info screens home."""
        while True:
            time.sleep(5)
            try:
                self._tick()
            except Exception:
                traceback.print_exc()

    def _tick(self) -> None:
        with self._cond:
            if self._pending is not None or self._busy:
                return
            since = time.monotonic() - self._last_render
            wall  = self._last_render_wall
        if self._demo is not None:
            if time.monotonic() >= self._demo["until"]:
                self.stop_demo("finished")
            elif since >= config.DEMO_SECONDS:
                self._demo_step()
            return
        mode = frame_state.get_mode()

        if hints.in_quiet_hours():
            if not self._quiet_seen:
                self._quiet_seen = True
                if mode not in IMAGE_MODES:   # leave a photo up overnight
                    self._go_home("quiet hours")
            return
        self._quiet_seen = False

        if mode == "status":
            timeout = config.STATUS_TIMEOUT_SECONDS
        else:
            timeout = config.INFO_TIMEOUT_SECONDS if mode in config.INFO_MODES else 0
        if timeout and time.monotonic() - self._last_interaction >= timeout:
            self._go_home("timed out")
            return

        if mode in IMAGE_MODES:
            if frame_state.get_auto_advance() and since >= config.AUTO_ADVANCE_SECONDS:
                self._request("next")
        elif since >= hints.refresh_interval(mode, wall):
            self._request("current")


def _current_photo() -> tuple[Path | None, bool]:
    photo = gallery.current_photo()
    if photo is not None:
        return photo, False
    return artwork.current_artwork(), True
