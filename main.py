#!/usr/bin/env python3
"""
photoframe — a polished digital picture frame for the Pimoroni Inky Impression.

Usage
-----
    python3 main.py

Designed to be called by a systemd timer or cron job at whatever interval
you like (UPDATE_INTERVAL in config.py is a hint for the timer, not enforced
here).

File layout
-----------
    photoframe/
        main.py         ← this file
        config.py       ← all user-facing settings
        gallery.py      ← shuffled playlist management
        metadata.py     ← EXIF / GPS extraction, SQLite cache
        face_detect.py  ← OpenCV face detection (optional)
        layouts.py      ← layout engine and overlay drawing
        weather.py      ← OpenWeatherMap fetch + 1-hour cache
        artwork.py      ← art-mode fallback (~/Artwork)
"""

import hashlib
import inspect
import sys
from pathlib import Path

# Allow running directly from the project directory without installation
sys.path.insert(0, str(Path(__file__).parent))

# Uncomment for HEIC / HEIF support (pip install pillow-heif):
from pillow_heif import register_heif_opener
register_heif_opener()

from PIL import Image, ImageEnhance, ImageOps

import agenda
import artwork
import config
import dashboard
import forecast
import frame_state
import gallery
import homeassistant
import hints
import immich
import layouts
import metadata
import nowplaying
import panel
import status
import weatherview


# ---------------------------------------------------------------------------
# Image enhancement
# ---------------------------------------------------------------------------

WARMTH_BOOST_CONFIG = {
    'red_boost': 1.15,      # +15% red
    'green_reduce': 0.92,   # -8% green
    'blue_reduce': 0.75,    # -25% blue
    'brightness': 1.12,     # +12% brightness
    'saturation': 0.3       # Very low saturation for Spectra
}

def _enhance(img: Image.Image) -> Image.Image:
    """Gentle colour/contrast boost that suits e-paper's limited gamut."""
    img = ImageEnhance.Contrast(img).enhance(1.12)
    img = ImageEnhance.Color(img).enhance(1.05)
    img = ImageEnhance.Sharpness(img).enhance(1.10)
    return img

def _apply_warmth_boost(img: Image.Image) -> Image.Image:
    """
    Apply aggressive warmth boost via RGB channel adjustments.
    Boosts red, reduces blue to add warmth to skin tones.
    """
    # Step 1: Increase brightness
    brightness = ImageEnhance.Brightness(img)
    img = brightness.enhance(WARMTH_BOOST_CONFIG['brightness'])

    # Step 2: Channel balancing for warmth
    r, g, b = img.split()

    r_enhancer = ImageEnhance.Brightness(r)
    r = r_enhancer.enhance(WARMTH_BOOST_CONFIG['red_boost'])

    g_enhancer = ImageEnhance.Brightness(g)
    g = g_enhancer.enhance(WARMTH_BOOST_CONFIG['green_reduce'])

    b_enhancer = ImageEnhance.Brightness(b)
    b = b_enhancer.enhance(WARMTH_BOOST_CONFIG['blue_reduce'])

    img = Image.merge('RGB', (r, g, b))

    return img


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def display_lock():
    """Serialise display refreshes between the timer run and the button listener."""
    import fcntl
    from contextlib import contextmanager

    @contextmanager
    def _lock():
        with open(config.LOCK_FILE, "w") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)

    return _lock()


def render_to_display(display, photo_path: Path, is_artwork: bool, date_text: str | None = None) -> None:
    """Render photo_path for the current frame orientation and push it to the display."""
    # Orientation may have been toggled by a button since config was loaded
    config.FRAME_ORIENTATION = frame_state.get_orientation()

    width   = display.width
    height  = display.height

    # If the frame is mounted in portrait, swap the canvas dimensions so
    # layouts treat the rotated frame as the working area.
    if config.FRAME_ORIENTATION == "portrait":
        width, height = height, width

    # Ensure the metadata cache table exists
    metadata.init_db()

    print(f"Image : {photo_path}")

    # -----------------------------------------------------------------------
    # Load, orient, and enhance
    # -----------------------------------------------------------------------
    img = Image.open(photo_path)
    exif = img.getexif()                 # before any conversion, which drops it
    img = ImageOps.exif_transpose(img)   # correct camera rotation silently
    img = img.convert("RGB")
    #img = _enhance(img)
    img = _apply_warmth_boost(img)

    # -----------------------------------------------------------------------
    # Metadata (cached after the first run)
    # -----------------------------------------------------------------------
    meta = metadata.analyse(photo_path, img, exif)

    print(
        f"Orient: {meta['orientation']}  "
        f"Faces: {meta['face_count']}  "
        f"Date: {meta.get('exif_date') or '—'}"
    )

    # -----------------------------------------------------------------------
    # Render
    # -----------------------------------------------------------------------
    if is_artwork:
        final = layouts.gallery_layout(img, width, height)
    else:
        final = layouts.render(img, meta, width, height)

    label = " · ".join(
        part for part in (
            metadata.get_location(meta) if config.SHOW_LOCATION and not is_artwork else None,
            date_text,
        ) if part
    )
    if label:
        layouts.add_date_label(final, label)

    # -----------------------------------------------------------------------
    # Push to display
    # -----------------------------------------------------------------------
    _push(display, final)

    print("Done.")


def _canvas_size(display) -> tuple[int, int]:
    config.FRAME_ORIENTATION = frame_state.get_orientation()
    width, height = display.width, display.height
    if config.FRAME_ORIENTATION == "portrait":
        width, height = height, width
    return width, height


def render_dashboard(display) -> None:
    """Render the Home Assistant weather/heating screen and push it to the display."""
    width, height = _canvas_size(display)
    _push(display, dashboard.render(homeassistant.get_dashboard_data(), width, height), ui=True)
    print("Done.  Dashboard")


def render_nowplaying(display) -> None:
    """Render the Music Assistant now-playing screen and push it to the display."""
    width, height = _canvas_size(display)
    data = homeassistant.get_now_playing()
    hints.remember("nowplaying", data.get("state"))
    if data.get("art") is not None:
        data["art"] = _apply_warmth_boost(data["art"])
    _push(display, nowplaying.render(data, width, height))
    print(f"Done.  Now playing: {data.get('title')!r}")


def render_weather(display) -> None:
    width, height = _canvas_size(display)
    _push(display, weatherview.render(forecast.get_forecast(), width, height), ui=True)
    print("Done.  Weather")


def render_calendar(display) -> None:
    width, height = _canvas_size(display)
    _push(display, agenda.render(agenda.get_week(), width, height), ui=True)
    print("Done.  Calendar")


def render_artwork(display) -> None:
    path = artwork.get_artwork()
    if path is None:
        width, height = _canvas_size(display)
        _push(display, nowplaying.render({"error": "No artwork in ARTWORK_DIR"}, width, height), ui=True)
        return
    render_to_display(display, path, True)


def render_immich(display, fresh: bool = False) -> None:
    """Show an Immich "on this day" photo: a new one if fresh, else today's cached one."""
    try:
        path  = immich.fetch_new() if fresh else (immich.current() or immich.fetch_new())
        error = None if path else "No photos found in Immich"
    except Exception as exc:
        path, error = None, f"Immich unavailable ({type(exc).__name__})"

    if path is None:
        print(error)
        if not fresh:
            width, height = _canvas_size(display)
            _push(display, nowplaying.render({"error": error}, width, height), ui=True)
        return
    render_to_display(display, path, False, date_text=immich.photo_date())


def render_status(display) -> None:
    width, height = _canvas_size(display)
    _push(display, status.render(status.collect(), width, height), badge=False, ui=True)
    print("Done.  Status")


_MODES = {
    "immich":     render_immich,
    "status":     render_status,
    "dashboard":  render_dashboard,
    "nowplaying": render_nowplaying,
    "weather":    render_weather,
    "calendar":   render_calendar,
    "artwork":    render_artwork,
}


def render_mode(display, mode: str) -> bool:
    """Render a non-photo mode; return False if mode is "photo"."""
    if mode not in _MODES:
        return False
    _MODES[mode](display)
    return True


_force_refresh = False


def set_force_refresh(force: bool) -> None:
    """While set, _push refreshes the panel even if the image is identical to the last one."""
    global _force_refresh
    _force_refresh = force


def _badge_text() -> str:
    mode  = frame_state.get_mode()
    label = frame_state.MODE_LABELS.get(mode, mode)
    if frame_state.in_demo():
        return f"Demo · {label}"
    if mode in ("photo", "immich", "artwork") and frame_state.get_auto_advance():
        return f"{label} · auto"
    return label


def _set_image(display, img: Image.Image, saturation: float | None = None) -> None:
    if saturation is not None and "saturation" in inspect.signature(display.set_image).parameters:
        display.set_image(img, saturation=saturation)
    else:
        display.set_image(img)


def _push(display, final: Image.Image, badge: bool = True, ui: bool = False) -> None:
    """Send final to the panel. ui=True is for screens drawn in the panel's own colours:
    they are snapped to those colours and the library's dithering is turned off."""
    if badge and config.SHOW_STATUS_BADGE:
        layouts.add_status_badge(final, _badge_text())

    rotation = config.DISPLAY_ROTATION[config.FRAME_ORIENTATION]
    if rotation:
        final = final.rotate(rotation, expand=True)
    if ui:
        final = panel.snap(final)

    # A ~30s panel refresh is pointless when the picture hasn't changed
    digest = hashlib.sha1(final.tobytes()).hexdigest()
    if not _force_refresh and digest == frame_state.get_image_hash():
        print("Unchanged; skipping panel refresh.")
        return

    # Saturation 0 makes the library's palette the pure colours we drew with, so nothing is dithered
    _set_image(display, final, saturation=0.0 if ui else None)
    display.show()
    frame_state.mark_rendered(digest)


def render_next_photo(display) -> bool:
    """Advance the playlist (falling back to artwork) and render; False if nothing to show."""
    photo_path = gallery.next_photo()
    is_artwork = photo_path is None

    if is_artwork:
        photo_path = artwork.get_artwork()

    if photo_path is None:
        return False

    render_to_display(display, photo_path, is_artwork)
    return True


def main() -> None:
    # Initialise display first so we fail fast if the hardware isn't present
    if hints.in_quiet_hours():
        print("Quiet hours; skipping refresh.")
        return
    from inky.auto import auto  # type: ignore
    display = auto()

    # In dashboard / now-playing mode the timer just refreshes that screen
    mode = frame_state.get_mode()
    if mode != "photo":
        with display_lock():
            render_mode(display, mode)
        return

    with display_lock():
        shown = render_next_photo(display)

    if not shown:
        print(
            "No photos found in PHOTO_DIR and no artwork found in ARTWORK_DIR.\n"
            f"  PHOTO_DIR   = {config.PHOTO_DIR}\n"
            f"  ARTWORK_DIR = {config.ARTWORK_DIR}\n"
            "Add some images and try again."
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
