"""Lecture de la position GPS contenue dans les métadonnées EXIF d'une image (P3).

Aucune position n'est jamais inventée ni estimée : seule une position GPS EXIF complète et
valide est renvoyée (latitude, longitude, références N/S et E/O). Sinon ``None``.
Le moteur d'inférence (``inference.py``) n'est pas concerné : cette lecture est indépendante.
"""

import io
import math

from PIL import Image

GPS_IFD = 0x8825
LAT_REF, LAT, LON_REF, LON = 1, 2, 3, 4


def _to_degrees(value):
    """(degrés, minutes, secondes) EXIF -> degrés décimaux."""
    d, m, s = (float(v) for v in value)
    return d + m / 60.0 + s / 3600.0


def read_exif_gps(data):
    """Retourne ``(latitude, longitude)`` en degrés décimaux, ou ``None``."""
    try:
        with Image.open(io.BytesIO(data)) as im:
            gps = im.getexif().get_ifd(GPS_IFD)
    except Exception:
        return None
    if not gps or not all(k in gps for k in (LAT_REF, LAT, LON_REF, LON)):
        return None
    try:
        lat = _to_degrees(gps[LAT])
        lon = _to_degrees(gps[LON])
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    lat_ref = str(gps[LAT_REF]).strip().upper()[:1]
    lon_ref = str(gps[LON_REF]).strip().upper()[:1]
    if lat_ref not in ("N", "S") or lon_ref not in ("E", "W"):
        return None
    lat = -lat if lat_ref == "S" else lat
    lon = -lon if lon_ref == "W" else lon
    if not (math.isfinite(lat) and math.isfinite(lon)):
        return None
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return None
    if lat == 0.0 and lon == 0.0:  # valeur par défaut d'appareils sans fix GPS
        return None
    return round(lat, 7), round(lon, 7)
