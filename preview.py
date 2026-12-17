"""
preview.py — Render any screen to a PNG with mock data, no hardware or network needed.

    python preview.py weather|calendar|dashboard|nowplaying|status [--portrait] [--night | --day]
                      [--panel] [--no-texture]

--panel approximates what the Spectra 6 panel shows: the image is dithered down to the six
colours and drawn in their muted real-world shades. The colour values are estimates, not
measurements of your panel, so treat it as a guide to jaggedness and noise rather than to hue.
"""

import argparse
from pathlib import Path

from PIL import Image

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
from panel import PALETTE
import status
import weatherview

SCREENS = {
    "weather":    lambda w, h: weatherview.render(forecast.get_forecast(), w, h),
    "calendar":   lambda w, h: agenda.render(agenda.get_week(), w, h),
    "dashboard":  lambda w, h: dashboard.render(homeassistant.get_dashboard_data(), w, h),
    "nowplaying": lambda w, h: nowplaying.render(homeassistant.get_now_playing(), w, h),
    "status":     lambda w, h: status.render(status.collect(), w, h),
}

# Screens drawn in the panel's own colours: snapped with no dithering, exactly as main._push does
UI_SCREENS = {"weather", "calendar", "dashboard", "status"}

# Order matches panel.PALETTE: black, white, yellow, red, blue, green
_PURE     = list(PALETTE)
_MEASURED = [(32, 32, 36), (200, 205, 200), (215, 190, 50), (165, 60, 55), (45, 70, 140), (60, 110, 75)]


def simulate_panel(img: Image.Image, ui: bool, saturation: float = 0.5) -> Image.Image:
    """What the panel shows: UI screens snapped to the six colours, anything else Floyd-Steinberg dithered."""
    def palette_image(colours) -> Image.Image:
        pal = Image.new("P", (1, 1))
        pal.putpalette([c for colour in colours for c in colour] + [0] * (768 - 3 * len(colours)))
        return pal

    if ui:
        indexed = img.convert("RGB").quantize(palette=palette_image(_PURE), dither=Image.Dither.NONE)
    else:
        # Dither against a blend of ideal and measured colours, as the inky library does with its saturation setting
        target = [tuple(round(m * saturation + p * (1 - saturation)) for m, p in zip(meas, pure))
                  for meas, pure in zip(_MEASURED, _PURE)]
        indexed = img.convert("RGB").quantize(palette=palette_image(target), dither=Image.Dither.FLOYDSTEINBERG)
    indexed.putpalette(palette_image(_MEASURED).getpalette())
    return indexed.convert("RGB")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("screen", choices=SCREENS)
    parser.add_argument("--portrait", action="store_true")
    parser.add_argument("--night", action="store_true")
    parser.add_argument("--day", action="store_true", help="force the day theme (the default follows the clock)")
    parser.add_argument("--panel", action="store_true", help="simulate the 6-colour panel")
    parser.add_argument("--no-texture", action="store_true", help="turn the paper texture off")
    args = parser.parse_args()

    if args.night:
        config.DAY_NIGHT = "night"
    if args.day:
        config.DAY_NIGHT = "day"
    if args.no_texture:
        config.PAPER_TEXTURE = False
    size = (480, 800) if args.portrait else (800, 480)
    image = SCREENS[args.screen](*size)
    out = f"preview_{args.screen}{'_panel' if args.panel else ''}.png"
    (simulate_panel(image, args.screen in UI_SCREENS) if args.panel else image).save(out)
    print(f"Wrote {out}")
