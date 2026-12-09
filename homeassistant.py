"""
homeassistant.py — Fetch weather and heating status from a Home Assistant instance.

Uses the REST API (GET /api/states/<entity_id>) with a long-lived access token.
Set HA_MOCK = True in config.py (or pass --mock to dashboard.py) to use fake
data when the instance isn't reachable.
"""

from __future__ import annotations

import json
import urllib.request
from typing import Optional

import config

_CONDITIONS = {
    "clear-night":     "Clear",
    "cloudy":          "Cloudy",
    "exceptional":     "Exceptional",
    "fog":             "Foggy",
    "hail":            "Hail",
    "lightning":       "Thunderstorm",
    "lightning-rainy": "Thunderstorm",
    "partlycloudy":    "Partly Cloudy",
    "pouring":         "Heavy Rain",
    "rainy":           "Rain",
    "snowy":           "Snow",
    "snowy-rainy":     "Sleet",
    "sunny":           "Sunny",
    "windy":           "Windy",
    "windy-variant":   "Windy",
}


def _get_state(entity_id: str) -> dict:
    req = urllib.request.Request(
        f"{config.HA_URL.rstrip('/')}/api/states/{entity_id}",
        headers={"Authorization": f"Bearer {config.HA_TOKEN}"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())


def _parse_weather(state: dict) -> dict:
    attrs = state.get("attributes", {})
    return {
        "condition":   _CONDITIONS.get(state.get("state", ""), str(state.get("state", "")).title()),
        "temperature": attrs.get("temperature"),
        "humidity":    attrs.get("humidity"),
        "wind_speed":  attrs.get("wind_speed"),
        "wind_unit":   attrs.get("wind_speed_unit", ""),
        "unit":        attrs.get("temperature_unit", "°C"),
    }


def _parse_zone(name: str, state: dict) -> dict:
    attrs   = state.get("attributes", {})
    mode    = state.get("state", "unknown")
    current = attrs.get("current_temperature")
    target  = attrs.get("temperature")
    action  = attrs.get("hvac_action")
    if action is None:
        # Not every thermostat reports hvac_action
        heating = mode != "off" and None not in (current, target) and current < target
        action  = "heating" if heating else ("off" if mode == "off" else "idle")
    return {"name": name, "current": current, "target": target, "mode": mode, "action": action}


def mock_data() -> dict:
    return {
        "weather": {
            "condition": "Partly Cloudy", "temperature": 9.4, "humidity": 78,
            "wind_speed": 14, "wind_unit": "km/h", "unit": "°C",
        },
        "zones": [
            {"name": "Living Room", "current": 19.2, "target": 21.0, "mode": "heat", "action": "heating"},
            {"name": "Bedroom",     "current": 17.8, "target": 17.0, "mode": "heat", "action": "idle"},
            {"name": "Study",       "current": 16.1, "target": None, "mode": "off",  "action": "off"},
        ],
        "error": None,
    }


def get_dashboard_data() -> dict:
    """Return {"weather": dict | None, "zones": list, "error": str | None}."""
    if config.HA_MOCK:
        return mock_data()

    data: dict = {"weather": None, "zones": [], "error": None}
    if not config.HA_TOKEN:
        data["error"] = "HA_TOKEN not set"
        return data

    try:
        if config.HA_WEATHER_ENTITY:
            data["weather"] = _parse_weather(_get_state(config.HA_WEATHER_ENTITY))
        for name, entity_id in config.HA_CLIMATE_ENTITIES.items():
            data["zones"].append(_parse_zone(name, _get_state(entity_id)))
    except Exception as exc:
        data["error"] = f"Home Assistant unreachable ({type(exc).__name__})"
    return data
