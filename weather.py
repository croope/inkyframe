"""
weather.py — Fetch current weather from OpenWeatherMap and cache it.

The result is cached to /tmp for one hour so that the Pi does not make a
network request on every display update.

Requires WEATHER_API_KEY and WEATHER_LOCATION to be set in config.py.
Returns None silently when the feature is disabled or unavailable.
"""

from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path
from typing import Optional

import config

_CACHE_FILE = Path("/tmp/photoframe_weather.json")
_CACHE_TTL  = 3600  # seconds

# Map the first two characters of an OWM icon code to a short description
_ICON_MAP = {
    "01": "Sunny",
    "02": "Mostly Sunny",
    "03": "Cloudy",
    "04": "Overcast",
    "09": "Showers",
    "10": "Rain",
    "11": "Thunderstorm",
    "13": "Snow",
    "50": "Foggy",
}


def _load_cache() -> Optional[dict]:
    try:
        if _CACHE_FILE.exists():
            data = json.loads(_CACHE_FILE.read_text())
            if time.time() - data.get("_ts", 0) < _CACHE_TTL:
                return data.get("details")
    except Exception:
        pass
    return None


def _save_cache(details: dict) -> None:
    try:
        _CACHE_FILE.write_text(json.dumps({"details": details, "_ts": time.time()}))
    except Exception:
        pass


def get_details() -> Optional[dict]:
    """
    Return current conditions as {condition, temperature, humidity, wind_speed,
    wind_unit, unit}, or None if the feature is disabled or the request fails.
    """
    if not config.SHOW_WEATHER:
        return None
    if not config.WEATHER_API_KEY or not config.WEATHER_LOCATION:
        return None

    cached = _load_cache()
    if cached:
        return cached

    try:
        url = (
            "https://api.openweathermap.org/data/2.5/weather"
            f"?q={config.WEATHER_LOCATION}"
            f"&appid={config.WEATHER_API_KEY}"
            f"&units={config.WEATHER_UNITS}"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "photoframe/1.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read())

        metric  = config.WEATHER_UNITS == "metric"
        details = {
            "condition":   _ICON_MAP.get(data["weather"][0]["icon"][:2], data["weather"][0]["main"]),
            "temperature": data["main"]["temp"],
            "humidity":    data["main"].get("humidity"),
            "wind_speed":  data.get("wind", {}).get("speed"),
            "wind_unit":   "m/s" if metric else "mph",
            "unit":        "°C" if metric else "°F",
        }
        _save_cache(details)
        return details

    except Exception:
        return None


def get_weather() -> Optional[str]:
    """Return a short weather string such as ``"Rain  14°C"``, or ``None``."""
    details = get_details()
    if details is None:
        return None
    return f"{details['condition']}  {round(details['temperature'])}{details['unit']}"
