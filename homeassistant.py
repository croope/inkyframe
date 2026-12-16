"""
homeassistant.py — Fetch heating status and now-playing info from a Home Assistant instance.

Uses the REST API (GET /api/states/<entity_id>) with a long-lived access token.
Set HA_MOCK = True in config.py (or use preview.py) for fake data when the
instance isn't reachable.
"""

from __future__ import annotations

import json
import urllib.request
from typing import Optional

from PIL import Image

import config


def _get_state(entity_id: str) -> dict:
    req = urllib.request.Request(
        f"{config.HA_URL.rstrip('/')}/api/states/{entity_id}",
        headers={"Authorization": f"Bearer {config.HA_TOKEN}"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())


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
    return {"name": name, "current": current, "target": target, "mode": mode, "action": action,
            "humidity": attrs.get("current_humidity")}


def mock_data() -> dict:
    return {
        "outside": {"temp": 9.4, "unit": "°C"},
        "zones": [
            {"name": "Living Room", "current": 19.2, "target": 21.0, "mode": "heat", "action": "heating", "humidity": 48},
            {"name": "Office",      "current": 20.1, "target": 20.0, "mode": "heat", "action": "idle",    "humidity": 44},
            {"name": "Bedroom",     "current": 17.8, "target": 17.0, "mode": "heat", "action": "idle",    "humidity": 52},
            {"name": "Baby room",   "current": 18.6, "target": None, "mode": "off",  "action": "off",     "humidity": None},
        ],
        "error": None,
    }


def mock_now_playing() -> dict:
    from PIL import Image, ImageDraw
    art = Image.new("RGB", (600, 600), (70, 110, 160))
    ImageDraw.Draw(art).ellipse((100, 100, 500, 500), fill=(230, 180, 60))
    return {
        "state": "playing", "title": "Here Comes the Sun", "artist": "The Beatles",
        "album": "Abbey Road", "art": art, "error": None,
    }


def _fetch_image(url: str):
    from io import BytesIO
    from urllib.parse import urljoin

    base = config.HA_URL.rstrip("/")
    url  = urljoin(base + "/", url)
    headers = {}
    # Only send the token to Home Assistant itself
    if url.startswith(base):
        headers["Authorization"] = f"Bearer {config.HA_TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return Image.open(BytesIO(resp.read(15_000_000))).convert("RGB")


def get_now_playing(with_art: bool = True) -> dict:
    """Return {"state", "title", "artist", "album", "art": PIL image | None, "error"}."""
    if config.HA_MOCK:
        return mock_now_playing()

    result: dict = {"state": "idle", "title": None, "artist": None, "album": None,
                    "art": None, "error": None}
    if not config.HA_TOKEN:
        result["error"] = "HA_TOKEN not set"
        return result

    try:
        states = [_get_state(e) for e in config.HA_MEDIA_PLAYERS]
    except Exception as exc:
        result["error"] = f"Home Assistant unreachable ({type(exc).__name__})"
        return result

    chosen = next((s for s in states if s.get("state") == "playing"), None) \
          or next((s for s in states if s.get("state") == "paused"), None)
    if chosen is None:
        return result

    attrs = chosen.get("attributes", {})
    result.update(state=chosen["state"], title=attrs.get("media_title"),
                  artist=attrs.get("media_artist"), album=attrs.get("media_album_name"))
    if with_art and attrs.get("entity_picture"):
        try:
            result["art"] = _fetch_image(attrs["entity_picture"])
        except Exception:
            pass  # fall back to a text-only screen
    return result


def _outside() -> Optional[dict]:
    """Outdoor temperature from the (cached) forecast, or None."""
    try:
        import forecast
        fc = forecast.get_forecast()
        return None if fc.get("error") else {"temp": fc["now"]["temp"], "unit": fc["unit"]}
    except Exception:
        return None


def get_dashboard_data() -> dict:
    """Return {"outside": dict | None, "zones": list, "error": str | None}."""
    if config.HA_MOCK:
        return mock_data()

    data: dict = {"outside": _outside(), "zones": [], "error": None}
    if not config.HA_TOKEN:
        data["error"] = "HA_TOKEN not set"
        return data

    try:
        for name, entity_id in config.HA_CLIMATE_ENTITIES.items():
            zone = _parse_zone(name, _get_state(entity_id))
            sensor = config.HA_HUMIDITY_ENTITIES.get(name)
            if sensor:
                try:
                    zone["humidity"] = float(_get_state(sensor)["state"])
                except Exception:
                    pass  # keep any humidity the thermostat itself reported
            data["zones"].append(zone)
    except Exception as exc:
        data["error"] = f"Home Assistant unreachable ({type(exc).__name__})"
    return data
