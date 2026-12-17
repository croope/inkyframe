"""
layouts.py — Layout engine.

Chooses the right display style for each image and composites the final
PIL Image that is pushed to the Inky Impression.

Layout selection matrix
-----------------------
Orientation  STYLE setting   Result
-----------  -------------   ------
panorama     any             Letterboxed elegantly; bars filled with bg colour
portrait     any             Blurred copy fills screen; sharp photo centred
                             (BLUR_PORTRAITS=False → gallery mount instead)
landscape    "gallery"       Classic mount with a thin border
landscape    "auto"          Near-full-screen, thin side mounts; face-aware
square       any             Gallery mount

Overlays (all optional):
  • Clock     — top-right, small
  • Paper texture — subtle noise on the background (requires numpy)

Day / night theme:
  • Day   → cream  background, warm-grey caption
  • Night → charcoal background, light-grey caption
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import List, Optional, Tuple

from PIL import (
    Image,
    ImageDraw,
    ImageEnhance,
    ImageFilter,
    ImageFont,
    ImageOps,
)

import config
from panel import BLACK, WHITE
# ---------------------------------------------------------------------------
# Colours: only the panel's own, so flat areas never dither
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Day / night helpers
# ---------------------------------------------------------------------------

def _is_night() -> bool:
    if config.DAY_NIGHT == "day":
        return False
    if config.DAY_NIGHT == "night":
        return True
    # Auto mode — use a simple sunrise/sunset calculation
    now   = datetime.now()
    hour  = now.hour + now.minute / 60
    try:
        rise, set_ = _sun_times(config.LATITUDE, config.LONGITUDE, now)
    except Exception:
        rise, set_ = 6.5, 20.5
    return hour < rise or hour > set_


def _sun_times(lat: float, lon: float, dt: datetime) -> Tuple[float, float]:
    """Approximate civil sunrise/sunset in decimal hours (local solar time)."""
    doy = dt.timetuple().tm_yday
    B   = math.radians((360 / 365) * (doy - 81))
    lat_r = math.radians(lat)
    decl  = math.radians(23.45 * math.sin(B))
    ha    = math.acos(-math.tan(lat_r) * math.tan(decl))
    return 12 - math.degrees(ha) / 15, 12 + math.degrees(ha) / 15


def _bg() -> Tuple[int, int, int]:
    return BLACK if _is_night() else WHITE


def ink() -> Tuple[int, int, int]:
    return WHITE if _is_night() else BLACK


def _caption_col() -> Tuple[int, int, int]:
    # There is no grey on a 6-colour panel, so secondary text differs by size and weight instead
    return ink()


def _border_col() -> Tuple[int, int, int]:
    return ink()


# ---------------------------------------------------------------------------
# Paper texture
# ---------------------------------------------------------------------------

def _make_canvas(width: int, height: int, texture: bool = True) -> Image.Image:
    """Return a background canvas, optionally with subtle paper grain."""
    bg = _bg()
    if texture and config.PAPER_TEXTURE:
        try:
            import numpy as np  # type: ignore
            # ±6 per channel — about 2-3 % variation; fixed seed so identical screens hash identically
            noise = np.random.default_rng(0).integers(-6, 7, (height, width, 3), dtype=np.int16)
            base  = np.array(bg, dtype=np.int16)
            arr   = np.clip(base + noise, 0, 255).astype(np.uint8)
            return Image.fromarray(arr, "RGB")
        except ImportError:
            pass
    return Image.new("RGB", (width, height), bg)


# ---------------------------------------------------------------------------
# Font cache
# ---------------------------------------------------------------------------

_font_cache: dict = {}


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    key = (size, bold)
    if key not in _font_cache:
        path = config.FONT_BOLD if bold else config.FONT
        try:
            _font_cache[key] = ImageFont.truetype(path, size)
        except Exception:
            _font_cache[key] = ImageFont.load_default()
    return _font_cache[key]


# ---------------------------------------------------------------------------
# Overlay drawing helpers
# ---------------------------------------------------------------------------

def _draw_clock(
    draw:   ImageDraw.ImageDraw,
    width:  int,
    height: int,
    colour: Tuple[int, int, int],
) -> None:
    text = datetime.now().strftime("%H:%M")
    f    = _font(config.FONT_SIZE_SMALL)
    box  = draw.textbbox((0, 0), text, font=f)
    tw   = box[2] - box[0]
    x    = width - config.MARGIN - tw
    y    = config.MARGIN
    draw.text((x, y), text, fill=colour, font=f)


def _add_overlays(
    draw:    ImageDraw.ImageDraw,
    width:   int,
    height:  int,
    colour:  Tuple[int, int, int],
) -> None:
    """Draw the optional clock."""
    if config.SHOW_CLOCK:
        _draw_clock(draw, width, height, colour)


def _corner_label(img: Image.Image, text: str, left: bool) -> None:
    """Small white-on-black-outline text in a bottom corner, drawn in place."""
    ImageDraw.Draw(img).text(
        (14 if left else img.width - 14, img.height - 12), text,
        anchor="lb" if left else "rb", font=_font(config.FONT_SIZE_SMALL),
        fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0),
    )


def add_date_label(img: Image.Image, text: str) -> None:
    _corner_label(img, text, left=False)


def add_status_badge(img: Image.Image, text: str) -> None:
    _corner_label(img, text, left=True)


# ---------------------------------------------------------------------------
# Individual layouts
# ---------------------------------------------------------------------------

def landscape_layout(
    img:        Image.Image,
    width:      int,
    height:     int,
    face_rects: List,
) -> Image.Image:
    """
    Near-full-screen landscape.

    When STYLE is "auto" the image is face-aware cropped to fill the screen.
    When STYLE is "gallery" it is fitted inside the mount with no cropping.
    """
    canvas   = _make_canvas(width, height)
    usable_w = width
    usable_h = height

    if config.STYLE == "auto":
        from face_detect import face_aware_crop
        photo = face_aware_crop(img, usable_w, usable_h, face_rects)
    else:
        photo = img.copy()
        photo.thumbnail((usable_w, usable_h), Image.Resampling.LANCZOS)

    x = (width  - photo.width)  // 2
    y = (height - photo.height) // 2
    canvas.paste(photo, (x, y))

    _add_overlays(ImageDraw.Draw(canvas), width, height, _caption_col())
    return canvas


def portrait_layout(
    img:        Image.Image,
    width:      int,
    height:     int,
) -> Image.Image:
    """
    Portrait photo on a blurred copy of itself (BLUR_PORTRAITS=True),
    or a plain gallery mount (BLUR_PORTRAITS=False).
    """
    if config.BLUR_PORTRAITS:
        # Background: scale to fill, blur heavily, then darken/lighten
        bg = ImageOps.fit(img, (width, height), Image.Resampling.LANCZOS)
        bg = bg.filter(ImageFilter.GaussianBlur(radius=22))
        brightness = 0.35 if _is_night() else 0.55
        bg     = ImageEnhance.Brightness(bg).enhance(brightness)
        canvas = bg.convert("RGB")
    else:
        canvas = _make_canvas(width, height)

    # Foreground: fit without cropping
    photo = img.copy()
    photo.thumbnail(
        (width - config.MARGIN * 2, height - config.MARGIN * 2),
        Image.Resampling.LANCZOS,
    )
    x = (width  - photo.width)  // 2
    y = (height - photo.height) // 2
    canvas.paste(photo, (x, y))

    _add_overlays(ImageDraw.Draw(canvas), width, height, _caption_col())
    return canvas


def landscape_on_portrait_layout(
    img:     Image.Image,
    width:   int,
    height:  int,
) -> Image.Image:
    """
    Landscape photo on a portrait frame.

    Scales the photo to fill the full canvas width (no side cropping).
    A blurred, darkened copy of the photo fills the bands above and below
    instead of a flat background colour.
    """
    # Blurred background — scale to fill the whole canvas
    bg = ImageOps.fit(img, (width, height), Image.Resampling.LANCZOS)
    bg = bg.filter(ImageFilter.GaussianBlur(radius=22))
    brightness = 0.35 if _is_night() else 0.55
    bg     = ImageEnhance.Brightness(bg).enhance(brightness)
    canvas = bg.convert("RGB")

    # Foreground: scale to full width, no horizontal cropping
    scale  = width / img.width
    new_h  = int(img.height * scale)
    photo  = img.resize((width, new_h), Image.Resampling.LANCZOS)

    y = max(0, (height - new_h) // 2)
    canvas.paste(photo, (0, y))

    _add_overlays(ImageDraw.Draw(canvas), width, height, _caption_col())
    return canvas


def panorama_layout(
    img:     Image.Image,
    width:   int,
    height:  int,
) -> Image.Image:
    """
    Wide panorama letterboxed elegantly.

    The image is scaled to fill the full width; the background colour fills
    the bars above and below.
    """
    canvas = _make_canvas(width, height)

    # Scale to fill width exactly (no horizontal cropping)
    scale   = width / img.width
    new_h   = int(img.height * scale)
    photo   = img.resize((width, new_h), Image.Resampling.LANCZOS)

    y = max(0, (height - new_h) // 2)
    canvas.paste(photo, (0, y))

    _add_overlays(ImageDraw.Draw(canvas), width, height, _caption_col())
    return canvas


def gallery_layout(
    img:    Image.Image,
    width:  int,
    height: int,
) -> Image.Image:
    """Classic gallery mount: background surround and a fine border."""
    canvas = _make_canvas(width, height)

    photo = img.copy()
    photo.thumbnail(
        (width - config.MARGIN * 2, height - config.MARGIN * 2),
        Image.Resampling.LANCZOS,
    )
    x = (width  - photo.width)  // 2
    y = (height - photo.height) // 2
    canvas.paste(photo, (x, y))

    draw = ImageDraw.Draw(canvas)
    draw.rectangle(
        (x - 2, y - 2, x + photo.width + 2, y + photo.height + 2),
        outline=_border_col(),
        width=1,
    )
    _add_overlays(draw, width, height, _caption_col())
    return canvas


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

def render(
    img:    Image.Image,
    meta:   dict,
    width:  int,
    height: int,
) -> Image.Image:
    """
    Choose the best layout for this image and return the final PIL Image.
    """
    orientation  = meta.get("orientation", "landscape")
    face_rects   = meta.get("face_rects", [])

    if orientation == "panorama":
        return panorama_layout(img, width, height)

    if orientation == "portrait":
        if config.FRAME_ORIENTATION == "portrait" and config.STYLE == "auto":
            # Photo and frame share orientation — fill the canvas like landscape does
            return landscape_layout(img, width, height, face_rects)
        return portrait_layout(img, width, height)

    if orientation == "landscape":
        if config.FRAME_ORIENTATION == "portrait" and config.STYLE == "auto":
            return landscape_on_portrait_layout(img, width, height)
        if config.STYLE == "auto":
            return landscape_layout(img, width, height, face_rects)

    # square, or landscape with STYLE="gallery"
    return gallery_layout(img, width, height)
