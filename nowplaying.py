"""
nowplaying.py — Album art with title / artist for the track playing in Music Assistant.

Preview without hardware or Home Assistant access:
    python nowplaying.py --mock [--portrait] [--night]   # writes nowplaying_preview.png
"""

from __future__ import annotations

from PIL import Image, ImageDraw, ImageOps
import config
import layouts

_FLAME = (200, 60, 40)


def _fit(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> str:
    if draw.textlength(text, font=font) <= max_w:
        return text
    while text and draw.textlength(text + "…", font=font) > max_w:
        text = text[:-1]
    return text.rstrip() + "…"


def render(data: dict, width: int, height: int) -> Image.Image:
    img   = layouts._make_canvas(width, height)
    draw  = ImageDraw.Draw(img)
    night = layouts._is_night()
    dim   = layouts._caption_col()
    ink   = (240, 235, 228) if night else (30, 28, 26)
    m     = config.MARGIN
    s     = min(width, height) / 480
    f     = lambda size, bold=False: layouts._font(max(10, int(size * s)), bold)

    if data.get("error") or not data.get("title"):
        msg = data.get("error") or "Nothing playing"
        draw.text((width // 2, height // 2), msg, anchor="mm",
                  fill=_FLAME if data.get("error") else dim, font=f(28, True))
        return img

    text_h = int(110 * s)
    art    = data.get("art")
    if art is not None:
        side = min(width - 2 * m, height - 2 * m - text_h)
        art  = ImageOps.fit(art, (side, side), Image.Resampling.LANCZOS)
        ax = (width - side) // 2
        img.paste(art, (ax, m))
        draw.rectangle((ax - 2, m - 2, ax + side + 2, m + side + 2), outline=layouts._border_col(), width=1)
        ty = m + side + int(18 * s)
    else:
        ty = (height - text_h) // 2

    cx = width // 2
    tf, af = f(32, True), f(22)
    max_w  = width - 2 * m
    draw.text((cx, ty), _fit(draw, data["title"], tf, max_w), anchor="ma", fill=ink, font=tf)
    sub = " — ".join(p for p in (data.get("artist"), data.get("album")) if p)
    if sub:
        draw.text((cx, ty + int(46 * s)), _fit(draw, sub, af, max_w), anchor="ma", fill=dim, font=af)
    if data.get("state") == "paused":
        draw.text((cx, ty + int(80 * s)), "Paused", anchor="ma", fill=dim, font=f(16))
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
    render(homeassistant.get_now_playing(), *size).save("nowplaying_preview.png")
    print("Wrote nowplaying_preview.png")
