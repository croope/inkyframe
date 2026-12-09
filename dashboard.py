"""
dashboard.py — Weather + heating status screen drawn from Home Assistant data.

Preview without hardware or Home Assistant access:
    python dashboard.py --mock [--portrait]     # writes dashboard_preview.png
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from PIL import Image, ImageDraw

import config
import layouts

_FLAME = (200, 60, 40)


def _fmt(value: Optional[float], unit: str = "°") -> str:
    return "--" if value is None else f"{value:.1f}{unit}".replace(".0" + unit, unit)


def render(data: dict, width: int, height: int) -> Image.Image:
    img   = layouts._make_canvas(width, height)
    draw  = ImageDraw.Draw(img)
    night = layouts._is_night()
    dim   = layouts._caption_col()
    ink   = (240, 235, 228) if night else (30, 28, 26)
    rule  = layouts._border_col()
    m     = config.MARGIN
    s     = min(width, height) / 480
    f     = lambda size, bold=False: layouts._font(max(10, int(size * s)), bold)

    now = datetime.now()
    draw.text((m, m), f"{now:%a} {now.day} {now:%b}  {now:%H:%M}", fill=dim, font=f(20))
    y = m + int(40 * s)

    weather = data.get("weather")
    if weather:
        unit = weather["unit"]
        draw.text((m, y), _fmt(weather["temperature"], unit), fill=ink, font=f(84, True))
        tx = m + int(250 * s)
        draw.text((tx, y + int(14 * s)), weather["condition"], fill=ink, font=f(30, True))
        details = []
        if weather["humidity"] is not None:
            details.append(f"Humidity {weather['humidity']:.0f}%")
        if weather["wind_speed"] is not None:
            details.append(f"Wind {weather['wind_speed']:.0f} {weather['wind_unit']}")
        draw.text((tx, y + int(58 * s)), "  ".join(details), fill=dim, font=f(18))
        y += int(120 * s)

    draw.line((m, y, width - m, y), fill=rule, width=2)
    y += int(16 * s)

    zones = data.get("zones", [])
    bottom = height - m - (int(30 * s) if data.get("error") else 0)
    if zones:
        row_h = min(int(130 * s), (bottom - y) // len(zones))
        for zone in zones:
            heating = zone["action"] == "heating"
            draw.text((m, y), zone["name"], fill=dim, font=f(20))
            draw.text((m, y + int(26 * s)), _fmt(zone["current"]), fill=ink, font=f(48, True))

            label = zone["action"].title()
            bf    = f(20, True)
            bw    = int(draw.textlength(label, font=bf)) + int(32 * s)
            bh    = int(38 * s)
            bx    = width - m - bw
            draw.rounded_rectangle(
                (bx, y + int(8 * s), bx + bw, y + int(8 * s) + bh), radius=bh // 2,
                fill=_FLAME if heating else None, outline=_FLAME if heating else rule, width=2,
            )
            draw.text((bx + bw // 2, y + int(8 * s) + bh // 2), label, anchor="mm",
                      fill=(255, 255, 255) if heating else dim, font=bf)
            if zone["target"] is not None:
                draw.text((width - m, y + int(58 * s)), f"Target {_fmt(zone['target'])}",
                          anchor="ra", fill=dim, font=f(18))
            y += row_h

    if data.get("error"):
        draw.text((m, height - m - int(18 * s)), data["error"], fill=_FLAME, font=f(16))

    return img


if __name__ == "__main__":
    import argparse
    import homeassistant

    parser = argparse.ArgumentParser()
    parser.add_argument("--mock", action="store_true", help="use fake Home Assistant data")
    parser.add_argument("--portrait", action="store_true")
    parser.add_argument("--night", action="store_true")
    args = parser.parse_args()

    if args.mock:
        config.HA_MOCK = True
    if args.night:
        config.DAY_NIGHT = "night"
    size = (480, 800) if args.portrait else (800, 480)
    render(homeassistant.get_dashboard_data(), *size).save("dashboard_preview.png")
    print("Wrote dashboard_preview.png")
