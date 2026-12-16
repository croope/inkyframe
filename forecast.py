"""
forecast.py — Current conditions, hourly and 7-day forecast from Open-Meteo.

Open-Meteo needs no API key. The location comes from LATITUDE / LONGITUDE in
config.py. Results are cached for 30 minutes; if a refresh fails, an older
cached result is used rather than showing nothing.
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import config

_CACHE_FILE = Path("/tmp/photoframe_forecast.json")
_CACHE_TTL  = 1800


def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "photoframe/1.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())


def _fetch() -> dict:
    metric = config.WEATHER_UNITS == "metric"
    where  = {"latitude": config.LATITUDE, "longitude": config.LONGITUDE}

    raw = _get("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({
        **where,
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,"
                   "wind_speed_10m,pressure_msl,is_day",
        "hourly":  "temperature_2m,precipitation_probability,visibility",
        "daily":   "weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset,uv_index_max",
        "timezone": "auto",
        "forecast_days": 7,
        "temperature_unit": "celsius" if metric else "fahrenheit",
        "wind_speed_unit": config.WEATHER_WIND_UNIT,
    }))

    aqi: Optional[int] = None
    try:
        air = _get("https://air-quality-api.open-meteo.com/v1/air-quality?" + urllib.parse.urlencode({
            **where, "current": "european_aqi",
        }))
        aqi = air["current"]["european_aqi"]
    except Exception:
        pass

    cur, hourly, daily = raw["current"], raw["hourly"], raw["daily"]
    this_hour = cur["time"][:13]
    start = next((i for i, t in enumerate(hourly["time"]) if t[:13] == this_hour), 0)
    end   = min(start + 25, len(hourly["time"]))

    return {
        "place":     config.WEATHER_LOCATION.split(",")[0],
        "unit":      "°C" if metric else "°F",
        "wind_unit": config.WEATHER_WIND_UNIT,
        "distance":  "km" if metric else "mi",
        "now": {
            "temp":       cur["temperature_2m"],
            "feels":      cur["apparent_temperature"],
            "humidity":   cur["relative_humidity_2m"],
            "pressure":   cur["pressure_msl"],
            "wind":       cur["wind_speed_10m"],
            "code":       cur["weather_code"],
            "is_day":     bool(cur["is_day"]),
            "visibility": hourly["visibility"][start],  # metres
            "aqi":        aqi,
        },
        "sunrise": daily["sunrise"][0][11:16],
        "sunset":  daily["sunset"][0][11:16],
        "uv":      daily["uv_index_max"][0],
        "hourly": [
            {"hour": int(hourly["time"][i][11:13]),
             "temp": hourly["temperature_2m"][i],
             "pop":  hourly["precipitation_probability"][i] or 0}
            for i in range(start, end)
        ],
        "daily": [
            {"date": daily["time"][i], "code": daily["weather_code"][i],
             "hi": daily["temperature_2m_max"][i], "lo": daily["temperature_2m_min"][i]}
            for i in range(len(daily["time"]))
        ],
        "error": None,
    }


def mock_forecast() -> dict:
    now   = datetime.now()
    hours = [(now + timedelta(hours=i)).hour for i in range(25)]
    temps = [7 + 4 * (1 - abs(h - 14) / 14) for h in hours]
    codes = [3, 61, 2, 0, 71, 3, 95]
    return {
        "place": "Cambridge", "unit": "°C", "wind_unit": "mph", "distance": "km",
        "now": {"temp": 9.4, "feels": 6.1, "humidity": 78, "pressure": 1011, "wind": 14,
                "code": 2, "is_day": True, "visibility": 8200, "aqi": 28},
        "sunrise": "07:48", "sunset": "15:52", "uv": 0.8,
        "hourly": [{"hour": h, "temp": t, "pop": (i * 13) % 80} for i, (h, t) in enumerate(zip(hours, temps))],
        "daily": [
            {"date": (now + timedelta(days=i)).date().isoformat(), "code": codes[i],
             "hi": 11 - i % 3, "lo": 4 + i % 4}
            for i in range(7)
        ],
        "error": None,
    }


def get_forecast() -> dict:
    """Return the forecast dict, or {"error": str} if nothing is available."""
    if config.HA_MOCK:
        return mock_forecast()

    cached = None
    try:
        saved = json.loads(_CACHE_FILE.read_text())
        cached = saved["data"]
        if time.time() - saved["ts"] < _CACHE_TTL:
            return cached
    except Exception:
        pass

    try:
        data = _fetch()
        try:
            _CACHE_FILE.write_text(json.dumps({"ts": time.time(), "data": data}))
        except OSError:
            pass
        return data
    except Exception as exc:
        if cached:
            return cached
        return {"error": f"Weather unavailable ({type(exc).__name__})"}
