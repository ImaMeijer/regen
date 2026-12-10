"""Measurements kept on the server (fase 2, step 1).

- Every 10-minute record of the land stations goes into a SQLite database (`metingen.sqlite`) and stays there: for
  checking the forecasts later (F7, F8, the temperature correction). Columns carry the KNMI variable names.
- The measured radar (nl_rdr_data_rtcor_5m) is summed per hour on the whole grid and kept 48 hours (`radar-uur/`),
  for the app: the part of today that has passed. Per hour the sum on each station also goes into the database.

Times are UTC. An hour is [h, h + 1 h): the 10-minute records that END at h+10 ... h+60 and the 5-minute radar images
that END at h+5 ... h+60. The temperature of an hour is the record that ends AT h, like the model's value at h."""
from __future__ import annotations

import datetime as dt
import glob
import logging
import math
import os
import re
import sqlite3
import threading
from dataclasses import dataclass

import numpy as np

from .geo import haversine_km
from .observations import Observations, cloud_text, ww_text
from .radar import Grid, RadarImage
from .rainmap import RainMap

log = logging.getLogger('regen.history')

UTC = dt.timezone.utc
HOUR = dt.timedelta(hours=1)
TEN = dt.timedelta(minutes=10)
FIVE = dt.timedelta(minutes=5)
PAST_HOURS = 26          # hours before the current one in the JSON: today since midnight, also on the 25-hour day
RECENT = dt.timedelta(hours=PAST_HOURS + 2)   # records kept in memory for the hourly values
RADAR_KEEP = dt.timedelta(hours=48)
RADAR_MIN_IMAGES = 10    # an hour needs 10 of its 12 images; with 10 or 11 the sum is scaled up to 12
HOUR_MIN_RECORDS = 4     # means over an hour (wind, sun, visibility, cloud) need 4 of its 6 records

# database column (KNMI name) <- key in the station dicts of observations.py
COLUMNS = [('ta', 'temp'), ('tn', 'tmin'), ('tx', 'tmax'), ('td', 'dew'), ('rh', 'humidity'), ('pp', 'pressure'),
           ('ff', 'wind_ms'), ('fx', 'gust_ms'), ('dd', 'wind_dir'), ('vv', 'visibility_m'), ('ww', 'ww'),
           ('n', 'cloud_okta'), ('qg', 'sun_wm2'), ('ss', 'sun_min'), ('rg', 'rain_mmh'), ('dr', 'rain_s')]
COLS = [c for c, _ in COLUMNS]
# the hourly values per station in the JSON, in this order ('desc' stays out: the app takes the sky from sun and cloud)
HOURLY_FIELDS = ['temp', 'tmin', 'tmax', 'wind_ms', 'gust_ms', 'wind_dir', 'visibility_m', 'sun_wm2', 'cloud_okta']

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS station (id TEXT PRIMARY KEY, name TEXT NOT NULL, lat REAL NOT NULL, lon REAL NOT NULL);
CREATE TABLE IF NOT EXISTS obs_file (time INTEGER PRIMARY KEY, filename TEXT NOT NULL, stations INTEGER NOT NULL,
                                     loaded TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS obs (time INTEGER NOT NULL, station TEXT NOT NULL, {', '.join(c + ' REAL' for c in COLS)},
                                PRIMARY KEY (time, station)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS radar_hour (hour INTEGER NOT NULL, station TEXT NOT NULL, mm REAL, images INTEGER NOT NULL,
                                       PRIMARY KEY (hour, station)) WITHOUT ROWID;
"""


def epoch(t: dt.datetime) -> int:
    return int(t.timestamp())


def from_epoch(s: int) -> dt.datetime:
    return dt.datetime.fromtimestamp(s, UTC)


def floor_hour(t: dt.datetime) -> dt.datetime:
    return t.astimezone(UTC).replace(minute=0, second=0, microsecond=0)


def past_hours(now: dt.datetime) -> list[dt.datetime]:
    """Starts of the PAST_HOURS whole hours before the current one, oldest first."""
    h0 = floor_hour(now)
    return [h0 - HOUR * k for k in range(PAST_HOURS, 0, -1)]


_STAMP = re.compile(r'(\d{12})\.\w+$')


def time_in_name(filename: str) -> dt.datetime | None:
    """'KMDS__OPER_P___10M_OBS_L2_202612031140.nc', 'RAD_NL25_RAC_RT_202612031145.h5' -> 2026-12-03 11:40 / 11:45 UTC
    (the end of the measuring interval)."""
    m = _STAMP.search(filename)
    return dt.datetime.strptime(m.group(1), '%Y%m%d%H%M').replace(tzinfo=UTC) if m else None


def name_at(example: str, t: dt.datetime) -> str:
    """The file name of the same dataset for time t, from any file name of it."""
    return _STAMP.sub(t.strftime('%Y%m%d%H%M') + example[example.rindex('.'):], example)


# ---------------------------------------------------------------- hourly values from 10-minute records
def _mean(xs: list[float]) -> float | None:
    return sum(xs) / len(xs) if len(xs) >= HOUR_MIN_RECORDS else None


def _r(v: float | None, nd: int = 1):
    return None if v is None else (round(v, nd) if nd else int(round(v)))


def hour_values(at: dict | None, recs: list[dict]) -> dict:
    """One station, one hour. at: the record ending at the hour's start; recs: the records ending in the hour."""
    def vals(col):
        return [r[col] for r in recs if r.get(col) is not None]
    tn, tx = vals('tn') or vals('ta'), vals('tx') or vals('ta')
    ff = vals('ff')
    pairs = [(r['ff'], r['dd']) for r in recs if r.get('ff') is not None and r.get('dd') is not None]
    wind_dir = None
    if len(pairs) >= HOUR_MIN_RECORDS:
        w = [f if any(f for f, _ in pairs) else 1.0 for f, _ in pairs]   # weighted by speed, unless all calm
        sx = sum(wi * math.sin(math.radians(d)) for wi, (_, d) in zip(w, pairs))
        sy = sum(wi * math.cos(math.radians(d)) for wi, (_, d) in zip(w, pairs))
        wind_dir = math.degrees(math.atan2(sx, sy)) % 360 if sx or sy else None
    vv = sorted(vals('vv'))
    n = sorted(int(x) for x in vals('n'))
    okta = n[len(n) // 2] if len(n) >= HOUR_MIN_RECORDS else None     # median: 9 (sky hidden by fog) when most are
    codes = [int(x) for x in vals('ww') if ww_text(x)]
    return {
        'temp': _r(at.get('ta')) if at else None,
        'tmin': _r(min(tn)) if tn else None,
        'tmax': _r(max(tx)) if tx else None,
        'wind_ms': _r(_mean(ff)),
        'gust_ms': _r(max(vals('fx'))) if vals('fx') else None,
        'wind_dir': _r(wind_dir, 0),
        'visibility_m': _r(vv[len(vv) // 2], 0) if len(vv) >= HOUR_MIN_RECORDS else None,  # fog most of the hour
        'sun_wm2': _r(_mean(vals('qg')), 0),
        'cloud_okta': okta,
        # the most significant weather of the hour (the codes of WMO table 4680 rise with it), else the cloud cover
        'desc': ww_text(max(codes)) if codes else cloud_text(okta),
    }


def hourly_table(recent: dict[dt.datetime, dict[str, dict]]) -> dict[str, dict[dt.datetime, dict]]:
    """station id -> hour start -> hour_values, for every hour that has a record."""
    hours = {floor_hour(t - TEN) for t in recent} | {floor_hour(t) for t in recent}
    out: dict[str, dict[dt.datetime, dict]] = {}
    for h in hours:
        at = recent.get(h, {})
        ins = [recent.get(h + TEN * k, {}) for k in range(1, 7)]
        for sid in set(at) | {s for r in ins for s in r}:
            v = hour_values(at.get(sid), [r[sid] for r in ins if sid in r])
            if any(x is not None for x in v.values()):
                out.setdefault(sid, {})[h] = v
    return out


# ---------------------------------------------------------------- stations
class ObsHistory:
    """The 10-minute records of the land stations: all of them in SQLite, the last RECENT in memory with their hourly
    values. Written by the ingest threads, read by the API: a new hourly table is swapped in whole."""

    def __init__(self, path: str):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.path = path
        self.lock = threading.Lock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript(SCHEMA)
        self.stations: dict[str, dict] = {}
        self.recent: dict[dt.datetime, dict[str, dict]] = {}
        self.loaded: set[dt.datetime] = set()
        self.hourly: dict[str, dict[dt.datetime, dict]] = {}
        self._load()

    def _load(self) -> None:
        for sid, name, lat, lon in self.db.execute('SELECT id, name, lat, lon FROM station'):
            self.stations[sid] = {'id': sid, 'name': name, 'lat': lat, 'lon': lon}
        last = self.db.execute('SELECT max(time) FROM obs_file').fetchone()[0]
        if last is None:
            return
        since = epoch(from_epoch(last) - max(RECENT, RADAR_KEEP))
        # a file kept with (almost) no stations does not count as in: fetching it again fills the gap (3 December 2026)
        self.loaded = {from_epoch(t) for (t,) in self.db.execute('SELECT time FROM obs_file WHERE time >= ? AND stations > 0', (since,))}
        since = epoch(from_epoch(last) - RECENT)
        for row in self.db.execute(f'SELECT time, station, {", ".join(COLS)} FROM obs WHERE time >= ?', (since,)):
            self.recent.setdefault(from_epoch(row[0]), {})[row[1]] = dict(zip(COLS, row[2:]))
        self.hourly = hourly_table(self.recent)
        log.info('metingen: %d stations, %d tijden in het geheugen, laatste %s', len(self.stations), len(self.recent),
                 from_epoch(last).isoformat())

    def has(self, t: dt.datetime) -> bool:
        return t in self.loaded

    def add(self, obs: Observations) -> None:
        t = obs.time
        recs = {}
        for s in obs.stations:
            rec = {col: s.get(key) for col, key in COLUMNS}
            if any(v is not None for v in rec.values()):
                recs[s['id']] = rec
        with self.lock:
            with self.db:
                self.db.executemany('INSERT OR REPLACE INTO station VALUES (?, ?, ?, ?)',
                                    [(s['id'], s['name'], s['lat'], s['lon']) for s in obs.stations if s['id'] in recs])
                self.db.executemany(f'INSERT OR REPLACE INTO obs VALUES (?, ?, {", ".join("?" * len(COLS))})',
                                    [(epoch(t), sid, *(r[c] for c in COLS)) for sid, r in recs.items()])
                self.db.execute('INSERT OR REPLACE INTO obs_file VALUES (?, ?, ?, ?)',
                                (epoch(t), obs.filename, len(recs), dt.datetime.now(UTC).isoformat(timespec='seconds')))
            stations = dict(self.stations)  # swapped in whole: near() may be reading the old one
            for s in obs.stations:
                if s['id'] in recs:
                    stations[s['id']] = {'id': s['id'], 'name': s['name'], 'lat': s['lat'], 'lon': s['lon']}
            self.stations = stations
            self.loaded.add(t)
            self.recent[t] = recs
            newest = max(self.recent)
            for old in [x for x in self.recent if x < newest - RECENT]:
                del self.recent[old]
            self.hourly = hourly_table(self.recent)

    def near(self, lat: float, lon: float, max_km: float, hours: list[dt.datetime]) -> list[dict]:
        """Stations within max_km that measured something in these hours, nearest first, each with one list per
        field (HOURLY_FIELDS), aligned with `hours`."""
        table, stations, out = self.hourly, self.stations, []
        for sid, s in stations.items():
            per = table.get(sid)
            if not per or not any(h in per for h in hours):
                continue
            d = haversine_km(lat, lon, s['lat'], s['lon'])
            if d > max_km:
                continue
            row = {'id': sid, 'name': s['name'], 'lat': s['lat'], 'lon': s['lon'], 'dist_km': round(d, 1)}
            for f in HOURLY_FIELDS:
                row[f] = [per[h][f] if h in per else None for h in hours]
            out.append(row)
        return sorted(out, key=lambda r: r['dist_km'])

    def put_radar_hour(self, hour: dt.datetime, values: list[tuple[str, float | None, int]]) -> None:
        with self.lock, self.db:
            self.db.executemany('INSERT OR REPLACE INTO radar_hour VALUES (?, ?, ?, ?)',
                                [(epoch(hour), sid, mm, n) for sid, mm, n in values])


# ---------------------------------------------------------------- radar
@dataclass
class RadarHour:
    sum: np.ndarray      # uint16, hundredths of a mm over the images added
    count: np.ndarray    # uint8 per pixel: images that had a value there
    slots: int           # bit k: the image ending at h + 5 (k + 1) minutes is in

    @property
    def images(self) -> int:
        return bin(self.slots).count('1')


def radar_hour_of(end: dt.datetime) -> tuple[dt.datetime, int]:
    """(hour start, slot 0..11) of the image whose 5 minutes end at `end`."""
    h = floor_hour(end - FIVE)
    return h, int((end - h) / FIVE) - 1


class RadarHours:
    """The measured radar summed per hour on the whole grid, the last RADAR_KEEP; one .npz per hour on disk, so a
    restart keeps them. The grid comes from the images themselves: the first one read after a start, also when that
    image was already in."""

    def __init__(self, folder: str):
        self.folder = folder
        os.makedirs(folder, exist_ok=True)
        self.lock, self.save_lock = threading.Lock(), threading.Lock()
        self.hours: dict[dt.datetime, RadarHour] = {}
        self.grid: Grid | None = None
        for path in sorted(glob.glob(os.path.join(folder, '*.npz'))):
            try:
                h = dt.datetime.strptime(os.path.basename(path)[:10], '%Y%m%d%H').replace(tzinfo=UTC)
                with np.load(path) as z:
                    self.hours[h] = RadarHour(z['sum'], z['count'], int(z['slots']))
            except Exception as e:  # noqa: BLE001 - a broken file costs one hour, not the server
                log.warning('radar-uur %s overgeslagen: %s', path, e)
        self._prune()

    def has(self, end: dt.datetime) -> bool:
        h, k = radar_hour_of(end)
        hr = self.hours.get(h)
        return bool(hr and hr.slots >> k & 1)

    def add(self, img: RadarImage) -> tuple[dt.datetime, int] | None:
        """Add one image to its hour: (hour start, images in that hour now), or None when it was already in."""
        h, k = radar_hour_of(img.end)
        with self.lock:
            self.grid = img.grid  # also from an image that is already in: after a restart that is the first one read
            hr = self.hours.get(h)
            if hr is not None and (hr.slots >> k & 1 or hr.sum.shape != img.centi_mm.shape):
                if hr.slots >> k & 1:
                    return None
                hr = None  # another grid: start the hour again
            if hr is None:
                hr = self.hours[h] = RadarHour(np.zeros(img.centi_mm.shape, np.uint16), np.zeros(img.centi_mm.shape, np.uint8), 0)
            hr.sum += img.centi_mm               # at most 12 x MAX_CENTI_MM = 60000: fits
            hr.count += ~img.bad
            hr.slots |= 1 << k
            images = hr.images
            self._prune()
        self._save(h)
        return h, images

    def _prune(self) -> None:
        if not self.hours:
            return
        newest = max(self.hours)
        for h in [x for x in self.hours if x <= newest - RADAR_KEEP]:
            del self.hours[h]
            try:
                os.remove(self._path(h))
            except OSError:
                pass

    def _path(self, h: dt.datetime) -> str:
        return os.path.join(self.folder, h.strftime('%Y%m%d%H') + '.npz')

    def _save(self, h: dt.datetime) -> None:
        with self.save_lock:  # the later of two saves also copies the later state
            with self.lock:
                hr = self.hours.get(h)
                if hr is None:
                    return
                s, c, slots = hr.sum.copy(), hr.count.copy(), hr.slots
            tmp = self._path(h) + '.part'
            with open(tmp, 'wb') as f:
                np.savez_compressed(f, sum=s, count=c, slots=np.array(slots))
            os.replace(tmp, self._path(h))

    def _value(self, hr: RadarHour | None, row: int, col: int) -> tuple[float | None, int]:
        if hr is None or hr.images < RADAR_MIN_IMAGES:
            return None, hr.images if hr else 0
        n = int(hr.count[row, col])
        if n < RADAR_MIN_IMAGES:
            return None, n
        return round(int(hr.sum[row, col]) / 100 * 12 / n, 2), n

    def point(self, lat: float, lon: float, hours: list[dt.datetime]) -> list[float | None] | None:
        """mm per hour at a point, aligned with `hours`; None per hour without enough images, None in all outside
        the grid (or before the first image after a start)."""
        with self.lock:
            rc = self.grid.cell(lat, lon) if self.grid else None
            if rc is None:
                return None
            return [self._value(self.hours.get(h), *rc)[0] for h in hours]

    def at(self, hour: dt.datetime, places: list[dict]) -> list[tuple[str, float | None, int]]:
        """(id, mm, images) for each place with an id, lat and lon on the grid."""
        with self.lock:
            hr, out = self.hours.get(hour), []
            if self.grid is None or hr is None:
                return out
            for p in places:
                rc = self.grid.cell(p['lat'], p['lon'])
                if rc is not None:
                    out.append((p['id'], *self._value(hr, *rc)))
            return out


# ---------------------------------------------------------------- both
class History:
    """What ingest.py hands every file to, besides the store of the newest file."""

    def __init__(self, data_dir: str):
        self.obs = ObsHistory(os.path.join(data_dir, 'metingen.sqlite'))
        self.radar = RadarHours(os.path.join(data_dir, 'radar-uur'))
        self.rainmap = RainMap(os.path.join(data_dir, 'regenkaart'))   # the last two hours of images, for the map

    def has(self, kind: str, t: dt.datetime) -> bool:
        if kind == 'observations':
            return self.obs.has(t)
        if kind == 'radar_obs':   # an image of the last two hours counts only when the map has it too
            return self.radar.has(t) and not self.rainmap.misses(t, dt.datetime.now(dt.timezone.utc))
        return False

    def add(self, kind: str, value) -> None:
        if kind == 'observations':
            self.obs.add(value)
        elif kind == 'radar_obs':
            self.rainmap.add(value)
            added = self.radar.add(value)
            if added and added[1] >= RADAR_MIN_IMAGES:  # the hour on each station, for checking forecasts later
                self.obs.put_radar_hour(added[0], self.radar.at(added[0], list(self.obs.stations.values())))

    def coverage(self, now: dt.datetime) -> dict:
        """For /health: of the past hours, how many have a radar sum and how many 10-minute files are in."""
        hours = past_hours(now)
        loaded = list(self.obs.loaded)
        return {'hours': len(hours),
                'radar_hours': sum(1 for h in hours if (hr := self.radar.hours.get(h)) and hr.images >= RADAR_MIN_IMAGES),
                'observation_files': sum(1 for t in loaded if hours[0] < t <= hours[-1] + HOUR),
                'observation_files_expected': len(hours) * 6,
                'database_mb': round(os.path.getsize(self.obs.path) / 1e6, 1)}

    def past(self, lat: float, lon: float, max_km: float, now: dt.datetime) -> dict:
        hours = past_hours(now)
        return {'hours': hours, 'radar': self.radar.point(lat, lon, hours), 'stations': self.obs.near(lat, lon, max_km, hours)}
