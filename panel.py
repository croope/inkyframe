"""
panel.py — The six colours the Spectra 6 panel can show, and snapping an image to them.

A flat colour that isn't one of the six is faked by dithering, which shows up as
speckle and dotted lines. Info screens draw with these colours only and are snapped
with no dithering; photos keep going through the inky library's own dithering.
"""

from __future__ import annotations

from PIL import Image

BLACK  = (0, 0, 0)
WHITE  = (255, 255, 255)
YELLOW = (255, 255, 0)
RED    = (255, 0, 0)
BLUE   = (0, 0, 255)
GREEN  = (0, 255, 0)

PALETTE = (BLACK, WHITE, YELLOW, RED, BLUE, GREEN)


def snap(img: Image.Image) -> Image.Image:
    """Nearest of the six colours for every pixel, with no dithering."""
    pal = Image.new("P", (1, 1))
    pal.putpalette([c for colour in PALETTE for c in colour] + [0] * (768 - 3 * len(PALETTE)))
    return img.convert("RGB").quantize(palette=pal, dither=Image.Dither.NONE).convert("RGB")
