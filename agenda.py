"""
agenda.py — Upcoming events from a shared calendar.

Uses the calendar's "secret address in iCal format" (Google Calendar ->
Settings -> the calendar -> Integrate calendar), so no OAuth is needed.
Anyone with that URL can read the calendar, so keep it out of version control.
"""

from __future__ import annotations

import urllib.request
from datetime import date, datetime, timedelta

from PIL import Image, ImageDraw

import config
import layouts
from nowplaying import _fit

_FLAME = (200, 60, 40)


def mock_events() -> dict:
    today = date.today()
    return {"error": None, "events": [
        {"day": today,                       "time": None,    "title": "Bins out"},
        {"day": today,                       "time": "09:30", "title": "Dentist"},
        {"day": today,                       "time": "18:00", "title": "Parents' evening"},
        {"day": today + timedelta(days=1),   "time": "13:00", "title": "Lunch with Sam"},
        {"day": today + timedelta(days=3),   "time": None,    "title": "Holiday starts"},
        {"day": today + timedelta(days=5),   "time": "10:00", "title": "Swimming lesson"},
    ]}


def get_events() -> dict:
    """Return {"events": [{"day": date, "time": "HH:MM" | None, "title": str}], "error": str | None}."""
    if config.HA_MOCK:
        return mock_events()
    if not config.CALENDAR_ICS_URLS:
        return {"events": [], "error": "CALENDAR_ICS_URLS not set"}

    try:
        import icalendar  # type: ignore
        import recurring_ical_events  # type: ignore
    except ImportError:
        return {"events": [], "error": "pip install icalendar recurring-ical-events"}

    today  = date.today()
    events = []
    try:
        for url in config.CALENDAR_ICS_URLS:
            with urllib.request.urlopen(url, timeout=15) as resp:
                cal = icalendar.Calendar.from_ical(resp.read())
            for ev in recurring_ical_events.of(cal).between(today, today + timedelta(days=config.CALENDAR_DAYS)):
                start = ev["DTSTART"].dt
                if isinstance(start, datetime):
                    start = start.astimezone() if start.tzinfo else start
                    day, time = start.date(), start.strftime("%H:%M")
                else:
                    day, time = start, None
                events.append({"day": max(day, today), "time": time, "title": str(ev.get("SUMMARY", "(no title)"))})
    except Exception as exc:
        # Don't include the exception text: it can contain the secret URL
        return {"events": [], "error": f"Calendar unavailable ({type(exc).__name__})"}

    events.sort(key=lambda e: (e["day"], e["time"] or ""))
    return {"events": events, "error": None}


def _day_label(day: date) -> str:
    delta = (day - date.today()).days
    if delta == 0:
        return "Today"
    if delta == 1:
        return "Tomorrow"
    return f"{day:%A} {day.day} {day:%b}"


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

    if data.get("error") or not data["events"]:
        msg = data.get("error") or "Nothing planned"
        draw.text((width // 2, height // 2), msg, anchor="mm",
                  fill=_FLAME if data.get("error") else dim, font=f(26, True))
        return img

    hf, tf, ef = f(22, True), f(20), f(22)
    row_h, head_h = int(34 * s), int(46 * s)
    y, bottom = m, height - m
    title_x = m + int(90 * s)
    last_day = None
    shown = 0
    for ev in data["events"]:
        need = row_h + (head_h if ev["day"] != last_day else 0)
        if y + need > bottom:
            draw.text((m, y), f"+ {len(data['events']) - shown} more", fill=dim, font=tf)
            break
        if ev["day"] != last_day:
            draw.text((m, y), _day_label(ev["day"]), fill=ink, font=hf)
            y += int(32 * s)
            draw.line((m, y, width - m, y), fill=rule, width=1)
            y += int(14 * s)
            last_day = ev["day"]
        draw.text((m, y), ev["time"] or "All day", fill=dim, font=tf)
        draw.text((title_x, y), _fit(draw, ev["title"], ef, width - m - title_x), fill=ink, font=ef)
        y += row_h
        shown += 1
    return img
