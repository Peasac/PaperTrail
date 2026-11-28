"""Geometry helpers for SealChain (guide section 8.6)."""

from __future__ import annotations

import math

EARTH_RADIUS_M = 6_371_000.0
MAX_SPEED_KMH = 120.0  # faster than this between two scans of one packet = copied QR


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in metres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def within_geofence(
    lat: float, lng: float, accuracy_m: float, c_lat: float, c_lng: float, radius_m: float
) -> tuple[bool, float]:
    """(inside, distance). Allowed distance is radius + GPS accuracy."""
    d = haversine_m(lat, lng, c_lat, c_lng)
    return d <= radius_m + accuracy_m, d


def implied_speed_kmh(distance_m: float, seconds: float) -> float:
    if seconds <= 0:
        return math.inf if distance_m > 50 else 0.0
    return (distance_m / 1000) / (seconds / 3600)
