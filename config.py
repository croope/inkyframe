import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

PHOTO_DIR   = Path("~/Pictures").expanduser()
ARTWORK_DIR = Path("~/Artwork").expanduser()
STATE_FILE  = Path("~/.photoframe_state.json").expanduser()
DB_FILE     = Path("~/.photoframe.db").expanduser()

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
ORIENTATION_FILE  = Path("~/.photoframe_orientation.json").expanduser()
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
HA_MOCK           = False   # True = fake data (also for the calendar), for working away from home
HA_WEATHER_ENTITY = ""   # a weather.* entity; leave empty to use OpenWeatherMap instead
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
MODE_CYCLE = ["photo", "immich", "dashboard", "nowplaying", "clock", "calendar", "quote", "artwork"]

# Immich "on this day" mode. API key: Immich -> Account settings -> API keys
# (needs asset.read and asset.view). Set both via the service environment.
IMMICH_URL        = os.environ.get("IMMICH_URL", "http://immich.local:2283")
IMMICH_API_KEY    = os.environ.get("IMMICH_API_KEY", "")
IMMICH_YEARS_BACK = 25
IMMICH_CACHE_FILE = Path("~/.photoframe_immich.jpg").expanduser()

# D button: seconds between new images in photo / immich / artwork mode while auto-advance is on.
# Pimoroni recommend at least 180s between refreshes to protect the panel.
AUTO_ADVANCE_SECONDS = 180

# Seconds between automatic refreshes of the non-photo screens
MODE_REFRESH_SECONDS = {
    "dashboard":  900,
    "nowplaying": 180,
    "clock":      300,
    "calendar":   900,
    "quote":      21600,
}

# Google Calendar: Settings -> the calendar -> "Secret address in iCal format".
# Treat these URLs like passwords; set via env var or keep them out of git.
CALENDAR_ICS_URLS = [u for u in os.environ.get("CALENDAR_ICS_URLS", "").split() if u]
CALENDAR_DAYS     = 7

# Optional own quotes, one "quote | author" per line (built-in list used if missing)
QUOTES_FILE = Path("~/quotes.txt").expanduser()

# ---------------------------------------------------------------------------
# Overlays
# ---------------------------------------------------------------------------

SHOW_WEATHER   = True   # Weather on the clock screen; needs WEATHER_API_KEY and WEATHER_LOCATION below
SHOW_CLOCK     = False   # Tiny clock in top-right corner of photos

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
LATITUDE  = float(os.environ.get("LATITUDE", 51.5075))
LONGITUDE = float(os.environ.get("LONGITUDE", 0.1275))

# ---------------------------------------------------------------------------
# Weather  (OpenWeatherMap free tier — https://openweathermap.org/api)
# ---------------------------------------------------------------------------

WEATHER_API_KEY  = os.environ.get("OPENWEATHER_API_KEY", "")       # Your API key
WEATHER_LOCATION = "Cambridge,GB"  # City name accepted by OWM
WEATHER_UNITS    = "metric"     # "metric" (°C) or "imperial" (°F)

# ---------------------------------------------------------------------------
# Fonts  (DejaVu is pre-installed on Raspberry Pi OS)
# ---------------------------------------------------------------------------

FONT      = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

FONT_SIZE_SMALL   = 16

# ---------------------------------------------------------------------------
# Layout geometry
# ---------------------------------------------------------------------------

MARGIN         = 36

# ---------------------------------------------------------------------------
# Supported image extensions
# ---------------------------------------------------------------------------

SUPPORTED = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp", ".heic"}

# ---------------------------------------------------------------------------
# Playlist
# ---------------------------------------------------------------------------

# How many recently shown images to remember (to avoid close repeats)
RECENT_WINDOW = 10
