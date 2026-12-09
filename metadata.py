"""
metadata.py — Image analysis and caching.

The first time an image is seen its metadata is extracted and stored in a
small SQLite database so that subsequent updates are instant.  Stored data:

  • orientation  (landscape / portrait / panorama / square)
  • aspect ratio
  • EXIF date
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
            "SELECT * FROM image_cache WHERE path = ? AND mtime = ?",
            (str(path), mtime),
        ).fetchone()
    if row:
        d = dict(row)
        d["face_rects"] = json.loads(d["face_rects"])
        return d
    return None


def _write_cache(data: dict) -> None:
    with _connect() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO image_cache
                (path, mtime, orientation, aspect_ratio, face_count, face_rects,
                 exif_date, gps_lat, gps_lon, location, is_favourite)
            VALUES
                (:path, :mtime, :orientation, :aspect_ratio, :face_count,
                 :face_rects, :exif_date, :gps_lat, :gps_lon, :location,
                 :is_favourite)
            """,
            data,
        )
        conn.commit()


# ---------------------------------------------------------------------------
# EXIF helpers
# ---------------------------------------------------------------------------

def _exif_date(img: Image.Image) -> Optional[str]:
    try:
        exif = img.getexif()
        for tag, value in exif.items():
            if ExifTags.TAGS.get(tag) == "DateTimeOriginal":
                dt = datetime.strptime(value, "%Y:%m:%d %H:%M:%S")
                return dt.strftime("%d %b %Y")
    except Exception:
        pass
    return None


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

def analyse(path: Path, img: Image.Image) -> dict:
    """
    Return a metadata dict for *path* / *img*.

    Results are cached in the SQLite database keyed on the file path and
    mtime, so repeated calls are essentially free.
    """
    cached = _read_cache(path)
    if cached:
        return cached

    mtime                   = path.stat().st_mtime
    orientation, aspect_ratio = _orientation(img)
    exif_date               = _exif_date(img)

    face_count = 0
    face_rects: List = []
    if config.FACE_DETECTION:
        try:
            from face_detect import detect_faces
            face_rects = detect_faces(img)
            face_count = len(face_rects)
        except Exception:
            pass

    data = {
        "path":         str(path),
        "mtime":        mtime,
        "orientation":  orientation,
        "aspect_ratio": aspect_ratio,
        "face_count":   face_count,
        "face_rects":   json.dumps(face_rects),
        "exif_date":    exif_date,
        "gps_lat":      None,  # columns kept so existing cache databases still work
        "gps_lon":      None,
        "location":     None,
        "is_favourite": 0,
    }
    _write_cache(data)

    data["face_rects"] = face_rects
    return data
