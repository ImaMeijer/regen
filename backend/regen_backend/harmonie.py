"""HARMONIE-AROME Cy43 of the KNMI, processed on the server (fase 2, steps 2 and 3).

- harmonie_arome_cy43_p1 (deterministic): one .tar per hourly run (±1 GB), 61 GRIB1 files, one per step 0..60 h.
- harmonie_arome_cy43_p2a (ensemble): one .tar per hour (±2,25 GB) with the control (member 000) and 5 perturbed
  members of that run, 61 steps each; the newest 6 files together give 30 perturbed members (a lagged ensemble).

Both are on a regular lat-lon grid of 390 x 390 points (49-56 N, 0-11,3 E, 0,029 x 0,018 degrees, about 2 km).
The server keeps only the box around the Netherlands (NL_BOX) and only what the app shows, per run as one float32
array (field, step, row, col) on disk (`RunStore`); the API reads the point it needs from it.

Values follow Open-Meteo, so the app reads them the way it read Open-Meteo: instant fields at their hour; precipitation,
rain, snowfall (cm, 0,7 cm per mm water) and shortwave radiation (mean W/m2) over the hour BEFORE their time; gusts the
highest of the hour before; wind in km/h; cloud in %. The apparent temperature is the one of the station readings
(observations.feels_like: wind chill below 10 degC, heat index from 27 degC)."""
from __future__ import annotations

import datetime as dt
import glob
import json
import logging
import os
import re
import tarfile
import threading
import time
from dataclasses import dataclass

import numpy as np

from .grib1 import Grid, messages

log = logging.getLogger('regen.harmonie')
UTC = dt.timezone.utc
HOUR = dt.timedelta(hours=1)
NL_BOX = (50.4, 54.0, 2.6, 7.8)   # lat min, lat max, lon min, lon max: the Netherlands with a margin

# GRIB1 keys (parameter, level type, level, time range indicator) in code table 253
T2, RH2, U10, V10 = (11, 105, 2, 0), (52, 105, 2, 0), (33, 105, 10, 0), (34, 105, 10, 0)
GU10, GV10 = (162, 105, 10, 2), (163, 105, 10, 2)                    # gust components, max of the hour before
TCC, LCC, MCC, HCC = (71, 105, 0, 0), (73, 105, 0, 0), (74, 105, 0, 0), (75, 105, 0, 0)  # fractions 0..1
VIS = (20, 105, 0, 0)                                                # m
PACC, RAIN, SNOW, GRAUPEL = (61, 105, 0, 4), (181, 105, 0, 4), (184, 105, 0, 4), (201, 105, 0, 4)  # kg/m2 since start
RAD = (117, 105, 0, 4)                                               # global radiation, J/m2 since start
PMSL = (1, 103, 0, 0)                                                # pressure at mean sea level, Pa

DET_KEYS = [T2, RH2, U10, V10, GU10, GV10, TCC, LCC, MCC, HCC, VIS, PACC, RAIN, SNOW, GRAUPEL, RAD, PMSL]
EPS_KEYS = [T2, U10, V10, TCC, RAIN, SNOW, GRAUPEL]

DET_FIELDS = ['temperature_2m', 'apparent_temperature', 'relative_humidity_2m', 'precipitation', 'rain', 'snowfall',
              'wind_speed_10m', 'wind_direction_10m', 'wind_gusts_10m', 'cloud_cover', 'cloud_cover_low',
              'cloud_cover_mid', 'cloud_cover_high', 'shortwave_radiation', 'visibility']
EPS_FIELDS = ['precipitation', 'temperature_2m', 'wind_speed_10m', 'cloud_cover']   # ENS_VARS of the app
# Fields for the map only (10 December 2026: the pressure, for the isobars). They are kept beside the run, in
# <name>.extra.npy, and NOT in DET_FIELDS: the point series takes an hour only from runs with the same `fields`
# (_run_for), so a new name in that list would leave out every run from before it for a day.
DET_EXTRA = ['pressure_msl']                                         # hPa
# precipitation in tenths of a mm, as Open-Meteo's forecast API: the app's thresholds (0,1 mm for a rain hour) were set on
# those values, and HARMONIE's traces of 0,01-0,02 mm (drizzle in fog) would otherwise draw as tiny bars (v48). The
# ensembles stay in hundredths, as Open-Meteo's ensemble API gives them (EPS_DECIMALS, ecmwf.py)
DECIMALS = {'temperature_2m': 1, 'apparent_temperature': 1, 'relative_humidity_2m': 0, 'precipitation': 1, 'rain': 1,
            'snowfall': 1, 'wind_speed_10m': 1, 'wind_direction_10m': 0, 'wind_gusts_10m': 1, 'cloud_cover': 0,
            'cloud_cover_low': 0, 'cloud_cover_mid': 0, 'cloud_cover_high': 0, 'shortwave_radiation': 0, 'visibility': 0}
EPS_DECIMALS = {**DECIMALS, 'precipitation': 2}   # the ensemble in hundredths, as Open-Meteo's ensemble API (v49)
MODEL_ID = 'knmi_harmonie_arome_netherlands'   # the suffix the app's parseForecast already reads


@dataclass(frozen=True)
class Crop:
    j0: int
    j1: int
    i0: int
    i1: int
    lat0: float
    lon0: float
    dlat: float
    dlon: float

    @property
    def shape(self) -> tuple[int, int]:
        return self.j1 - self.j0, self.i1 - self.i0

    def cell(self, lat: float, lon: float) -> tuple[int, int] | None:
        j, i = round((lat - self.lat0) / self.dlat), round((lon - self.lon0) / self.dlon)
        ny, nx = self.shape
        return (j, i) if 0 <= j < ny and 0 <= i < nx else None

    def to_json(self) -> dict:
        return {'j0': self.j0, 'j1': self.j1, 'i0': self.i0, 'i1': self.i1, 'lat0': self.lat0, 'lon0': self.lon0,
                'dlat': self.dlat, 'dlon': self.dlon}


def crop_for(grid: Grid, box=NL_BOX) -> Crop:
    if grid.dj <= 0 or grid.di <= 0:
        raise ValueError('HARMONIE: rows are expected to go north and columns east')
    j0 = max(0, int(np.floor((box[0] - grid.la1) / grid.dj)))
    j1 = min(grid.nj, int(np.ceil((box[1] - grid.la1) / grid.dj)) + 1)
    i0 = max(0, int(np.floor((box[2] - grid.lo1) / grid.di)))
    i1 = min(grid.ni, int(np.ceil((box[3] - grid.lo1) / grid.di)) + 1)
    return Crop(j0, j1, i0, i1, round(grid.lat(j0), 6), round(grid.lon(i0), 6), grid.dj, grid.di)


# HA43_N20_202612031300_00400_GB (deterministic), harm43_v1_ned_uwcw_meteo_006_202612031300_00400_GB (member 006)
_NAME = re.compile(r'(?:_(\d{3}))?_(\d{12})_(\d{3})00_GB$')


def parse_name(name: str) -> tuple[int | None, dt.datetime, int] | None:
    """(member or None, run time, step in hours) of a GRIB file in a HARMONIE tar."""
    m = _NAME.search(name)
    if not m:
        return None
    member = int(m.group(1)) if m.group(1) else None
    return member, dt.datetime.strptime(m.group(2), '%Y%m%d%H%M').replace(tzinfo=UTC), int(m.group(3))


def read_tar(fileobj, keys: list, ensemble: bool) -> tuple[dt.datetime, Crop, dict]:
    """Stream a HARMONIE tar (no seeking, so straight from the download): {member: {key: {step: cropped array}}},
    member None for the deterministic run."""
    run, crop, out = None, None, {}
    want = set(keys)
    with tarfile.open(fileobj=fileobj, mode='r|') as tf:
        for ti in tf:
            if not ti.isfile():
                continue
            parsed = parse_name(ti.name)
            if not parsed:
                continue
            member, r, step = parsed
            if (member is not None) != ensemble:
                continue
            if run is None:
                run = r
            elif r != run:
                raise ValueError(f'HARMONIE: two runs in one tar ({run} and {r})')
            data = tf.extractfile(ti).read()
            for msg in messages(data):
                if msg.key not in want:
                    continue
                if crop is None:
                    crop = crop_for(msg.grid)
                # a copy: a slice would keep the whole 390 x 390 grid of every field alive (4 times the memory;
                # on 3 December that made an ensemble file need 2 GB and the worker was killed)
                v = msg.values()[crop.j0:crop.j1, crop.i0:crop.i1].copy()
                out.setdefault(member, {}).setdefault(msg.key, {})[step] = v
    if run is None or crop is None:
        raise ValueError('HARMONIE: geen bruikbare velden in het bestand')
    return run, crop, out


def _stack(per_step: dict, steps: int, shape) -> np.ndarray:
    a = np.full((steps, *shape), np.nan, np.float32)
    for s, v in per_step.items():
        if 0 <= s < steps:
            a[s] = v
    return a


def _hourly(acc: np.ndarray) -> np.ndarray:
    """Amount in the hour before each step from an amount since the start; NaN at step 0."""
    out = np.full_like(acc, np.nan)
    out[1:] = np.clip(acc[1:] - acc[:-1], 0, None)
    return out


def feels_like_arr(t: np.ndarray, wind_ms: np.ndarray, rh: np.ndarray) -> np.ndarray:
    """observations.feels_like for arrays: JAG/TI wind chill at or below 10 degC with at least 4,8 km/h, Rothfusz heat
    index from 27 degC at 40 % humidity or more, else the air temperature."""
    v = wind_ms * 3.6
    out = t.astype(np.float32).copy()
    with np.errstate(invalid='ignore'):
        chill = (t <= 10) & (v >= 4.8)
        vv = np.where(chill, v, 1.0) ** 0.16
        out = np.where(chill, 13.12 + 0.6215 * t - 11.37 * vv + 0.3965 * t * vv, out)
        hot = (t >= 27) & (rh >= 40)
        f = t * 9 / 5 + 32
        hi = (-42.379 + 2.04901523 * f + 10.14333127 * rh - 0.22475541 * f * rh - 6.83783e-3 * f * f
              - 5.481717e-2 * rh * rh + 1.22874e-3 * f * f * rh + 8.5282e-4 * f * rh * rh - 1.99e-6 * f * f * rh * rh)
        out = np.where(hot, (hi - 32) * 5 / 9, out)
    return out.astype(np.float32)


def _wind(u: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Speed in km/h and the direction the wind comes FROM, in degrees."""
    return np.hypot(u, v) * 3.6, (np.degrees(np.arctan2(-u, -v)) % 360).astype(np.float32)


def derive(raw: dict, steps: int, shape, fields: list) -> np.ndarray:
    """Raw GRIB fields of one run or member -> (len(fields), steps, ny, nx) float32 in the units of Open-Meteo."""
    g = {k: _stack(per, steps, shape) for k, per in raw.items()}
    nan = np.full((steps, *shape), np.nan, np.float32)
    get = lambda k: g.get(k, nan)  # noqa: E731
    t = get(T2) - 273.15
    speed, direction = _wind(get(U10), get(V10))
    rh = np.clip(get(RH2) * 100, 0, 100)
    zero = np.zeros((steps, *shape), np.float32)
    rain_acc = g.get(RAIN, zero) + g.get(GRAUPEL, zero)
    snow_acc = g.get(SNOW, zero)
    precip_acc = g[PACC] if PACC in g else rain_acc + snow_acc
    have = {
        'temperature_2m': t,
        'apparent_temperature': feels_like_arr(t, speed / 3.6, rh) if RH2 in g else t,
        'relative_humidity_2m': rh,
        'precipitation': _hourly(precip_acc),
        'rain': _hourly(rain_acc),
        'snowfall': _hourly(snow_acc) * 0.7,
        'wind_speed_10m': speed,
        'wind_direction_10m': direction,
        'wind_gusts_10m': np.hypot(get(GU10), get(GV10)) * 3.6,
        'cloud_cover': get(TCC) * 100, 'cloud_cover_low': get(LCC) * 100,
        'cloud_cover_mid': get(MCC) * 100, 'cloud_cover_high': get(HCC) * 100,
        'shortwave_radiation': _hourly(get(RAD)) / 3600,
        'visibility': get(VIS),
    }
    return np.stack([have[f].astype(np.float32) for f in fields])


# ---------------------------------------------------------------- runs on disk
class RunStore:
    """One run (or one ensemble file) per pair of files: <name>.npy with the array and <name>.json with what it is
    (written last, so a run counts only when both are there). A run may have <name>.extra.npy beside it, with the
    fields its json names under `extra`. Runs older than `keep` go."""

    def __init__(self, folder: str, keep: dt.timedelta):
        self.folder, self.keep = folder, keep
        os.makedirs(folder, exist_ok=True)
        self._lock = threading.Lock()
        self._index: list[dict] = []
        self._scanned = 0.0

    def save(self, name: str, arr: np.ndarray, meta: dict, extra: np.ndarray | None = None) -> None:
        base = os.path.join(self.folder, name)
        np.save(base + '.part.npy', arr)
        os.replace(base + '.part.npy', base + '.npy')
        if extra is not None:
            np.save(base + '.extra.part.npy', extra)
            os.replace(base + '.extra.part.npy', base + '.extra.npy')
        with open(base + '.json.part', 'w', encoding='utf-8') as f:
            json.dump(meta, f)
        os.replace(base + '.json.part', base + '.json')
        self._scanned = 0.0
        self.prune(max(dt.datetime.fromisoformat(m['run']) for m in self.index(force=True)))

    def prune(self, newest: dt.datetime) -> None:
        for m in self.index(force=True):
            if dt.datetime.fromisoformat(m['run']) < newest - self.keep:
                for ext in ('.json', '.npy', '.extra.npy'):
                    try:
                        os.remove(os.path.join(self.folder, m['name'] + ext))
                    except OSError:
                        pass
        self._scanned = 0.0

    def index(self, force: bool = False) -> list[dict]:
        """Metadata of every complete run, newest first; rescanned at most every 20 seconds."""
        with self._lock:
            if force or time.monotonic() - self._scanned > 20:
                out = []
                for path in glob.glob(os.path.join(self.folder, '*.json')):
                    try:
                        with open(path, encoding='utf-8') as f:
                            m = json.load(f)
                        if os.path.exists(path[:-5] + '.npy'):
                            m['name'] = os.path.basename(path)[:-5]
                            out.append(m)
                    except (OSError, ValueError):
                        continue
                self._index = sorted(out, key=lambda m: (m['run'], m['name']), reverse=True)
                self._scanned = time.monotonic()
            return list(self._index)

    def array(self, name: str) -> np.ndarray:
        return np.load(os.path.join(self.folder, name + '.npy'), mmap_mode='r')

    def extra_array(self, name: str) -> np.ndarray:
        return np.load(os.path.join(self.folder, name + '.extra.npy'), mmap_mode='r')

    def has(self, name: str) -> bool:
        return any(m['name'] == name for m in self.index(force=True))


def run_name(run: dt.datetime) -> str:
    return run.strftime('%Y%m%d%H')


def process_deterministic(fileobj, store: RunStore, filename: str = '') -> dict:
    run, crop, raw = read_tar(fileobj, DET_KEYS, ensemble=False)
    per = raw[None]
    steps = 1 + max(s for k in per.values() for s in k)
    arr = derive(per, steps, crop.shape, DET_FIELDS)
    meta = {'run': run.isoformat(), 'steps': steps, 'fields': DET_FIELDS, 'crop': crop.to_json(), 'file': filename,
            'processed': dt.datetime.now(UTC).isoformat(timespec='seconds')}
    extra = None
    if PMSL in per:   # (field, step, row, col), as the run itself
        extra = np.stack([_stack(per[PMSL], steps, crop.shape) / 100]).astype(np.float32)
        meta['extra'] = DET_EXTRA
    store.save(run_name(run), arr, meta, extra)
    return meta


def process_ensemble(fileobj, store: RunStore, filename: str = '') -> dict:
    run, crop, raw = read_tar(fileobj, EPS_KEYS, ensemble=True)
    members = sorted(raw)
    steps = 1 + max(s for per in raw.values() for k in per.values() for s in k)
    arr = np.stack([derive(raw[m], steps, crop.shape, EPS_FIELDS) for m in members])  # (member, field, step, y, x)
    meta = {'run': run.isoformat(), 'steps': steps, 'fields': EPS_FIELDS, 'members': members, 'crop': crop.to_json(),
            'file': filename, 'processed': dt.datetime.now(UTC).isoformat(timespec='seconds')}
    store.save(run_name(run), arr.astype(np.float16), meta)
    return meta


# ---------------------------------------------------------------- point series for the API
def _crop(meta: dict) -> Crop:
    c = meta['crop']
    return Crop(c['j0'], c['j1'], c['i0'], c['i1'], c['lat0'], c['lon0'], c['dlat'], c['dlon'])


def iso_hour(t: dt.datetime) -> str:
    return t.astimezone(UTC).strftime('%Y-%m-%dT%H:%MZ')


def _clean(v: float, nd: int):
    return None if v is None or not np.isfinite(v) else (round(float(v), nd) if nd else int(round(float(v))))


def _run_for(runs: list[dict], t: dt.datetime, newest: dict) -> tuple[dict, int] | None:
    """(run, step) for hour t: the newest run that started before it (step 1 or more: step 0 is never used) and has
    the fields and the box of the newest run. The point series and the wind field of the map share this choice, so
    the map and the Wind page give the same number at the same place and hour."""
    for m in runs:
        s = int((t - dt.datetime.fromisoformat(m['run'])) / HOUR)
        if 1 <= s < m['steps'] and m['fields'] == newest['fields'] and m['crop'] == newest['crop']:
            return m, s
    return None


def forecast_json(store: RunStore, lat: float, lon: float, now: dt.datetime, past_hours: int = 26) -> dict | None:
    """Open-Meteo-shaped hourly series at a point: from `past_hours` before the current hour up to the end of the
    newest run. Every hour comes from the newest run that started before it (step 1 or more), so the hours that have
    passed come from the runs of those hours and the rest from the newest run. None without runs or outside the box."""
    runs = store.index()
    if not runs:
        return None
    newest = runs[0]
    crop = _crop(newest)
    rc = crop.cell(lat, lon)
    if rc is None:
        return None
    start = now.astimezone(UTC).replace(minute=0, second=0, microsecond=0) - HOUR * past_hours
    end = dt.datetime.fromisoformat(newest['run']) + HOUR * (newest['steps'] - 1)
    fields = newest['fields']
    cols = {f: [] for f in fields}
    times, used = [], set()
    loaded = {}
    t = start
    while t <= end:
        row = None
        hit = _run_for(runs, t, newest)
        if hit:
            m, s = hit
            if m['name'] not in loaded:
                loaded[m['name']] = store.array(m['name'])
            row = np.asarray(loaded[m['name']][:, s, rc[0], rc[1]], dtype=np.float64)
            used.add(m['run'])
        times.append(iso_hour(t))
        for k, f in enumerate(fields):
            cols[f].append(None if row is None else _clean(row[k], DECIMALS.get(f, 2)))
        t += HOUR
    hourly = {'time': times}
    for f in fields:
        hourly[f'{f}_{MODEL_ID}'] = cols[f]
    return {'latitude': round(crop.lat0 + rc[0] * crop.dlat, 4), 'longitude': round(crop.lon0 + rc[1] * crop.dlon, 4),
            'model': 'KNMI HARMONIE-AROME Cy43 (harmonie_arome_cy43_p1 1.0)', 'run': iso_hour(dt.datetime.fromisoformat(newest['run'])),
            'runs_used': sorted(iso_hour(dt.datetime.fromisoformat(r)) for r in used), 'hourly': hourly}


# ---------------------------------------------------------------- the wind field for the map (windkaart)
WIND_BLOCK = 2        # 2 x 2 grid points become one: about 4 km, plenty for arrows that flow with the wind
WIND_SCALE = 0.25     # m/s per step of an int8: -31,75 .. 31,75 m/s per component, at most 0,125 m/s (0,45 km/h) off
WIND_MISSING = -128
WIND_MAGIC = b'RGW1'


def _block_mean(a: np.ndarray, ny: int, nx: int, b: int) -> tuple[np.ndarray, np.ndarray]:
    """(mean, number of values) per block of b x b grid points of a (ny * b, nx * b) array; NaN does not count."""
    blocks = a.reshape(ny, b, nx, b)
    ok = np.isfinite(blocks)
    n = ok.sum(axis=(1, 3))
    return np.where(ok, blocks, 0.0).sum(axis=(1, 3)) / np.maximum(n, 1), n


def windfield(store: RunStore, now: dt.datetime, have: str | None = None) -> tuple[str, bytes | None] | None:
    """The wind at 10 m over the whole box for the map, hour by hour from the current hour up to the end of the newest
    run: (key, bytes). The key names the newest run and the current hour; a caller that kept the bytes of key `have`
    gets (key, None) while nothing changed, without the field being made again. None without a run that reaches the
    current hour.

    Bytes: 'RGW1', the length of the header (uint32, little endian), the header as JSON (UTF-8), then per hour first
    u (to the east) and then v (to the north) as int8 in steps of `scale` m/s, each ny rows from south to north of nx
    values from west to east; -128 is missing. lat0 and lon0 are the middle of the first cell.

    Every hour comes from the run `forecast_json` takes for it (`_run_for`). A cell is the mean of WIND_BLOCK x
    WIND_BLOCK grid points of u and of v: the vector mean, so the direction is that of the mean flow."""
    runs = store.index()
    if not runs:
        return None
    newest = runs[0]
    fields = newest['fields']
    if 'wind_speed_10m' not in fields or 'wind_direction_10m' not in fields:
        return None
    ks, kd = fields.index('wind_speed_10m'), fields.index('wind_direction_10m')
    crop = _crop(newest)
    b = WIND_BLOCK
    ny, nx = crop.shape[0] // b, crop.shape[1] // b
    if ny < 2 or nx < 2:
        return None
    start = now.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    end = dt.datetime.fromisoformat(newest['run']) + HOUR * (newest['steps'] - 1)
    key = f"{newest['name']}-{newest.get('processed', '')}-{iso_hour(start)}"
    if start > end:
        return None
    if key == have:
        return key, None
    times, used, parts, loaded = [], set(), [], {}
    t = start
    while t <= end:
        hit = _run_for(runs, t, newest)
        if hit is None:
            if times:
                break            # a hole after the first hour: the map stops there
            t += HOUR
            continue
        m, s = hit
        if m['name'] not in loaded:
            loaded[m['name']] = store.array(m['name'])
        arr = loaded[m['name']]
        # copies of the part that is used (float64): never a view on the file that outlives this loop
        speed = np.array(arr[ks, s, :ny * b, :nx * b], dtype=np.float64) / 3.6
        rad = np.radians(np.array(arr[kd, s, :ny * b, :nx * b], dtype=np.float64))
        for comp in (-speed * np.sin(rad), -speed * np.cos(rad)):   # the direction is where the wind comes FROM
            mean, n = _block_mean(comp, ny, nx, b)
            q = np.clip(np.rint(mean / WIND_SCALE), -127, 127)
            parts.append(np.where(n > 0, q, WIND_MISSING).astype(np.int8).tobytes())
        times.append(iso_hour(t))
        used.add(m['run'])
        t += HOUR
    if not times:
        return None
    head = {
        'version': 1, 'model': 'KNMI HARMONIE-AROME Cy43 (harmonie_arome_cy43_p1 1.0)',
        'run': iso_hour(dt.datetime.fromisoformat(newest['run'])),
        'runs_used': sorted(iso_hour(dt.datetime.fromisoformat(r)) for r in used),
        'times': times, 'layers': ['u', 'v'], 'unit': 'm/s', 'scale': WIND_SCALE, 'missing': WIND_MISSING,
        'nx': nx, 'ny': ny,
        'lat0': round(crop.lat0 + (b - 1) / 2 * crop.dlat, 6), 'lon0': round(crop.lon0 + (b - 1) / 2 * crop.dlon, 6),
        'dlat': round(crop.dlat * b, 6), 'dlon': round(crop.dlon * b, 6),
        'attribution': 'Bron: KNMI (CC BY 4.0), HARMONIE-AROME, door de app bewerkt: Nederland uitgesneden, wind op '
                       '10 m gemiddeld over 4 km',
    }
    hb = json.dumps(head, separators=(',', ':')).encode()
    return key, WIND_MAGIC + len(hb).to_bytes(4, 'little') + hb + b''.join(parts)


# One number per cell and hour for the map, beside the wind. layer -> (where the field is: `extra` or `fields`, its
# name, grid points per cell, step of the int16, unit). The pressure is smooth: cells of 4 x 4 points (8 km) are plenty
# for isobars, and the mean takes out most of the ripple that the reduction to sea level leaves over hills. The
# precipitation is the amount in the hour BEFORE each time (mm, so also the mean mm/h of that hour), per 2 x 2 points
# (4 km): the map shows it after the two hours of the radar nowcast (rainmap.py).
MAP_LAYERS = {'pressure': ('extra', 'pressure_msl', 4, 0.05, 'hPa'), 'precipitation': ('fields', 'precipitation', 2, 0.02, 'mm')}
FIELD_MAGIC = b'RGF1'
FIELD_MISSING = -32768


def mapfield(store: RunStore, layer: str, now: dt.datetime, have: str | None = None,
             run: str | None = None) -> tuple[str, bytes | None] | None:
    """A field of the map (MAP_LAYERS) over the whole box, hour by hour from the current hour up to the end of the
    newest run: (key, bytes), or (key, None) while the caller's `have` still holds, as `windfield`.

    The field lies over the wind of the map, so it comes from the same runs: every hour from the run `windfield`
    takes for it (`_run_for`), or the hour is left out when that run does not have the field. Never from another
    run: isobars of one run over the wind of another do not belong together. `run` (as in the header of the wind,
    '2026-12-10T19:00Z') asks for the field as it was when that run was the newest: the map names the run of the
    wind it shows, so that a newer run on the server, or bytes kept somewhere on the way, cannot give it the lines of
    another run. None without a run, when the newest run (or the one asked for) does not have the field, or when
    the run asked for is not there.

    Bytes: 'RGF1', the length of the header (uint32, little endian), the header as JSON, then per hour ny rows from
    south to north of nx values from west to east as int16 (little endian) in steps of `scale`; -32768 is missing."""
    source, field, b, scale, unit = MAP_LAYERS[layer]
    runs = store.index()
    if run is not None:   # as the store was when this run was the newest
        runs = [m for m in runs if iso_hour(dt.datetime.fromisoformat(m['run'])) <= run]
        if not runs or iso_hour(dt.datetime.fromisoformat(runs[0]['run'])) != run:
            return None
    if not runs or field not in runs[0].get(source, ()):
        return None
    newest = runs[0]
    k = newest[source].index(field)
    crop = _crop(newest)
    ny, nx = crop.shape[0] // b, crop.shape[1] // b
    if ny < 2 or nx < 2:
        return None
    start = now.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    end = dt.datetime.fromisoformat(newest['run']) + HOUR * (newest['steps'] - 1)
    key = f"{layer}-{newest['name']}-{newest.get('processed', '')}-{iso_hour(start)}"
    if start > end:
        return None
    if key == have:
        return key, None
    times, used, parts, loaded = [], set(), [], {}
    t = start
    while t <= end:
        hit = _run_for(runs, t, newest)   # the run the wind takes for this hour
        if hit is None or hit[0].get(source) != newest[source]:   # that run does not have the field: no hour
            if times:
                break
            t += HOUR
            continue
        m, s = hit
        if m['name'] not in loaded:
            loaded[m['name']] = store.extra_array(m['name']) if source == 'extra' else store.array(m['name'])
        mean, n = _block_mean(np.array(loaded[m['name']][k, s, :ny * b, :nx * b], dtype=np.float64), ny, nx, b)
        q = np.clip(np.rint(mean / scale), -32767, 32767)
        parts.append(np.where(n > 0, q, FIELD_MISSING).astype('<i2').tobytes())
        times.append(iso_hour(t))
        used.add(m['run'])
        t += HOUR
    if not times:
        return None
    head = {
        'version': 1, 'layer': layer, 'model': 'KNMI HARMONIE-AROME Cy43 (harmonie_arome_cy43_p1 1.0)',
        'run': iso_hour(dt.datetime.fromisoformat(newest['run'])),
        'runs_used': sorted(iso_hour(dt.datetime.fromisoformat(r)) for r in used),
        'times': times, 'unit': unit, 'scale': scale, 'missing': FIELD_MISSING, 'dtype': 'int16',
        'nx': nx, 'ny': ny,
        'lat0': round(crop.lat0 + (b - 1) / 2 * crop.dlat, 6), 'lon0': round(crop.lon0 + (b - 1) / 2 * crop.dlon, 6),
        'dlat': round(crop.dlat * b, 6), 'dlon': round(crop.dlon * b, 6),
        'attribution': f'Bron: KNMI (CC BY 4.0), HARMONIE-AROME, door de app bewerkt: Nederland uitgesneden, gemiddeld '
                       f'over {b * 2} km',
    }
    hb = json.dumps(head, separators=(',', ':')).encode()
    hb += b' ' * (-(8 + len(hb)) % 2)   # the numbers start at an even byte, so a browser can read them as int16 in place
    return key, FIELD_MAGIC + len(hb).to_bytes(4, 'little') + hb + b''.join(parts)


ENS_MIN_MEMBERS = 15   # the ensemble runs on as long as this many perturbed members have a value (v50)


def ensemble_json(store: RunStore, lat: float, lon: float, now: dt.datetime, files: int = 6,
                  measured_mm: dict | None = None, past_hours: int = 26, min_members: int = ENS_MIN_MEMBERS) -> dict | None:
    """Open-Meteo-shaped ensemble at a point: the control of the newest file as the plain field names and the perturbed
    members of the newest `files` files as _member01.. (the lagged ensemble). The hours run on as long as at least
    `min_members` perturbed members have a value (v50): the members of an older file stop earlier (5 per hourly file,
    so with 15 the set reaches 58 hours after the newest run instead of 55); after their end they are null. Hours
    that have passed get the measured radar for precipitation (`measured_mm`: hour END -> mm in the hour before), the
    same for every member: what fell is no longer uncertain."""
    runs = [m for m in store.index() if m.get('members')]
    if not runs:
        return None
    newest = runs[0]
    use = [m for m in runs if m['fields'] == newest['fields'] and m['crop'] == newest['crop']][:files]
    crop = _crop(newest)
    rc = crop.cell(lat, lon)
    if rc is None:
        return None
    fields = newest['fields']
    series = []   # (label, run, values (field, step))
    for k, m in enumerate(use):
        arr = store.array(m['name'])
        for mi, member in enumerate(m['members']):
            if member == 0 and k > 0:
                continue   # one control: the newest
            vals = np.asarray(arr[mi, :, :, rc[0], rc[1]], dtype=np.float64)
            series.append((member, dt.datetime.fromisoformat(m['run']), m['steps'], vals))
    series.sort(key=lambda x: (x[0] != 0, -x[1].timestamp(), x[0]))
    start = now.astimezone(UTC).replace(minute=0, second=0, microsecond=0) - HOUR * past_hours
    ends = sorted((r + HOUR * (steps - 1) for member, r, steps, _ in series if member != 0), reverse=True)
    if not ends:
        return None
    end = ends[min(min_members, len(ends)) - 1]   # where only min_members perturbed members are left
    times = []
    t = start
    while t <= end:
        times.append(t)
        t += HOUR
    hourly = {'time': [iso_hour(t) for t in times]}
    measured_mm = measured_mm or {}
    for n, (member, r, steps, vals) in enumerate(series):
        suffix = '' if n == 0 else f'_member{n:02d}'
        for k, f in enumerate(fields):
            col = []
            for t in times:
                if f == 'precipitation' and t in measured_mm:
                    col.append(measured_mm[t])
                    continue
                s = int((t - r) / HOUR)
                col.append(_clean(vals[k, s], EPS_DECIMALS.get(f, 2)) if 1 <= s < steps else None)
            hourly[f + suffix] = col
    return {'latitude': round(crop.lat0 + rc[0] * crop.dlat, 4), 'longitude': round(crop.lon0 + rc[1] * crop.dlon, 4),
            'model': 'KNMI HARMONIE-AROME Cy43 EPS (harmonie_arome_cy43_p2a 1.0), lagged',
            'runs': [iso_hour(dt.datetime.fromisoformat(m['run'])) for m in use], 'members': len(series), 'hourly': hourly}
