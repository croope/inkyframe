"""
weatherview.py — Weather screen: current conditions, 24-hour chart and 7-day forecast.

Preview without hardware or network access:
    python preview.py weather [--portrait] [--night]
"""

from __future__ import annotations

from datetime import date
from typing import List, Optional, Tuple

from PIL import Image, ImageDraw

import config
import layouts

_FLAME  = (200, 60, 40)
_SUN    = (240, 170, 40)
_MOON   = (235, 215, 140)
_CLOUD  = (160, 165, 175)
_STORM  = (110, 115, 125)
_RAIN   = (70, 130, 200)
_SNOW   = (110, 160, 210)
_BOLT   = (245, 200, 40)
_TEMP   = (220, 130, 40)
_PRECIP = (170, 200, 230)

_SS = 4  # supersampling factor for icons

_CONDITIONS = {
    0: "Clear", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast", 45: "Fog", 48: "Fog",
    51: "Drizzle", 53: "Drizzle", 55: "Drizzle", 56: "Freezing drizzle", 57: "Freezing drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain", 66: "Freezing rain", 67: "Freezing rain",
    71: "Light snow", 73: "Snow", 75: "Heavy snow", 77: "Snow grains",
    80: "Showers", 81: "Showers", 82: "Heavy showers", 85: "Snow showers", 86: "Snow showers",
    95: "Thunderstorm", 96: "Thunderstorm", 99: "Thunderstorm",
}


def _kind(code: int, night: bool = False) -> str:
    if code == 0:
        return "moon" if night else "sun"
    if code in (1, 2):
        return "cloud" if night else "partly"
    if code in (45, 48):
        return "fog"
    if 51 <= code <= 67 or 80 <= code <= 82:
        return "rain"
    if 71 <= code <= 77 or code in (85, 86):
        return "snow"
    if code >= 95:
        return "storm"
    return "cloud"


# ---------------------------------------------------------------------------
# Icons (drawn at several times the final size, then shrunk for smooth edges)
# ---------------------------------------------------------------------------

def icon(kind: str, size: int) -> Image.Image:
    D   = size * _SS
    img = Image.new("RGBA", (D, D), (0, 0, 0, 0))
    d   = ImageDraw.Draw(img)

    def sun(cx: float, cy: float, r: float, rays: bool = True) -> None:
        if rays:
            import math
            for i in range(8):
                a = math.radians(i * 45)
                d.line((cx + math.cos(a) * r * 1.35, cy + math.sin(a) * r * 1.35,
                        cx + math.cos(a) * r * 1.8,  cy + math.sin(a) * r * 1.8),
                       fill=_SUN, width=max(2, int(r * 0.2)))
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=_SUN)

    def cloud(x0: float, y0: float, x1: float, y1: float, col) -> None:
        w, h = x1 - x0, y1 - y0
        d.rounded_rectangle((x0, y0 + h * 0.45, x1, y1), radius=h * 0.27, fill=col)
        r1, r2 = h * 0.42, h * 0.32
        d.ellipse((x0 + w * 0.33 - r1, y0 + h * 0.5 - r1, x0 + w * 0.33 + r1, y0 + h * 0.5 + r1), fill=col)
        d.ellipse((x0 + w * 0.65 - r2, y0 + h * 0.55 - r2, x0 + w * 0.65 + r2, y0 + h * 0.55 + r2), fill=col)

    if kind == "sun":
        sun(D * 0.5, D * 0.5, D * 0.2)
    elif kind == "moon":
        d.ellipse((D * 0.22, D * 0.22, D * 0.78, D * 0.78), fill=_MOON)
        d.ellipse((D * 0.36, D * 0.12, D * 0.9, D * 0.66), fill=(0, 0, 0, 0))
    elif kind == "partly":
        sun(D * 0.62, D * 0.36, D * 0.15)
        cloud(D * 0.08, D * 0.36, D * 0.86, D * 0.8, _CLOUD)
    elif kind == "cloud":
        cloud(D * 0.06, D * 0.25, D * 0.94, D * 0.78, _CLOUD)
    elif kind == "fog":
        cloud(D * 0.1, D * 0.12, D * 0.9, D * 0.55, _CLOUD)
        for y in (0.66, 0.78, 0.9):
            d.line((D * 0.15, D * y, D * 0.85, D * y), fill=_CLOUD, width=int(D * 0.05))
    else:
        cloud(D * 0.08, D * 0.1, D * 0.92, D * 0.6, _STORM if kind == "storm" else _CLOUD)
        if kind == "rain":
            for x in (0.3, 0.5, 0.7):
                d.line((D * x, D * 0.68, D * (x - 0.06), D * 0.88), fill=_RAIN, width=int(D * 0.055))
        elif kind == "snow":
            for x, y in ((0.3, 0.75), (0.5, 0.88), (0.7, 0.75)):
                r = D * 0.045
                d.ellipse((D * x - r, D * y - r, D * x + r, D * y + r), fill=_SNOW)
        else:
            d.polygon([(D * 0.54, D * 0.58), (D * 0.38, D * 0.82), (D * 0.5, D * 0.82),
                       (D * 0.44, D * 0.98), (D * 0.66, D * 0.7), (D * 0.54, D * 0.7),
                       (D * 0.62, D * 0.58)], fill=_BOLT)

    return img.resize((size, size), Image.Resampling.LANCZOS)


# ---------------------------------------------------------------------------
# Drawing helpers
# ---------------------------------------------------------------------------

def _hour_label(h: int) -> str:
    return f"{h:02d}:00"


def _chart(draw: ImageDraw.ImageDraw, box: Tuple[int, int, int, int], hourly: List[dict],
           unit: str, f_small, dim, rule, s: float) -> None:
    x0, y0, x1, y1 = box
    n = len(hourly)
    if n < 2:
        return
    step = (x1 - x0) / (n - 1)

    for i, pt in enumerate(hourly):
        bar_h = (y1 - y0) * pt["pop"] / 100
        if bar_h >= 1:
            x = x0 + step * i
            draw.rectangle((max(x0, x - step / 2 + 1), y1 - bar_h, min(x1, x + step / 2 - 1), y1), fill=_PRECIP)
    draw.line((x0, y1, x1, y1), fill=rule, width=1)

    temps = [p["temp"] for p in hourly]
    lo, hi = min(temps), max(temps)
    span = (hi - lo) or 1
    top, bottom = y0 + 6 * s, y1 - 6 * s
    pts = [(x0 + step * i, bottom - (t - lo) / span * (bottom - top)) for i, t in enumerate(temps)]
    draw.line(pts, fill=_TEMP, width=max(2, int(2 * s)), joint="curve")

    draw.text((x0 - 6, y0), f"{hi:.0f}°", anchor="rt", fill=dim, font=f_small)
    draw.text((x0 - 6, y1), f"{lo:.0f}°", anchor="rb", fill=dim, font=f_small)
    draw.text((x1 + 6, y0), "100%", anchor="lt", fill=dim, font=f_small)
    draw.text((x1 + 6, y1), "0%", anchor="lb", fill=dim, font=f_small)

    for i, pt in enumerate(hourly):
        if pt["hour"] % 4 == 0:
            draw.text((x0 + step * i, y1 + 4 * s), _hour_label(pt["hour"]), anchor="ma", fill=dim, font=f_small)


def _stat_cells(data: dict) -> List[Tuple[str, str]]:
    now  = data["now"]
    vis  = now["visibility"] / (1000 if data["distance"] == "km" else 1609.34)
    aqi  = now.get("aqi")
    if aqi is None:
        air = "n/a"
    else:
        label = ("Good", "Fair", "Moderate", "Poor", "Very poor", "Extremely poor")[min(5, int(aqi // 20))]
        air = f"{label} ({aqi:.0f})"
    return [
        ("Sunrise",     data["sunrise"]),
        ("Sunset",      data["sunset"]),
        ("Wind",        f"{now['wind']:.0f} {data['wind_unit']}"),
        ("Humidity",    f"{now['humidity']:.0f}%"),
        ("Pressure",    f"{now['pressure']:.0f} hPa"),
        ("UV index",    f"{data['uv']:.1f}"),
        ("Visibility",  f">{vis:.0f} {data['distance']}" if vis >= 10 else f"{vis:.1f} {data['distance']}"),
        ("Air quality", air),
    ]


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def render(data: dict, width: int, height: int) -> Image.Image:
    img   = layouts._make_canvas(width, height)
    draw  = ImageDraw.Draw(img)
    night = layouts._is_night()
    dim   = layouts._caption_col()
    ink   = (240, 235, 228) if night else (30, 28, 26)
    rule  = layouts._border_col()
    s     = min(width, height) / 480
    f     = lambda size, bold=False: layouts._font(max(9, int(size * s)), bold)

    if data.get("error"):
        draw.text((width // 2, height // 2), data["error"], anchor="mm", fill=_FLAME, font=f(26, True))
        return img

    now   = data["now"]
    unit  = data["unit"]
    m     = int(24 * s)
    land  = width >= height
    today = date.today()

    def paste_icon(kind: str, size: int, x: int, y: int) -> None:
        ic = icon(kind, size)
        img.paste(ic, (x, y), ic)

    # Header
    draw.text((width // 2, int(14 * s)), data["place"], anchor="ma", fill=ink, font=f(28, True))
    draw.text((width // 2, int(50 * s)), f"{today:%A} {today.day} {today:%B}", anchor="ma", fill=dim, font=f(16))

    # Current conditions
    hero_y   = int(84 * s)
    icon_px  = int((150 if land else 120) * s)
    paste_icon(_kind(now["code"], not now["is_day"]), icon_px, m + int(20 * s), hero_y)
    tx = m + icon_px + int(44 * s)
    draw.text((tx, hero_y - int(4 * s)), f"{now['temp']:.0f}{unit}", fill=ink, font=f(76 if land else 64, True))
    draw.text((tx, hero_y + int(78 * s)), f"Feels like {now['feels']:.0f}°", fill=dim, font=f(16))
    draw.text((tx, hero_y + int(102 * s)), _CONDITIONS.get(now["code"], ""), fill=dim, font=f(16))

    # Stats grid
    cells = _stat_cells(data)
    if land:
        gx, gy, gw, row_h = width // 2 + int(20 * s), hero_y - int(6 * s), width // 2 - m - int(20 * s), int(46 * s)
    else:
        gx, gy, gw, row_h = m, hero_y + icon_px + int(20 * s), width - 2 * m, int(42 * s)
    col_w = gw // 2
    for i, (label, value) in enumerate(cells):
        cx, cy = gx + (i % 2) * col_w, gy + (i // 2) * row_h
        draw.text((cx, cy), label, fill=dim, font=f(13))
        draw.text((cx, cy + int(16 * s)), value, fill=ink, font=f(19, True))
    stats_bottom = gy + 4 * row_h

    # 24-hour chart
    pad = int(40 * s)
    if land:
        chart_box = (m + pad, int(274 * s), width - m - pad, int(342 * s))
    else:
        chart_box = (m + pad, stats_bottom + int(24 * s), width - m - pad, stats_bottom + int(24 * s) + int(80 * s))
    _chart(draw, chart_box, data["hourly"], unit, f(12), dim, rule, s)

    # 7-day forecast
    days = data["daily"][:7]
    if land:
        top, gap = int(376 * s), int(8 * s)
        card_w = (width - 2 * m - 6 * gap) // 7
        for i, day in enumerate(days):
            x = m + i * (card_w + gap)
            draw.rounded_rectangle((x, top, x + card_w, top + int(72 * s)), radius=int(8 * s), outline=rule, width=1)
            name = "Today" if i == 0 else f"{date.fromisoformat(day['date']):%a}"
            draw.text((x + card_w // 2, top + int(4 * s)), name, anchor="ma", fill=ink, font=f(14, True))
            isz = int(32 * s)
            paste_icon(_kind(day["code"]), isz, x + (card_w - isz) // 2, top + int(20 * s))
            draw.text((x + card_w // 2, top + int(54 * s)), f"{day['hi']:.0f}° / {day['lo']:.0f}°",
                      anchor="ma", fill=dim, font=f(13))
    else:
        top = chart_box[3] + int(30 * s)
        row = min(int(34 * s), (height - m - top) // 7)
        for i, day in enumerate(days):
            y = top + i * row
            name = "Today" if i == 0 else f"{date.fromisoformat(day['date']):%A}"
            draw.line((m, y, width - m, y), fill=rule, width=1)
            draw.text((m, y + row // 2), name, anchor="lm", fill=ink, font=f(16, True))
            isz = int(26 * s)
            paste_icon(_kind(day["code"]), isz, width // 2 - isz // 2, y + (row - isz) // 2)
            draw.text((width - m, y + row // 2), f"{day['hi']:.0f}° / {day['lo']:.0f}°",
                      anchor="rm", fill=dim, font=f(16))
    return img
