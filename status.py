"""
status.py — Diagnostic screen: current display state, service reachability,
what is playing, and system stats.

Preview without hardware or network access:
    python preview.py status [--portrait] [--night]
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import List, Optional, Tuple

from PIL import Image, ImageDraw

import config
import frame_state
import layouts
from nowplaying import _fit
from panel import RED

_FLAME   = RED
_TIMEOUT = 3

# (label, value, ok) — ok=False draws the value in the warning colour
Row     = Tuple[str, str, bool]
Section = Tuple[str, List[Row]]


# ---------------------------------------------------------------------------
# Data collection
# ---------------------------------------------------------------------------

def _probe(url: str, headers: Optional[dict] = None, body: Optional[dict] = None) -> str:
    """Return "OK", "Bad key" (401), "No permission" (403) or "Unreachable"."""
    try:
        headers = dict(headers or {})
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers)
        with urllib.request.urlopen(req, timeout=_TIMEOUT):
            return "OK"
    except urllib.error.HTTPError as exc:
        return {401: "Bad key", 403: "No permission"}.get(exc.code, f"HTTP {exc.code}")
    except Exception:
        return "Unreachable"


def _immich() -> str:
    base = config.IMMICH_URL.rstrip("/")
    if _probe(f"{base}/api/server/ping") != "OK":
        return "Unreachable"
    if not config.IMMICH_API_KEY:
        return "No key set"
    # A search needs asset.read, which the frame uses anyway; /users/me would need user.read as well
    return _probe(f"{base}/api/search/random", {"x-api-key": config.IMMICH_API_KEY},
                  {"type": "IMAGE", "size": 1})


def _home_assistant() -> str:
    if not config.HA_TOKEN:
        return "No token set"
    return _probe(f"{config.HA_URL.rstrip('/')}/api/", {"Authorization": f"Bearer {config.HA_TOKEN}"})


def _open_meteo() -> str:
    return _probe(
        f"https://api.open-meteo.com/v1/forecast?latitude={config.LATITUDE}"
        f"&longitude={config.LONGITUDE}&current=temperature_2m"
    )


def _read(path: str) -> str:
    with open(path) as f:
        return f.read()


def _system() -> List[Row]:
    rows: List[Row] = []

    def add(label: str, fn) -> None:
        try:
            rows.append((label, fn(), True))
        except Exception:
            rows.append((label, "n/a", True))

    def load() -> str:
        return f"{os.getloadavg()[0] / (os.cpu_count() or 1) * 100:.0f}%"

    def memory() -> str:
        info = {l.split(":")[0]: int(l.split()[1]) for l in _read("/proc/meminfo").splitlines()}
        used = info["MemTotal"] - info["MemAvailable"]
        return f"{used / info['MemTotal'] * 100:.0f}% of {info['MemTotal'] // 1024} MB"

    def temperature() -> str:
        return f"{int(_read('/sys/class/thermal/thermal_zone0/temp')) / 1000:.0f}°C"

    def disk() -> str:
        usage = shutil.disk_usage("/")
        return f"{usage.free // 2**30} GB free ({usage.used / usage.total * 100:.0f}%)"

    def uptime() -> str:
        secs = int(float(_read("/proc/uptime").split()[0]))
        days, rest = divmod(secs, 86400)
        return f"{days}d {rest // 3600}h" if days else f"{rest // 3600}h {rest % 3600 // 60}m"

    def ip() -> str:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))  # no packet is sent; just selects the route
            return s.getsockname()[0]

    add("CPU load", load)
    add("Memory", memory)
    add("CPU temp", temperature)
    add("Disk", disk)
    add("Uptime", uptime)
    add("IP address", ip)
    return rows


def _playing() -> str:
    import homeassistant
    data = homeassistant.get_now_playing(with_art=False)
    if data.get("error"):
        return data["error"]
    if not data.get("title"):
        return "Nothing playing"
    text = " — ".join(p for p in (data["title"], data.get("artist")) if p)
    return f"{text} (paused)" if data["state"] == "paused" else text


def _fmt_time(when: Optional[datetime]) -> str:
    if when is None:
        return "n/a"
    if when.date() == datetime.now().date():
        return f"{when:%H:%M}"
    return f"{when.day} {when:%b %H:%M}"


def collect() -> List[Section]:
    if config.HA_MOCK:
        services = [("Immich", "OK", True), ("Home Assistant", "OK", True), ("Open-Meteo", "OK", True)]
        playing  = "Here Comes the Sun — The Beatles"
    else:
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = [pool.submit(f) for f in (_immich, _home_assistant, _open_meteo, _playing)]
            immich, ha, meteo, playing = [f.result() for f in futures]
        services = [(n, v, v == "OK") for n, v in
                    (("Immich", immich), ("Home Assistant", ha), ("Open-Meteo", meteo))]

    mode = frame_state.get_mode()
    if mode == "status":
        mode = frame_state.get_previous_mode()
    auto = frame_state.get_auto_advance()

    return [
        ("Display", [
            ("Mode",         frame_state.MODE_LABELS.get(mode, mode), True),
            ("Orientation",  frame_state.get_orientation().title(), True),
            ("Auto-advance", f"On, every {config.AUTO_ADVANCE_SECONDS // 60} min" if auto else "Off", True),
            ("Last refresh", _fmt_time(frame_state.get_last_render()), True),
        ]),
        ("Services", services),
        ("Now playing", [("", playing, True)]),
        ("System", _system()),
    ]


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def render(sections: List[Section], width: int, height: int) -> Image.Image:
    img   = layouts._make_canvas(width, height, texture=False)
    draw  = ImageDraw.Draw(img)
    night = layouts._is_night()
    dim   = layouts._caption_col()
    ink   = layouts.ink()
    rule  = layouts._border_col()
    m     = config.MARGIN
    s     = min(width, height) / 480
    tf    = layouts._font(max(10, int(22 * s)), True)
    rf    = layouts._font(max(10, int(19 * s)))
    row_h, title_h, gap = int(28 * s), int(40 * s), int(16 * s)

    # Landscape has room for two columns; portrait stacks everything.
    if width >= height:
        columns = [sections[:3], sections[3:]]
    else:
        columns = [sections]
    col_w = (width - 2 * m - (len(columns) - 1) * m) // len(columns)

    for ci, column in enumerate(columns):
        x, y = m + ci * (col_w + m), m
        for title, rows in column:
            draw.text((x, y), title, fill=ink, font=tf)
            y += int(30 * s)
            draw.line((x, y, x + col_w, y), fill=rule, width=1)
            y += title_h - int(30 * s)
            for label, value, ok in rows:
                colour = ink if ok else _FLAME
                if label:
                    draw.text((x, y), label, fill=dim, font=rf)
                    draw.text((x + col_w, y), _fit(draw, value, rf, col_w - int(140 * s)),
                              anchor="ra", fill=colour, font=rf)
                else:
                    draw.text((x, y), _fit(draw, value, rf, col_w), fill=colour, font=rf)
                y += row_h
            y += gap
    return img
