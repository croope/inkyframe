"""
metadata.py — Image analysis and caching.

The first time an image is seen its metadata is extracted and stored in a
small SQLite database so that subsequent updates are instant.  Stored data:

  • orientation  (landscape / portrait / panorama / square)
  • aspect ratio
  • EXIF date
  • GPS coordinates (the place name is looked up lazily by get_location)
  • face count and bounding rectangles
  • favourite flag (can be set externally)
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

from PIL import ExifTags, Image

import config

# Bump when analyse() starts extracting something new, so cached rows are redone
ANALYSIS_VERSION = 2


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

def init_db() -> None:
    """Create the cache table if it does not already exist."""
    with _connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS image_cache (
                path         TEXT    PRIMARY KEY,
                mtime        REAL    NOT NULL,
                orientation  TEXT    NOT NULL,
                aspect_ratio REAL    NOT NULL,
                face_count   INTEGER NOT NULL DEFAULT 0,
                face_rects   TEXT    NOT NULL DEFAULT '[]',
                exif_date    TEXT,
                gps_lat      REAL,
                gps_lon      REAL,
                location     TEXT,
                is_favourite INTEGER NOT NULL DEFAULT 0
            )
        """)
        # Columns added after the first release; older databases get them here
        existing = {row[1] for row in conn.execute("PRAGMA table_info(image_cache)")}
        for column in ("analysis_version", "face_detected"):
            if column not in existing:
                conn.execute(f"ALTER TABLE image_cache ADD COLUMN {column} INTEGER NOT NULL DEFAULT 0")
        conn.commit()


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(config.DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


# ---------------------------------------------------------------------------
# Cache helpers
# ---------------------------------------------------------------------------

def _read_cache(path: Path) -> Optional[dict]:
    mtime = path.stat().st_mtime
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM image_cache WHERE path = ? AND mtime = ? AND analysis_version = ?",
            (str(path), mtime, ANALYSIS_VERSION),
        ).fetchone()
    if row is None:
        return None
    # Faces were never looked for (detection was off or OpenCV missing): redo it
    if config.FACE_DETECTION and not row["face_detected"]:
        return None
    d = dict(row)
    d["face_rects"] = json.loads(d["face_rects"])
    return d


def _write_cache(data: dict) -> None:
    with _connect() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO image_cache
                (path, mtime, orientation, aspect_ratio, face_count, face_rects,
                 exif_date, gps_lat, gps_lon, location, is_favourite,
                 analysis_version, face_detected)
            VALUES
                (:path, :mtime, :orientation, :aspect_ratio, :face_count,
                 :face_rects, :exif_date, :gps_lat, :gps_lon, :location,
                 :is_favourite, :analysis_version, :face_detected)
            """,
            data,
        )
        conn.commit()


# ---------------------------------------------------------------------------
# EXIF helpers
#
# These take the Exif object from the file as opened: converting or
# re-merging the image (as the colour enhancement does) discards it.
# ---------------------------------------------------------------------------

def _exif_date(exif: Optional[Image.Exif]) -> Optional[str]:
    if not exif:
        return None
    # DateTimeOriginal lives in the Exif sub-IFD; DateTime (file/edit time) is the fallback in IFD0
    candidates = (
        exif.get_ifd(ExifTags.IFD.Exif).get(ExifTags.Base.DateTimeOriginal),
        exif.get_ifd(ExifTags.IFD.Exif).get(ExifTags.Base.DateTimeDigitized),
        exif.get(ExifTags.Base.DateTime),
    )
    for value in candidates:
        try:
            return datetime.strptime(str(value).strip(), "%Y:%m:%d %H:%M:%S").strftime("%d %b %Y")
        except ValueError:
            continue
    return None


def _exif_gps(exif: Optional[Image.Exif]) -> Tuple[Optional[float], Optional[float]]:
    if not exif:
        return None, None
    try:
        gps = exif.get_ifd(ExifTags.IFD.GPSInfo)
        if not gps:
            return None, None

        def _degrees(dms, ref) -> float:
            d, m, s = (float(v) for v in dms)
            value = d + m / 60 + s / 3600
            return -value if str(ref).upper() in ("S", "W") else value

        lat = _degrees(gps[ExifTags.GPS.GPSLatitude], gps[ExifTags.GPS.GPSLatitudeRef])
        lon = _degrees(gps[ExifTags.GPS.GPSLongitude], gps[ExifTags.GPS.GPSLongitudeRef])
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None, None
    # Cameras write 0,0 when they have no fix
    if lat == 0 and lon == 0:
        return None, None
    return lat, lon


# ---------------------------------------------------------------------------
# Reverse geocoding (offline; optional `reverse_geocoder` package)
# ---------------------------------------------------------------------------

def _reverse_geocode(lat: float, lon: float) -> Optional[str]:
    """Nearest place name for (lat, lon), or None if reverse_geocoder is not installed."""
    try:
        import reverse_geocoder as rg  # type: ignore
    except ImportError:
        print("Location needs 'pip install reverse_geocoder'")
        return None
    try:
        # mode=1 is single-process, which is what you want on a Pi
        result = rg.search((lat, lon), mode=1, verbose=False)[0]
    except Exception as exc:
        print(f"Reverse geocoding failed: {exc}")
        return None
    return result.get("name") or result.get("admin1") or result.get("cc") or None


def get_location(meta: dict) -> Optional[str]:
    """
    Place name for an analysed image, looked up on first use and then cached.

    Nothing calls this unless config.SHOW_LOCATION is on, so the geocoder
    (slow to load on a Pi) is never imported by default.
    """
    if meta.get("location"):
        return meta["location"]
    if meta.get("gps_lat") is None or meta.get("gps_lon") is None:
        return None
    location = _reverse_geocode(meta["gps_lat"], meta["gps_lon"])
    if location:
        meta["location"] = location
        with _connect() as conn:
            conn.execute(
                "UPDATE image_cache SET location = ? WHERE path = ? AND mtime = ?",
                (location, meta["path"], meta["mtime"]),
            )
            conn.commit()
    return location


# ---------------------------------------------------------------------------
# Orientation
# ---------------------------------------------------------------------------

def _orientation(img: Image.Image) -> Tuple[str, float]:
    w, h = img.size
    ratio = w / h
    if ratio >= 1.8:
        return "panorama", ratio
    elif ratio > 1.05:
        return "landscape", ratio
    elif ratio < 0.95:
        return "portrait", ratio
    else:
        return "square", ratio


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def analyse(path: Path, img: Image.Image, exif: Optional[Image.Exif] = None) -> dict:
    """
    Return a metadata dict for *path* / *img*.

    *exif* must come from the image as opened (``Image.open(path).getexif()``);
    *img* may be the enhanced copy, which has no EXIF of its own.

    Results are cached in the SQLite database keyed on the file path and
    mtime, so repeated calls are essentially free.
    """
    cached = _read_cache(path)
    if cached:
        return cached

    mtime                   = path.stat().st_mtime
    orientation, aspect_ratio = _orientation(img)
    exif_date               = _exif_date(exif)
    gps_lat, gps_lon        = _exif_gps(exif)

    face_count    = 0
    face_rects: List = []
    face_detected = 0
    if config.FACE_DETECTION:
        import face_detect
        if face_detect.is_available():
            try:
                face_rects    = face_detect.detect_faces(img)
                face_count    = len(face_rects)
                face_detected = 1
            except Exception as exc:
                print(f"Face detection failed for {path.name}: {exc}")
        else:
            print("FACE_DETECTION is on but OpenCV is not installed (pip install opencv-python)")

    data = {
        "path":         str(path),
        "mtime":        mtime,
        "orientation":  orientation,
        "aspect_ratio": aspect_ratio,
        "face_count":   face_count,
        "face_rects":   json.dumps(face_rects),
        "exif_date":    exif_date,
        "gps_lat":      gps_lat,
        "gps_lon":      gps_lon,
        "location":     None,
        "is_favourite": 0,
        "analysis_version": ANALYSIS_VERSION,
        "face_detected":    face_detected,
    }
    _write_cache(data)

    data["face_rects"] = face_rects
    return data
