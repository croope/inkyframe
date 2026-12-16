"""
preview.py — Render any screen to a PNG with mock data, no hardware or network needed.

    python preview.py weather|calendar|dashboard|nowplaying|status [--portrait] [--night]
"""

import argparse
from pathlib import Path

import config

config.HA_MOCK = True

# DejaVu is Linux-only; Verdana has similar proportions, so previews match the frame's text sizes
if not Path(config.FONT).exists():
    for regular, bold in (("verdana.ttf", "verdanab.ttf"), ("arial.ttf", "arialbd.ttf")):
        if (Path("C:/Windows/Fonts") / regular).exists():
            config.FONT      = str(Path("C:/Windows/Fonts") / regular)
            config.FONT_BOLD = str(Path("C:/Windows/Fonts") / bold)
            break

import agenda
import dashboard
import forecast
import homeassistant
import nowplaying
import status
import weatherview

SCREENS = {
    "weather":    lambda w, h: weatherview.render(forecast.get_forecast(), w, h),
    "calendar":   lambda w, h: agenda.render(agenda.get_week(), w, h),
    "dashboard":  lambda w, h: dashboard.render(homeassistant.get_dashboard_data(), w, h),
    "nowplaying": lambda w, h: nowplaying.render(homeassistant.get_now_playing(), w, h),
    "status":     lambda w, h: status.render(status.collect(), w, h),
}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("screen", choices=SCREENS)
    parser.add_argument("--portrait", action="store_true")
    parser.add_argument("--night", action="store_true")
    args = parser.parse_args()

    if args.night:
        config.DAY_NIGHT = "night"
    size = (480, 800) if args.portrait else (800, 480)
    out = f"preview_{args.screen}.png"
    SCREENS[args.screen](*size).save(out)
    print(f"Wrote {out}")
