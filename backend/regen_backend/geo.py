"""Geometry: distances, the KNMI radar projection and point-in-polygon."""
from __future__ import annotations

import math

EARTH_KM = 6371.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in km (the same formula as haversineKm in app.js)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat, dlon = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_KM * math.asin(math.sqrt(a))


class PolarStereographic:
    """Forward polar stereographic projection on an ellipsoid, north pole, true scale at lat_ts (Snyder 1987,
    eq. 21-33/21-34 with 15-9). Units follow a and b (km for the KNMI radar grid:
    +proj=stere +lat_0=90 +lon_0=0 +lat_ts=60 +a=6378137 +b=6356752 +units=km)."""

    def __init__(self, a: float, b: float, lat_ts: float, lon_0: float):
        self.a, self.lon_0 = a, lon_0
        self.e = math.sqrt(1 - (b * b) / (a * a))
        phc = math.radians(lat_ts)
        self.mc = math.cos(phc) / math.sqrt(1 - self.e ** 2 * math.sin(phc) ** 2)
        self.tc = self._t(phc)

    def _t(self, phi: float) -> float:
        es = self.e * math.sin(phi)
        return math.tan(math.pi / 4 - phi / 2) / ((1 - es) / (1 + es)) ** (self.e / 2)

    def forward(self, lat: float, lon: float) -> tuple[float, float]:
        rho = self.a * self.mc * self._t(math.radians(lat)) / self.tc
        dl = math.radians(lon - self.lon_0)
        return rho * math.sin(dl), -rho * math.cos(dl)


def parse_proj4(s: str) -> dict[str, str]:
    out = {}
    for part in s.split():
        if part.startswith('+') and '=' in part:
            k, v = part[1:].split('=', 1)
            out[k] = v
    return out


def point_in_ring(lat: float, lon: float, ring: list[tuple[float, float]]) -> bool:
    """Even-odd rule for one ring of (lon, lat) points (GeoJSON order). Good enough for warning areas of
    tens of km: the ring is treated as flat in lon/lat."""
    inside = False
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        if (y1 > lat) != (y2 > lat):
            x = x1 + (lat - y1) * (x2 - x1) / (y2 - y1)
            if lon < x:
                inside = not inside
    return inside


def point_in_polygon(lat: float, lon: float, polygon: list[list[tuple[float, float]]]) -> bool:
    """GeoJSON polygon: the first ring is the outline, further rings are holes."""
    if not polygon or not point_in_ring(lat, lon, polygon[0]):
        return False
    return not any(point_in_ring(lat, lon, hole) for hole in polygon[1:])
