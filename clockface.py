"""
clockface.py — Analog clock with date, digital time and weather.

The e-paper refresh takes ~30s and only happens on the timer interval, so
the hands are accurate to the last refresh. There is no second hand.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Optional

from PIL import Image, ImageDraw

import config
import layouts

_FLAME = (200, 60, 40)
_SS    = 3  # supersampling factor for smooth edges


def _face(d: int, now: datetime, ink, dim) -> Image.Image:
    size  = d * _SS
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw  = ImageDraw.Draw(layer)
    c, r  = size / 2, size / 2 - 4 * _SS

    def pt(angle: float, dist: float):
        a = math.radians(angle)
        return c + math.sin(a) * dist, c - math.cos(a) * dist

    draw.ellipse((c - r, c - r, c + r, c + r), outline=ink, width=3 * _SS)
    for i in range(60):
        major = i % 5 == 0
        inner = r * (0.86 if major else 0.93)
        draw.line((pt(i * 6, inner), pt(i * 6, r * 0.97)),
                  fill=ink if major else dim, width=(3 if major else 1) * _SS)

    def hand(angle: float, length: float, width: int, colour) -> None:
        tip = pt(angle, r * length)
        draw.line((pt(angle, -r * 0.08), tip), fill=colour, width=width * _SS)
        for p in (tip, pt(angle, -r * 0.08)):
            w = width * _SS / 2
            draw.ellipse((p[0] - w, p[1] - w, p[0] + w, p[1] + w), fill=colour)

    hand(((now.hour % 12) + now.minute / 60) * 30, 0.50, 7, ink)
    hand(now.minute * 6, 0.80, 5, ink)
    dot = 6 * _SS
    draw.ellipse((c - dot, c - dot, c + dot, c + dot), fill=_FLAME)
    return layer.resize((d, d), Image.Resampling.LANCZOS)


def render(width: int, height: int, weather_text: Optional[str] = None) -> Image.Image:
    img   = layouts._make_canvas(width, height)
    draw  = ImageDraw.Draw(img)
    night = layouts._is_night()
    dim   = layouts._caption_col()
    ink   = (240, 235, 228) if night else (30, 28, 26)
    m     = config.MARGIN
    s     = min(width, height) / 480
    f     = lambda size, bold=False: layouts._font(max(10, int(size * s)), bold)
    now   = datetime.now()

    landscape = width >= height
    d = min(height - 2 * m, int(width * 0.5)) if landscape else min(width - 2 * m, int(height * 0.55))
    fx, fy = (m, (height - d) // 2) if landscape else ((width - d) // 2, m)
    face = _face(d, now, ink, dim)
    img.paste(face, (fx, fy), face)

    lines = [
        (f"{now:%H:%M}",              f(84, True), ink, 100),
        (f"{now:%A}",                 f(30, True), ink, 40),
        (f"{now.day} {now:%B %Y}",    f(24),       dim, 40),
    ]
    if weather_text:
        lines.append((weather_text,   f(24),       dim, 40))

    block = int(sum(int(step * s) for *_, step in lines))
    if landscape:
        x, anchor = fx + d + m, "la"
        y = (height - block) // 2
    else:
        x, anchor = width // 2, "ma"
        y = fy + d + (height - fy - d - block) // 2
    for text, font, colour, step in lines:
        draw.text((x, y), text, anchor=anchor, fill=colour, font=font)
        y += int(step * s)
    return img
