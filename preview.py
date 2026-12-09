"""
preview.py — Render any screen to a PNG with mock data, no hardware or network needed.

    python preview.py clock|calendar|quote|dashboard|nowplaying [--portrait] [--night]
"""

import argparse

import config

config.HA_MOCK = True

import agenda
import clockface
import dashboard
import homeassistant
import nowplaying
import quotes

SCREENS = {
    "clock":      lambda w, h: clockface.render(w, h, "Partly Cloudy  9°C"),
    "calendar":   lambda w, h: agenda.render(agenda.get_events(), w, h),
    "quote":      lambda w, h: quotes.render(quotes.get_quote_of_the_day(), w, h),
    "dashboard":  lambda w, h: dashboard.render(homeassistant.get_dashboard_data(), w, h),
    "nowplaying": lambda w, h: nowplaying.render(homeassistant.get_now_playing(), w, h),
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
