"""KNMI public weather warnings (dataset KNMI-public-weather-warnings 1.0, JSON snapshots).

Each file is a full snapshot that replaces the previous one (a new file on every change, plus a daily heartbeat).
A warning has one or more parts; each part has its own colour, period and area (GeoJSON MultiPolygon, lon/lat).
The app gets the parts that cover its point and have not yet expired, including ones that start later."""
from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass

from .geo import point_in_polygon

COLOR_NL = {'yellow': 'geel', 'orange': 'oranje', 'red': 'rood'}
COLOR_RANK = {'red': 3, 'orange': 2, 'yellow': 1}
# phenomenon codes seen in the feed (fog, road-ice) plus the ones the KNMI warns for; unknown codes pass through
PHENOMENON_NL = {'fog': 'mist', 'road-ice': 'gladheid', 'snow': 'sneeuw', 'snow-ice': 'sneeuw en gladheid', 'ice': 'ijzel',
                 'rain': 'regen', 'thunderstorm': 'onweer', 'wind': 'wind', 'gusts': 'windstoten', 'heat': 'hitte',
                 'cold': 'kou', 'spouts': 'windhozen', 'waterspouts': 'waterhozen'}


def parse_time(s: str | None) -> dt.datetime | None:
    if not s:
        return None
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')).astimezone(dt.timezone.utc)


@dataclass
class Part:
    warning: dict          # the fields shared by all parts of one warning
    color: str
    severity: str | None
    onset: dt.datetime | None
    expires: dt.datetime | None
    polygons: list         # list of polygons; a polygon is a list of rings of (lon, lat)
    bbox: tuple[float, float, float, float]  # min lon, min lat, max lon, max lat
    area_nl: str | None
    impact_nl: str | None
    instruction_nl: str | None
    probability: str | None

    def covers(self, lat: float, lon: float) -> bool:
        x0, y0, x1, y1 = self.bbox
        if not (x0 <= lon <= x1 and y0 <= lat <= y1):
            return False
        return any(point_in_polygon(lat, lon, poly) for poly in self.polygons)


@dataclass
class Warnings:
    issued: dt.datetime
    parts: list[Part]

    def at(self, lat: float, lon: float, now: dt.datetime) -> list[dict]:
        out = []
        for p in self.parts:
            if p.expires and p.expires <= now:
                continue
            if not p.covers(lat, lon):
                continue
            w = p.warning
            out.append({
                'phenomenon': w['phenomenon'], 'phenomenon_nl': PHENOMENON_NL.get(w['phenomenon'], w['phenomenon']),
                'type': w['type'], 'color': p.color, 'color_nl': COLOR_NL.get(p.color, p.color),
                'severity': p.severity, 'onset': _iso(p.onset), 'expires': _iso(p.expires),
                'headline': w['headline'], 'description': w['description'], 'area': p.area_nl,
                'impact': p.impact_nl, 'instruction': p.instruction_nl, 'probability': p.probability,
            })
        # most severe first, then the earliest
        out.sort(key=lambda x: (-COLOR_RANK.get(x['color'], 0), x['onset'] or ''))
        return out


def _iso(t: dt.datetime | None) -> str | None:
    return None if t is None else t.isoformat().replace('+00:00', 'Z')


def _nl(d, *keys):
    for k in keys:
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d if isinstance(d, str) and d.strip() else None


def _polygons(area: dict) -> list:
    if not isinstance(area, dict):
        return []
    if area.get('type') == 'Polygon':
        polys = [area.get('coordinates') or []]
    elif area.get('type') == 'MultiPolygon':
        polys = area.get('coordinates') or []
    else:
        return []
    return [[[(float(x), float(y)) for x, y, *_ in ring] for ring in poly] for poly in polys if poly]


def read_warnings(path: str) -> Warnings:
    with open(path, encoding='utf-8') as f:
        d = json.load(f)
    issued = parse_time((d.get('metadata') or {}).get('generated_at'))
    if issued is None:
        raise ValueError('waarschuwingen zonder generated_at')
    parts = []
    for w in d.get('warnings') or []:
        if w.get('status') not in (None, 'active') or w.get('operational_status') not in (None, 'Actual'):
            continue
        shared = {'phenomenon': w.get('phenomenon') or 'onbekend', 'type': w.get('warning_type'),
                  'headline': _nl(w, 'texts', 'nl', 'headline'), 'description': _nl(w, 'texts', 'nl', 'description')}
        for p in w.get('parts') or []:
            if p.get('status') not in (None, 'active'):
                continue
            polys = _polygons(p.get('area'))
            pts = [pt for poly in polys for ring in poly for pt in ring]
            if not pts:
                continue
            xs, ys = [x for x, _ in pts], [y for _, y in pts]
            parts.append(Part(
                shared, p.get('color') or '', p.get('severity'),
                parse_time(p.get('onset') or w.get('onset')), parse_time(p.get('expires') or w.get('expires')),
                polys, (min(xs), min(ys), max(xs), max(ys)), _nl(p, 'area_description', 'nl'),
                _nl(p, 'guidance', 'nl', 'impact'), _nl(p, 'guidance', 'nl', 'instruction'),
                p.get('probability_percentage_range')))
    return Warnings(issued, parts)
