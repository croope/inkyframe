import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

PHOTO_DIR   = Path("/home/croope/Loopy")
ARTWORK_DIR = Path("/home/croope/Artwork")
STATE_FILE  = Path("/home/croope/.photoframe_state.json")
DB_FILE     = Path("/home/croope/.photoframe.db")

# ---------------------------------------------------------------------------
# Display style
#   "auto"    — intelligently chosen per image (recommended)
#   "gallery" — always use a white/cream mount regardless of orientation
# ---------------------------------------------------------------------------

STYLE = "auto"

# ---------------------------------------------------------------------------
# Physical frame orientation
#   "landscape" — frame is wider than tall (default)
#   "portrait"  — frame is rotated 90° so it is taller than wide
# ---------------------------------------------------------------------------

FRAME_ORIENTATION = "portrait"   # default; the orientation button overrides it
ORIENTATION_FILE  = Path("/home/croope/.photoframe_orientation.json")
LOCK_FILE         = Path("/tmp/photoframe.lock")

# ---------------------------------------------------------------------------
# Buttons (BCM GPIO numbers, active low)
#   Inky Impression 7.3" (2025): A=5, B=6, C=25, D=24
#   Older Inky Impression 4"/5.7"/7.3": A=5, B=6, C=16, D=24
# ---------------------------------------------------------------------------

BUTTON_PINS = {"A": 5, "B": 6, "C": 16, "D": 24}

# ---------------------------------------------------------------------------
# Home Assistant dashboard mode
#   Create a long-lived token in HA: Profile -> Security -> Long-lived access tokens
#   and export it as HA_TOKEN in the service environment (don't commit it).
# ---------------------------------------------------------------------------

HA_URL            = "http://homeassistant.local:8123"
HA_TOKEN          = os.environ.get("HA_TOKEN", "")
HA_MOCK           = True   # True = fake data (also for the calendar), for working away from home
HA_WEATHER_ENTITY = "weather.home"
HA_CLIMATE_ENTITIES = {     # label shown on the frame -> climate entity id
    "Living Room": "climate.living_room",
    "Office":     "climate.bedroom",
    "Bedroom":     "climate.snug",
    "Baby room": "climate.study"
}

# Music Assistant players as exposed in HA; the first one that is playing is shown
HA_MEDIA_PLAYERS = ["media_player.living_room_denon_avr_x1700h"]

# ---------------------------------------------------------------------------
# Extra screens
# ---------------------------------------------------------------------------

# Modes the B button steps through, in order
MODE_CYCLE = ["photo", "dashboard", "nowplaying", "clock", "calendar", "quote", "artwork"]

# D button: seconds between new images in photo / artwork mode while auto-advance is on.
# Pimoroni recommend at least 180s between refreshes to protect the panel.
AUTO_ADVANCE_SECONDS = 180

# Google Calendar: Settings -> the calendar -> "Secret address in iCal format".
# Treat these URLs like passwords; set via env var or keep them out of git.
CALENDAR_ICS_URLS = [u for u in os.environ.get("CALENDAR_ICS_URLS", "").split() if u]
CALENDAR_DAYS     = 7

# Optional own quotes, one "quote | author" per line (built-in list used if missing)
QUOTES_FILE = Path("/home/croope/quotes.txt")

# ---------------------------------------------------------------------------
# Overlays
# ---------------------------------------------------------------------------

SHOW_WEATHER   = True   # Requires WEATHER_API_KEY and WEATHER_LOCATION below
SHOW_CLOCK     = True   # Tiny clock in top-right corner
SHOW_DATE      = True    # EXIF date in caption
SHOW_LOCATION  = True    # GPS-derived place name in caption (needs internet or
                         # the optional reverse_geocoder package)
SHOW_FILENAME  = False   # Show filename stem as fallback caption

# ---------------------------------------------------------------------------
# Features
# ---------------------------------------------------------------------------

BLUR_PORTRAITS  = True   # Blurred version of the photo as background for
                         # portrait images — makes them fill the screen nicely
FACE_DETECTION  = True   # Shift crop centre to keep faces in frame
                         # (requires opencv-python)
PAPER_TEXTURE   = True   # Subtle paper grain on background
                         # (requires numpy — falls back gracefully without it)

# ---------------------------------------------------------------------------
# Day / night theme
#   "auto"  — cream background during the day, charcoal after sunset
#   "day"   — always cream
#   "night" — always charcoal
# ---------------------------------------------------------------------------

DAY_NIGHT = "auto"

# Coordinates used for sunrise/sunset calculation (change to your location)
LATITUDE  = 52.1894
LONGITUDE = 1.1608

# ---------------------------------------------------------------------------
# Weather  (OpenWeatherMap free tier — https://openweathermap.org/api)
# ---------------------------------------------------------------------------

WEATHER_API_KEY  = "73e8204fa13a6049e07f1b4609cd778b"           # Your API key
WEATHER_LOCATION = "Cambridge,GB"  # City name accepted by OWM
WEATHER_UNITS    = "metric"     # "metric" (°C) or "imperial" (°F)

# ---------------------------------------------------------------------------
# Fonts  (DejaVu is pre-installed on Raspberry Pi OS)
# ---------------------------------------------------------------------------

FONT      = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

FONT_SIZE_CAPTION = 22
FONT_SIZE_SMALL   = 16

# ---------------------------------------------------------------------------
# Layout geometry
# ---------------------------------------------------------------------------

MARGIN         = 36
CAPTION_HEIGHT = 48

# ---------------------------------------------------------------------------
# Supported image extensions
# ---------------------------------------------------------------------------

SUPPORTED = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp", ".heic"}

# ---------------------------------------------------------------------------
# Playlist
# ---------------------------------------------------------------------------

# How many recently shown images to remember (to avoid close repeats)
RECENT_WINDOW = 10
