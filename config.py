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

# Final counter-clockwise rotation (degrees) applied to the image sent to the panel
DISPLAY_ROTATION = {"landscape": 0, "portrait": 90}

# ---------------------------------------------------------------------------
# Buttons (BCM GPIO numbers, active low; A is the top button)
#   A: refresh / next image    B: toggle auto-advance
#   C: toggle orientation      D: next mode (hold for the Status screen)
# ---------------------------------------------------------------------------

BUTTON_PINS = {"A": 5, "B": 6, "C": 16, "D": 24}
BUTTON_HOLD_SECONDS   = 1.0   # hold D this long to open / close Status
BUTTON_SETTLE_SECONDS = 2.0   # quiet time after the last press before the panel refreshes
SHOW_STATUS_BADGE     = True  # small mode / auto-advance label in the bottom-left corner

# ---------------------------------------------------------------------------
# Home Assistant dashboard mode
#   Create a long-lived token in HA: Profile -> Security -> Long-lived access tokens
#   and export it as HA_TOKEN in the service environment (don't commit it).
# ---------------------------------------------------------------------------

HA_URL            = "http://homeassistant.local:8123"
HA_TOKEN          = os.environ.get("HA_TOKEN", "")
HA_MOCK           = False   # True = fake data (also for the calendar), for working away from home
HA_CLIMATE_ENTITIES = {     # label shown on the frame -> climate entity id
    "Living Room": "climate.living_room",
    "Office":     "climate.bedroom",
    "Bedroom":     "climate.snug",
    "Baby room": "climate.study"
}

# Optional, by room label. Icons are guessed from the name; override with
# sofa, bed, baby, desk, kitchen, bath or home. Humidity is read from the
# thermostat's current_humidity attribute unless a sensor entity is given here.
HA_ROOM_ICONS       = {}
HA_HUMIDITY_ENTITIES = {}    # e.g. {"Living Room": "sensor.living_room_humidity"}

# Music Assistant players as exposed in HA; the first one that is playing is shown
HA_MEDIA_PLAYERS = ["media_player.living_room_denon_avr_x1700h"]

# ---------------------------------------------------------------------------
# Extra screens
# ---------------------------------------------------------------------------

# Modes the D button steps through, in order
MODE_CYCLE = ["photo", "immich", "dashboard", "nowplaying", "weather", "calendar", "artwork"]

# Immich mode. API key: Immich -> Account settings -> API keys
# (needs asset.read and asset.view). Set both via the service environment.
IMMICH_URL        = os.environ.get("IMMICH_URL", "http://immich.local:2283")
IMMICH_API_KEY    = os.environ.get("IMMICH_API_KEY", "")
IMMICH_YEARS_BACK = 25

# Where each new photo comes from, as relative weights (0 disables a source).
# "album" needs IMMICH_FRAME_ALBUM: add photos to that album in the Immich app to send them to the frame.
IMMICH_WEIGHTS     = {"on_this_day": 3, "favourites": 2, "album": 2}
IMMICH_FRAME_ALBUM = "Frame"
IMMICH_NO_REPEAT   = 100      # don't show any of the last N photos again
IMMICH_CACHE_DIR   = Path("~/.photoframe_immich").expanduser()
IMMICH_CACHE_MAX   = 50       # photos kept for re-showing and for when Immich is unreachable

# D button: seconds between new images in photo / immich / artwork mode while auto-advance is on.
# Pimoroni recommend at least 180s between refreshes to protect the panel.
AUTO_ADVANCE_SECONDS = 180

# Demo (hold B): cycles through these screens, and any button press stops it. A refresh every
# minute or so is far faster than Pimoroni's advice above, so keep demos short.
DEMO_MODES            = ["photo", "immich", "artwork", "dashboard", "nowplaying", "weather", "calendar", "status"]
DEMO_SECONDS          = 30      # time on each screen once its ~30s panel refresh has finished
DEMO_DURATION_SECONDS = 1800    # the demo stops by itself after this long

# Seconds between automatic checks of the non-photo screens. An unchanged screen is
# not sent to the panel, so short intervals only cost a data fetch.
MODE_REFRESH_SECONDS = {
    "dashboard":  900,
    "nowplaying": 180,
    "weather":    1800,
    "calendar":   900,
    "status":     300,
}
NOWPLAYING_ACTIVE_SECONDS = 30    # check this often while music is playing or paused

# Info screens return to your photo mode after this many seconds without a button press (0 = stay)
INFO_MODES            = ("dashboard", "nowplaying", "weather", "calendar")
INFO_TIMEOUT_SECONDS   = 1800
STATUS_TIMEOUT_SECONDS = 300

# No automatic refreshes in this window (buttons still work). Example:
#   {"start": "23:00", "end": "07:00", "days": None}   # days = weekdays the window starts on, Mon=0
# At the start of the window an info screen is replaced by your photo mode. None = off.
QUIET_HOURS = {"start": "23:00", "end": "07:00", "days": None}

# Google Calendar: Settings -> the calendar -> "Secret address in iCal format".
# Treat these URLs like passwords; set via env var or keep them out of git.
CALENDAR_ICS_URLS = [u for u in os.environ.get("CALENDAR_ICS_URLS", "").split() if u]
CALENDAR_SHOW_WEEKENDS = False   # Mon-Fri only by default
CALENDAR_DAY_START     = 8       # first hour row; widened automatically if events fall outside
CALENDAR_DAY_END       = 22      # last hour row ends here (exclusive)

# Quote mode is disabled; quotes.py is kept for re-adding it. Optional own quotes, one "quote | author" per line
QUOTES_FILE = Path("~/quotes.txt").expanduser()

# ---------------------------------------------------------------------------
# Overlays
# ---------------------------------------------------------------------------

SHOW_WEATHER   = True   # Only used by weather.py (OpenWeatherMap), which nothing imports any more
SHOW_CLOCK     = False   # Tiny clock in top-right corner of photos
SHOW_LOCATION  = True   # Place name from the photo's GPS tag, bottom-right (needs: pip install reverse_geocoder)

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

# Coordinates for the weather screen and the sunrise/sunset day/night switch (set LATITUDE / LONGITUDE in the environment)
LATITUDE  = float(os.environ.get("LATITUDE", 51.5075))
LONGITUDE = float(os.environ.get("LONGITUDE", 0.1275))

# ---------------------------------------------------------------------------
# Weather  (OpenWeatherMap free tier — https://openweathermap.org/api)
# ---------------------------------------------------------------------------

WEATHER_API_KEY  = os.environ.get("OPENWEATHER_API_KEY", "")       # Your API key
WEATHER_LOCATION = "Cambridge,GB"  # City name accepted by OWM
WEATHER_UNITS    = "metric"     # "metric" (°C) or "imperial" (°F)
WEATHER_WIND_UNIT = "mph"       # "mph", "kmh", "ms" or "kn" (weather screen)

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
