"""
dashboard.py — Heating overview: one card per room with temperature, target, humidity and heating state.

Preview without hardware or Home Assistant access:
    python preview.py dashboard [--portrait] [--night]
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from PIL import Image, ImageDraw

import config
import layouts

_FLAME = (200, 60, 40)
_WHITE = (255, 255, 255)
_SS    = 4  # supersampling factor for icons

# First match wins, so "baby" is checked before "bed"
_ICON_KEYWORDS = (
    ("sofa",    ("living", "lounge", "sitting", "snug")),
    ("baby",    ("baby", "nursery", "kid", "child")),
    ("bed",     ("bed", "master", "guest")),
    ("desk",    ("office", "study", "desk", "work")),
    ("kitchen", ("kitchen", "dining")),
    ("bath",    ("bath", "toilet", "wc", "shower")),
)
ICON_KINDS = ("sofa", "bed", "baby", "desk", "kitchen", "bath", "home")


def _fmt(value: Optional[float], unit: str = "°") -> str:
    return "--" if value is None else f"{value:.1f}{unit}".replace(".0" + unit, unit)


def icon_kind(name: str) -> str:
    override = config.HA_ROOM_ICONS.get(name)
    if override in ICON_KINDS:
        return override
    lowered = name.lower()
    for kind, words in _ICON_KEYWORDS:
        if any(w in lowered for w in words):
            return kind
    return "home"


def room_icon(kind: str, size: int, main, accent) -> Image.Image:
    """Simple silhouette icon, drawn large and shrunk for smooth edges."""
    D   = size * _SS
    img = Image.new("RGBA", (D, D), (0, 0, 0, 0))
    d   = ImageDraw.Draw(img)

    def box(x0, y0, x1, y1, col, r=0.03) -> None:
        d.rounded_rectangle((D * x0, D * y0, D * x1, D * y1), radius=D * r, fill=col)

    def dot(cx, cy, r, col) -> None:
        d.ellipse((D * (cx - r), D * (cy - r), D * (cx + r), D * (cy + r)), fill=col)

    clear = (0, 0, 0, 0)
    if kind == "sofa":
        box(.16, .22, .84, .58, main, .08)
        box(.04, .40, .24, .74, main, .07)
        box(.76, .40, .96, .74, main, .07)
        box(.20, .50, .80, .70, accent, .05)
        box(.20, .74, .28, .84, main, .02)
        box(.72, .74, .80, .84, main, .02)
    elif kind == "bed":
        box(.06, .26, .16, .76, main)
        box(.06, .50, .94, .68, main, .04)
        box(.20, .40, .42, .52, accent, .05)
        box(.44, .42, .94, .58, accent, .04)
        box(.06, .68, .12, .80, main, .01)
        box(.88, .68, .94, .80, main, .01)
    elif kind == "desk":
        box(.14, .18, .86, .62, main, .05)
        box(.20, .24, .80, .56, accent, .02)
        box(.44, .62, .56, .74, main, .01)
        box(.30, .74, .70, .82, main)
    elif kind == "kitchen":
        box(.20, .44, .80, .78, main, .07)
        box(.14, .38, .86, .46, main)
        box(.06, .52, .20, .58, main, .02)
        box(.80, .52, .94, .58, main, .02)
        for x in (.35, .50, .65):
            d.line((D * x, D * .30, D * (x + .04), D * .14), fill=accent, width=int(D * .04))
    elif kind == "bath":
        box(.06, .44, .94, .70, main, .10)
        box(.12, .70, .20, .80, main, .01)
        box(.80, .70, .88, .80, main, .01)
        box(.10, .24, .20, .46, main)
        for cx, cy, r in ((.38, .30, .07), (.54, .22, .05), (.62, .34, .045)):
            dot(cx, cy, r, accent)
    elif kind == "baby":
        dot(.28, .28, .13, main)
        dot(.72, .28, .13, main)
        dot(.50, .50, .32, main)
        dot(.50, .60, .13, accent)
        dot(.40, .44, .035, clear)
        dot(.60, .44, .035, clear)
        dot(.50, .57, .035, main)
    else:
        d.polygon([(D * .08, D * .50), (D * .50, D * .14), (D * .92, D * .50)], fill=main)
        box(.20, .46, .80, .86, main, .02)
        box(.43, .60, .57, .86, clear, .01)
        box(.60, .22, .72, .40, accent, .01)

    return img.resize((size, size), Image.Resampling.LANCZOS)


def render(data: dict, width: int, height: int) -> Image.Image:
    img    = layouts._make_canvas(width, height)
    draw   = ImageDraw.Draw(img)
    night  = layouts._is_night()
    dim    = layouts._caption_col()
    ink    = (240, 235, 228) if night else (30, 28, 26)
    rule   = layouts._border_col()
    s      = min(width, height) / 480
    f      = lambda size, bold=False: layouts._font(max(9, int(size * s)), bold)
    m      = int(24 * s)
    narrow = width < height
    now    = datetime.now()

    # Header: matches the weather screen
    draw.text((width // 2, int(14 * s)), "Heating", anchor="ma", fill=ink, font=f(28, True))
    draw.text((width // 2, int(50 * s)), f"{now:%A} {now.day} {now:%B}", anchor="ma", fill=dim, font=f(16))
    draw.text((m, int(24 * s)), f"Updated {now:%H:%M}", anchor="la", fill=dim, font=f(13))
    outside = data.get("outside")
    if outside:
        draw.text((width - m, int(24 * s)), f"Outside {_fmt(outside['temp'])}", anchor="ra", fill=dim, font=f(15))

    zones  = data.get("zones", [])
    top    = int(84 * s)
    bottom = height - int(34 * s) - (int(26 * s) if data.get("error") else 0)
    if data.get("error"):
        draw.text((width // 2, bottom + int(6 * s)), data["error"], anchor="ma", fill=_FLAME, font=f(15))
    if not zones:
        draw.text((width // 2, (top + bottom) // 2), "No rooms configured", anchor="mm", fill=dim, font=f(22, True))
        return img

    gap    = int(10 * s)
    card_h = min(int((140 if narrow else 96) * s), (bottom - top - (len(zones) - 1) * gap) // len(zones))
    y      = top + (bottom - top - (card_h * len(zones) + gap * (len(zones) - 1))) // 2
    x0, x1 = m, width - m
    cw     = x1 - x0

    for zone in zones:
        heating = zone["action"] == "heating"
        y1      = y + card_h
        draw.rounded_rectangle((x0, y, x1, y1), radius=int(10 * s), outline=_FLAME if heating else rule,
                               width=2 if heating else 1)

        isz = int((44 if narrow else 52) * s)
        ic  = room_icon(icon_kind(zone["name"]), isz, ink, _FLAME if heating else dim)
        humidity = f"Humidity {zone['humidity']:.0f}%" if zone.get("humidity") is not None else ""
        target   = _fmt(zone["target"])

        def pill(right: int, cy: int, size: int) -> None:
            font = f(size, True)
            label = zone["action"].title()
            bw, bh = int(draw.textlength(label, font=font)) + int(28 * s), int((size + 16) * s)
            draw.rounded_rectangle((right - bw, cy - bh // 2, right, cy + bh // 2), radius=bh // 2,
                                   fill=_FLAME if heating else None, outline=_FLAME if heating else rule, width=2)
            draw.text((right - bw // 2, cy), label, anchor="mm", fill=_WHITE if heating else dim, font=font)

        if narrow:
            row1, row2 = y + int(card_h * 0.27), y + int(card_h * 0.70)
            img.paste(ic, (x0 + int(14 * s), row1 - isz // 2), ic)
            draw.text((x0 + int(14 * s) + isz + int(12 * s), row1), zone["name"], anchor="lm", fill=ink, font=f(20, True))
            pill(x1 - int(14 * s), row1, 15)
            draw.text((x0 + int(16 * s), row2), _fmt(zone["current"]), anchor="lm", fill=ink, font=f(44, True))
            if zone["target"] is not None:
                draw.text((x1 - int(16 * s), row2 - int(12 * s)), f"Target {target}", anchor="rm", fill=ink, font=f(16, True))
            draw.text((x1 - int(16 * s), row2 + int(12 * s)), humidity, anchor="rm", fill=dim, font=f(14))
        else:
            cy = y + card_h // 2
            img.paste(ic, (x0 + int(16 * s), cy - isz // 2), ic)
            nx = x0 + int(88 * s)
            draw.text((nx, cy - int(12 * s)), zone["name"], anchor="lm", fill=ink, font=f(22, True))
            draw.text((nx, cy + int(14 * s)), humidity, anchor="lm", fill=dim, font=f(15))
            draw.text((x0 + int(cw * 0.46), cy), _fmt(zone["current"]), anchor="lm", fill=ink, font=f(46, True))
            tx = x0 + int(cw * 0.68)
            if zone["target"] is not None:
                draw.text((tx, cy - int(16 * s)), "Target", anchor="lm", fill=dim, font=f(13))
                draw.text((tx, cy + int(10 * s)), target, anchor="lm", fill=ink, font=f(24, True))
            pill(x1 - int(16 * s), cy, 18)
        y = y1 + gap

    return img
