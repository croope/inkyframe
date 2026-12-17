"""
agenda.py — Week-view calendar from shared calendars.

Uses each calendar's "secret address in iCal format" (Google Calendar ->
Settings -> the calendar -> Integrate calendar), so no OAuth is needed.
Anyone with that URL can read the calendar, so keep it out of version control.

Preview without hardware or network access:
    python preview.py calendar [--portrait] [--night]
"""

from __future__ import annotations

import math
import urllib.request
from datetime import date, datetime, time, timedelta
from typing import List, Tuple

from PIL import Image, ImageDraw

import config
import layouts
from nowplaying import _fit
from panel import BLACK, BLUE, GREEN, RED, WHITE, YELLOW

_FLAME   = RED
_WHITE   = WHITE
# (block colour, text colour) per calendar URL, in order
_COLOURS = [(BLUE, WHITE), (RED, WHITE), (GREEN, WHITE), (YELLOW, BLACK)]
_MAX_ALLDAY_LANES = 4


def week_range(today: date) -> Tuple[date, int]:
    """First day shown and number of days: this Monday-based week, or next week on a hidden weekend."""
    days  = 7 if config.CALENDAR_SHOW_WEEKENDS else 5
    start = today - timedelta(days=today.weekday())
    if today.weekday() >= days:
        start += timedelta(days=7)
    return start, days


def _mock_events(start: date) -> List[dict]:
    def timed(day: int, h: int, m: int, mins: int, title: str, cal: int) -> dict:
        begin = datetime.combine(start + timedelta(days=day), time(h, m))
        return {"title": title, "all_day": False, "start": begin, "end": begin + timedelta(minutes=mins), "cal": cal}

    def allday(day: int, span: int, title: str, cal: int) -> dict:
        first = start + timedelta(days=day)
        return {"title": title, "all_day": True, "start": first, "end": first + timedelta(days=span), "cal": cal}

    return [
        allday(0, 1, "Bins out", 1), allday(1, 4, "Holiday", 2), allday(3, 2, "Sam away", 0),
        timed(0, 9, 30, 120, "Weekly planning call", 2), timed(0, 17, 0, 150, "Parents' evening", 0),
        timed(1, 8, 30, 45, "Standup", 1), timed(1, 10, 0, 180, "Architecture", 0),
        timed(1, 11, 0, 60, "Infra demo", 0), timed(2, 9, 0, 90, "Dentist", 1),
        timed(2, 13, 0, 120, "Design review", 0), timed(3, 10, 0, 60, "Coffee with Adam", 1),
        timed(3, 10, 30, 120, "Sprint planning", 0), timed(3, 18, 30, 120, "Movie night", 1),
        timed(4, 12, 0, 30, "Lunch", 0), timed(4, 16, 0, 60, "Swimming lesson", 1),
    ]


def _local(dt: datetime) -> datetime:
    return dt.astimezone().replace(tzinfo=None) if dt.tzinfo else dt


def _normalise(ev, cal: int) -> dict:
    start = ev["DTSTART"].dt
    end   = ev["DTEND"].dt if "DTEND" in ev else None
    title = str(ev.get("SUMMARY", "(no title)"))
    if isinstance(start, datetime):
        start = _local(start)
        end   = _local(end) if isinstance(end, datetime) else start + timedelta(hours=1)
        return {"title": title, "all_day": False, "start": start, "end": end, "cal": cal}
    end = end if isinstance(end, date) and not isinstance(end, datetime) else start + timedelta(days=1)
    return {"title": title, "all_day": True, "start": start, "end": end, "cal": cal}


def get_week() -> dict:
    """Return {"start": date, "days": int, "events": [...], "error": str | None}."""
    start, days = week_range(date.today())
    data: dict  = {"start": start, "days": days, "events": [], "error": None}

    if config.HA_MOCK:
        data["events"] = _mock_events(start)
        return data
    if not config.CALENDAR_ICS_URLS:
        data["error"] = "CALENDAR_ICS_URLS not set"
        return data

    try:
        import icalendar  # type: ignore
        import recurring_ical_events  # type: ignore
    except ImportError:
        data["error"] = "pip install icalendar recurring-ical-events"
        return data

    try:
        for cal, url in enumerate(config.CALENDAR_ICS_URLS):
            with urllib.request.urlopen(url, timeout=15) as resp:
                parsed = icalendar.Calendar.from_ical(resp.read())
            for ev in recurring_ical_events.of(parsed).between(start, start + timedelta(days=days)):
                data["events"].append(_normalise(ev, cal))
    except Exception as exc:
        # Don't include the exception text: it can contain the secret URL
        data["events"] = []
        data["error"]  = f"Calendar unavailable ({type(exc).__name__})"
    return data


def _range_title(first: date, last: date) -> str:
    if (first.month, first.year) == (last.month, last.year):
        return f"{first.day} – {last.day} {last:%b %Y}"
    return f"{first.day} {first:%b} – {last.day} {last:%b %Y}"


def _hour_label(h: int) -> str:
    return f"{h:02d}:00"


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_w: float) -> List[str]:
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and draw.textlength(trial, font=font) > max_w:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line] if line else lines


def _pack(segments: List[dict]) -> None:
    """Give each timed segment a column ("col") and the width of its overlap group ("cols")."""
    segments.sort(key=lambda sg: (sg["begin"], sg["end"]))
    group: List[dict] = []
    col_ends: List[float] = []
    group_end = None

    def close() -> None:
        for sg in group:
            sg["cols"] = len(col_ends)

    for sg in segments:
        if group_end is not None and sg["begin"] >= group_end:
            close()
            group, col_ends, group_end = [], [], None
        for i, end in enumerate(col_ends):
            if end <= sg["begin"]:
                sg["col"], col_ends[i] = i, sg["end"]
                break
        else:
            sg["col"] = len(col_ends)
            col_ends.append(sg["end"])
        group.append(sg)
        group_end = sg["end"] if group_end is None else max(group_end, sg["end"])
    close()


def render(data: dict, width: int, height: int) -> Image.Image:
    img   = layouts._make_canvas(width, height, texture=False)
    draw  = ImageDraw.Draw(img)
    night = layouts._is_night()
    dim   = layouts._caption_col()
    ink   = layouts.ink()
    rule  = layouts._border_col()
    s     = min(width, height) / 480
    f     = lambda size, bold=False: layouts._font(max(9, int(size * s)), bold)

    if data.get("error"):
        draw.text((width // 2, height // 2), data["error"], anchor="mm", fill=_FLAME, font=f(24, True))
        return img

    first: date = data["start"]
    n: int      = data["days"]
    today       = date.today()
    m           = int(14 * s)
    gx0         = m + int(44 * s)
    col_w       = (width - m - gx0) / n

    def colour(ev: dict) -> Tuple[Tuple[int, int, int], Tuple[int, int, int]]:
        return _COLOURS[ev["cal"] % len(_COLOURS)]

    def dotted(x0: float, y0: float, x1: float, y1: float) -> None:
        # A solid line is too heavy and there is no grey, so draw every few pixels
        for k in range(0, int(max(x1 - x0, y1 - y0)) + 1, 4):
            px, py = (x0 + k, y0) if x1 > x0 else (x0, y0 + k)
            draw.point((int(px), int(py)), fill=rule)

    # Title and day headers
    draw.text((width // 2, m), _range_title(first, first + timedelta(days=n - 1)),
              anchor="ma", fill=ink, font=f(24, True))
    y, head_h = m + int(38 * s), int(24 * s)
    for i in range(n):
        day, x = first + timedelta(days=i), gx0 + col_w * i
        draw.text((x + col_w / 2, y + head_h / 2), f"{day:%a} {day.day}", anchor="mm",
                  fill=ink, font=f(13, day == today))
        if day == today:
            draw.rectangle((x + 1, y, x + col_w - 1, y + head_h), outline=ink, width=2)
    y += head_h

    # All-day bars, packed into lanes
    bars = []
    for ev in data["events"]:
        if ev["all_day"]:
            a, b = max((ev["start"] - first).days, 0), min((ev["end"] - first).days - 1, n - 1)
            if b >= a:
                bars.append((a, b, ev))
    bars.sort(key=lambda bar: (bar[0], bar[0] - bar[1]))
    lane_end: List[int] = []
    placed = []
    for a, b, ev in bars:
        lane = next((i for i, end in enumerate(lane_end) if end < a), len(lane_end))
        if lane == len(lane_end):
            lane_end.append(b)
        else:
            lane_end[lane] = b
        if lane < _MAX_ALLDAY_LANES:
            placed.append((a, b, lane, ev))
    lane_h   = int(18 * s)
    allday_h = max(1, min(len(lane_end), _MAX_ALLDAY_LANES)) * lane_h + 4
    draw.text((gx0 - 4, y + 3), "all day", anchor="ra", fill=dim, font=f(10))
    for a, b, lane, ev in placed:
        x0, x1 = gx0 + col_w * a + 1, gx0 + col_w * (b + 1) - 1
        y0 = y + 2 + lane * lane_h
        fill, text_colour = colour(ev)
        draw.rectangle((x0, y0, x1, y0 + lane_h - 2), fill=fill, outline=ink)
        bar_font = f(11)
        draw.text((x0 + 3, y0 + 1), _fit(draw, ev["title"], bar_font, x1 - x0 - 6), fill=text_colour, font=bar_font)
    y += allday_h

    # Timed events, split per day
    days: List[List[dict]] = [[] for _ in range(n)]
    for ev in data["events"]:
        if ev["all_day"]:
            continue
        for i in range(n):
            midnight = datetime.combine(first + timedelta(days=i), time.min)
            begin, end = max(ev["start"], midnight), min(ev["end"], midnight + timedelta(days=1))
            if end > begin:
                days[i].append({"title": ev["title"], "cal": ev["cal"],
                                "begin": (begin - midnight).total_seconds() / 60,
                                "end":   (end - midnight).total_seconds() / 60})

    all_segs = [sg for day in days for sg in day]
    h0, h1 = config.CALENDAR_DAY_START, config.CALENDAR_DAY_END
    if all_segs:
        h0 = max(0,  min(h0, int(min(sg["begin"] for sg in all_segs) // 60)))
        h1 = min(24, max(h1, math.ceil(max(sg["end"] for sg in all_segs) / 60)))
    bottom = height - (int(30 * s) if config.SHOW_STATUS_BADGE else m)
    hour_h = (bottom - y) / (h1 - h0)

    for k in range(h1 - h0 + 1):
        ly = y + k * hour_h
        dotted(gx0, ly, width - m, ly)
        if k < h1 - h0:
            draw.text((gx0 - 4, ly + 1), _hour_label(h0 + k), anchor="ra", fill=dim, font=f(10))
    for i in range(n + 1):
        dotted(gx0 + col_w * i, y, gx0 + col_w * i, bottom)

    ev_font, line_h = f(11), int(13 * s)
    for i, segs in enumerate(days):
        _pack(segs)
        for sg in segs:
            x0 = gx0 + col_w * (i + sg["col"] / sg["cols"]) + 1
            x1 = gx0 + col_w * (i + (sg["col"] + 1) / sg["cols"]) - 1
            y0 = max(y, y + (sg["begin"] / 60 - h0) * hour_h + 1)
            y1 = min(bottom, max(y0 + line_h, y + (sg["end"] / 60 - h0) * hour_h - 1))
            fill, text_colour = colour(sg)
            draw.rectangle((x0, y0, x1, y1), fill=fill, outline=ink)
            lines = _wrap(draw, sg["title"], ev_font, x1 - x0 - 6)
            room  = max(1, int((y1 - y0 - 2) // line_h))
            if len(lines) > room:
                lines = lines[:room]
                lines[-1] = _fit(draw, lines[-1] + " …", ev_font, x1 - x0 - 6)
            for j, line in enumerate(lines):
                draw.text((x0 + 3, y0 + 1 + j * line_h), _fit(draw, line, ev_font, x1 - x0 - 6),
                          fill=text_colour, font=ev_font)
    return img
