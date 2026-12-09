"""
quotes.py — Quote of the day.

The quote is chosen by date, so it stays the same all day and changes at
midnight. Set QUOTES_FILE in config.py to use your own list, one
"quote | author" per line.
"""

from __future__ import annotations

import random
from datetime import date
from typing import List, Tuple

from PIL import Image, ImageDraw

import config
import layouts

_BUILTIN: List[Tuple[str, str]] = [
    ("The only thing we have to fear is fear itself.", "Franklin D. Roosevelt"),
    ("The unexamined life is not worth living.", "Socrates"),
    ("I think, therefore I am.", "René Descartes"),
    ("No man is an island, entire of itself.", "John Donne"),
    ("To be, or not to be, that is the question.", "William Shakespeare"),
    ("All that glitters is not gold.", "William Shakespeare"),
    ("Love all, trust a few, do wrong to none.", "William Shakespeare"),
    ("The journey of a thousand miles begins with a single step.", "Lao Tzu"),
    ("Hope is the thing with feathers that perches in the soul.", "Emily Dickinson"),
    ("I have nothing to offer but blood, toil, tears and sweat.", "Winston Churchill"),
    ("Genius is one per cent inspiration, ninety-nine per cent perspiration.", "Thomas Edison"),
    ("Imagination is more important than knowledge.", "Albert Einstein"),
    ("The best way out is always through.", "Robert Frost"),
    ("Well done is better than well said.", "Benjamin Franklin"),
]


def _load() -> List[Tuple[str, str]]:
    try:
        lines = config.QUOTES_FILE.read_text(encoding="utf-8").splitlines()
        quotes = [tuple(p.strip() for p in l.rsplit("|", 1)) for l in lines if "|" in l]
        if quotes:
            return quotes  # type: ignore[return-value]
    except Exception:
        pass
    return _BUILTIN


def get_quote_of_the_day() -> Tuple[str, str]:
    return random.Random(date.today().toordinal()).choice(_load())


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> List[str]:
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and draw.textlength(trial, font=font) > max_w:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line]


def render(quote: Tuple[str, str], width: int, height: int) -> Image.Image:
    img   = layouts._make_canvas(width, height)
    draw  = ImageDraw.Draw(img)
    night = layouts._is_night()
    dim   = layouts._caption_col()
    ink   = (240, 235, 228) if night else (30, 28, 26)
    m     = config.MARGIN * 2
    s     = min(width, height) / 480
    text, author = quote

    avail = height - 2 * m - int(120 * s)
    for size in range(int(46 * s), 17, -2):
        font  = layouts._font(size, True)
        lines = _wrap(draw, text, font, width - 2 * m)
        if len(lines) * size * 1.35 <= avail:
            break

    block = int(len(lines) * size * 1.35) + int(70 * s)
    y = (height - block) // 2
    draw.text((width // 2, y - int(40 * s)), "\u201c", anchor="mm", fill=dim, font=layouts._font(int(110 * s), True))
    y += int(20 * s)
    for line in lines:
        draw.text((width // 2, y), line, anchor="ma", fill=ink, font=font)
        y += int(size * 1.35)
    draw.text((width // 2, y + int(24 * s)), f"\u2014 {author}", anchor="ma", fill=dim, font=layouts._font(int(24 * s)))
    return img
