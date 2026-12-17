"""
hints.py — When an automatic refresh is worth doing, and quiet hours.

Every screen has a ceiling in config.MODE_REFRESH_SECONDS; the hints here can
only bring a check forward (for example to the top of the hour, when the
weather chart shifts). Unchanged screens cost nothing on the panel because
main._push skips identical images.
"""

from __future__ import annotations

from datetime import datetime, time as dtime, timedelta
from typing import Optional

import config

_state: dict = {}
_MIN_SECONDS = 30


def remember(key: str, value) -> None:
    _state[key] = value


def refresh_interval(mode: str, last_render: datetime) -> float:
    """Seconds after last_render at which the screen should be checked again."""
    ceiling = config.MODE_REFRESH_SECONDS.get(mode, 900)
    if mode == "weather":
        # The 24-hour chart and the day/night icons shift on the hour
        target = last_render.replace(minute=0, second=5, microsecond=0) + timedelta(hours=1)
    elif mode == "calendar":
        # Today's column header moves at midnight
        target = datetime.combine(last_render.date() + timedelta(days=1), dtime(0, 0, 5))
    elif mode == "nowplaying" and _state.get("nowplaying") in ("playing", "paused"):
        return max(_MIN_SECONDS, min(ceiling, config.NOWPLAYING_ACTIVE_SECONDS))
    else:
        return ceiling
    return max(_MIN_SECONDS, min(ceiling, (target - last_render).total_seconds()))


def _parse(text: str) -> dtime:
    return datetime.strptime(text, "%H:%M").time()


def in_quiet_hours(now: Optional[datetime] = None) -> bool:
    """True inside config.QUIET_HOURS. "days" lists the weekdays (Mon=0) on which the window starts."""
    quiet = config.QUIET_HOURS
    if not quiet:
        return False
    now = now or datetime.now()
    start, end, t = _parse(quiet["start"]), _parse(quiet["end"]), now.time()
    if start <= end:
        inside, start_day = start <= t < end, now.date()
    else:
        inside = t >= start or t < end
        start_day = now.date() if t >= start else now.date() - timedelta(days=1)
    days = quiet.get("days")
    return inside and (days is None or start_day.weekday() in days)
