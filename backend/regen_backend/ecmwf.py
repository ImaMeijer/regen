"""The ECMWF ensemble straight from ECMWF open data (fase 2, step 4), for days 3 to 7 of the app.

Source: https://data.ecmwf.int/forecasts/<date>/<HH>z/ifs/0p25/enfo/<date><HH>0000-<step>h-enfo-ef.grib2, with an
.index (one JSON line per GRIB message: param, member, byte offset and length). Licence CC BY 4.0 with the ECMWF terms
of use: "Bron: ECMWF". The files hold the whole world on 0,25 degree (1440 x 721) for 50 perturbed members; ECMWF keeps
the last 12 runs. Only the 9 fields the app reads are fetched, many byte ranges in one request (the server answers
with multipart/byteranges), about 225 MB per step instead of 4 GB. Decoding needs ecCodes (CCSDS packing).

Runs of 00 and 12 UTC go 15 days ahead; steps are 3-hourly up to 144 h and 6-hourly after. The app gets hourly
values in the shape of Open-Meteo: instant fields linearly in between, precipitation spread evenly over the hours of
its step, and the shortwave radiation as the same share of a clear sky in every hour of its step (the app reads the
sky from that share)."""
from __future__ import annotations

import datetime as dt
import functools
import http.client
import json
import logging
import math
import time
import urllib.error
import urllib.request

import numpy as np

from .harmonie import Crop, RunStore, iso_hour

log = logging.getLogger('regen.ecmwf')
UTC = dt.timezone.utc
HOUR = dt.timedelta(hours=1)
BASE = 'https://data.ecmwf.int/forecasts'
USER_AGENT = 'regen-backend/0.1 (+https://github.com/ImaMeijer/regen)'
STEPS = list(range(24, 145, 3)) + list(range(150, 181, 6))   # day 2 up to the end of day 7, from a 00 or 12 UTC run
PARAMS = ['2t', 'tp', 'tcc', 'lcc', 'mcc', 'hcc', 'ssrd', '10u', '10v']
BOX = (50.25, 54.0, 2.5, 7.75)   # lat min, lat max, lon min, lon max on the 0,25 degree grid
RANGES_PER_REQUEST = 120
MODEL_LABEL = 'ECMWF IFS ENS 0,25° (open data)'
ATTRIBUTION = 'Bron: ECMWF (CC BY 4.0), door de app bewerkt: Nederland uitgesneden, per uur op jouw plek'


def run_url(run: dt.datetime, step: int, ext: str) -> str:
    d, h = run.strftime('%Y%m%d'), run.strftime('%H')
    return f'{BASE}/{d}/{h}z/ifs/0p25/enfo/{d}{h}0000-{step}h-enfo-ef.{ext}'


def _get(url: str, headers: dict | None = None, timeout: float = 120) -> tuple[bytes, dict]:
    req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), dict(r.headers)


GET_WAIT = (5, 20, 60)   # seconds before the 2nd, 3rd and 4th try of one request


def get_patiently(url: str, headers: dict | None = None, timeout: float = 120, get=_get, sleep=time.sleep) -> tuple[bytes, dict]:
    """One request with a few more tries when the connection breaks or the server has a passing error (5xx). On 6 December
    2026 ECMWF closed the connection a few times in the middle of a run ("Remote end closed connection without
    response"): one dropped request out of ±470 cost the whole run of 25 minutes, four times, and then the run was given
    up. A 4xx (a file that is not there) is not tried again."""
    for k in range(len(GET_WAIT) + 1):
        try:
            return get(url, headers, timeout)
        except urllib.error.HTTPError as e:
            if e.code < 500 or k == len(GET_WAIT):
                raise
            why = f'HTTP {e.code}'
        except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
            if k == len(GET_WAIT):
                raise
            why = str(e) or type(e).__name__
        log.warning('ecmwf: %s mislukt (%s); opnieuw over %d s', url.rsplit('/', 1)[-1], why, GET_WAIT[k])
        sleep(GET_WAIT[k])
    raise AssertionError('unreachable')


def exists(url: str) -> bool:
    try:
        req = urllib.request.Request(url, method='HEAD', headers={'User-Agent': USER_AGENT})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status == 200
    except (urllib.error.URLError, OSError):
        return False


def select(index_text: str) -> list[dict]:
    """The messages of the 9 fields at the surface, in file order."""
    out = []
    for line in index_text.splitlines():
        if not line.strip():
            continue
        m = json.loads(line)
        if m.get('param') in PARAMS and m.get('levtype') == 'sfc' and m.get('type') in ('pf', 'cf'):
            out.append(m)
    return sorted(out, key=lambda m: m['_offset'])


def parse_multipart(body: bytes, content_type: str) -> list[tuple[int, bytes]]:
    """(start offset, bytes) per part of a multipart/byteranges answer."""
    boundary = content_type.split('boundary=')[1].strip().strip('"').encode()
    out, pos = [], 0
    while True:
        i = body.find(b'--' + boundary, pos)
        if i < 0:
            break
        j = i + 2 + len(boundary)
        if body[j:j + 2] == b'--':
            break
        hend = body.find(b'\r\n\r\n', j)
        headers = body[j:hend].decode('latin-1')
        rng = next(line for line in headers.split('\r\n') if line.lower().startswith('content-range:'))
        a, b = (int(x) for x in rng.split()[-1].split('/')[0].split('-'))
        out.append((a, body[hend + 4:hend + 4 + b - a + 1]))
        pos = hend + 4 + b - a + 1
    return out


def iter_ranges(url: str, msgs: list[dict], getter=_get):
    """Per request of RANGES_PER_REQUEST ranges: (message, bytes) for each of them, so only one request at a time is
    held in memory."""
    for k in range(0, len(msgs), RANGES_PER_REQUEST):
        part = msgs[k:k + RANGES_PER_REQUEST]
        spec = ','.join(f"{m['_offset']}-{m['_offset'] + m['_length'] - 1}" for m in part)
        body, headers = getter(url, {'Range': f'bytes={spec}'})
        ctype = headers.get('Content-Type') or headers.get('content-type') or ''
        got = dict(parse_multipart(body, ctype)) if 'multipart/byteranges' in ctype else {part[0]['_offset']: body}
        for m in part:
            if m['_offset'] not in got:
                raise ValueError(f"ECMWF: bericht op {m['_offset']} ontbreekt in het antwoord")
            yield m, got[m['_offset']]


def crop_for(lat1: float, lon1: float, d: float, nj: int, ni: int, box=BOX) -> Crop:
    """Rows go south (lat1 = 90), columns east from lon1 (180 = -180): kept as a box with dlat < 0."""
    j0 = int(round((lat1 - box[1]) / d))
    j1 = int(round((lat1 - box[0]) / d)) + 1
    i0 = int(round(((box[2] - lon1) % 360) / d))
    i1 = int(round(((box[3] - lon1) % 360) / d)) + 1
    lon0 = ((lon1 + i0 * d + 180) % 360) - 180
    return Crop(j0, min(j1, nj), i0, min(i1, ni), round(lat1 - j0 * d, 6), round(lon0, 6), -d, d)


def decode(data: bytes):
    """(param, member, step, values (nj, ni), grid (lat1, lon1, d, nj, ni)) of one GRIB2 message."""
    import eccodes
    h = eccodes.codes_new_from_message(data)
    try:
        g = lambda k: eccodes.codes_get(h, k)  # noqa: E731
        nj, ni = g('Nj'), g('Ni')
        if g('jScansPositively') or g('iScansNegatively'):
            raise ValueError('ECMWF: onverwachte scanrichting')
        vals = eccodes.codes_get_values(h).reshape(nj, ni)
        return (g('shortName'), int(g('number')), int(g('endStep')), vals,
                (float(g('latitudeOfFirstGridPointInDegrees')), float(g('longitudeOfFirstGridPointInDegrees')),
                 float(g('iDirectionIncrementInDegrees')), nj, ni))
    finally:
        eccodes.codes_release(h)


def process_run(run: dt.datetime, store: RunStore, getter=get_patiently, steps=STEPS) -> dict:
    """Fetch and keep one run: array (member, param, step, y, x) float32, as delivered (accumulations still summed)."""
    crop, arr, members = None, None, None
    t0 = time.monotonic()
    nbytes = 0
    for si, step in enumerate(steps):
        index, _ = getter(run_url(run, step, 'index'))
        msgs = select(index.decode())
        for m, data in iter_ranges(run_url(run, step, 'grib2'), msgs, getter):
            nbytes += len(data)
            param, number, end, vals, grid = decode(data)
            if end != step:
                raise ValueError(f'ECMWF: stap {end} in het bestand van stap {step}')
            if crop is None:
                crop = crop_for(*grid)
                members = sorted({int(x['number']) for x in msgs})
                arr = np.full((len(members), len(PARAMS), len(steps), *crop.shape), np.nan, np.float32)
            arr[members.index(number), PARAMS.index(param), si] = vals[crop.j0:crop.j1, crop.i0:crop.i1]
        log.info('ecmwf %s: stap %d klaar (%d berichten)', run.strftime('%Y%m%d%H'), step, len(msgs))
    if arr is None:
        raise ValueError('ECMWF: geen berichten')
    meta = {'run': run.isoformat(), 'steps': steps, 'params': PARAMS, 'members': members, 'crop': crop.to_json(),
            'megabytes': round(nbytes / 1e6), 'seconds': round(time.monotonic() - t0),
            'processed': dt.datetime.now(UTC).isoformat(timespec='seconds')}
    store.save(run.strftime('%Y%m%d%H'), arr, meta)
    return meta


def latest_run(now: dt.datetime, have=exists) -> dt.datetime | None:
    """The newest 00 or 12 UTC run whose last step is on the server (ECMWF publishes the steps in order)."""
    t = now.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    t = t.replace(hour=12 if t.hour >= 12 else 0)
    for _ in range(6):
        if have(run_url(t, STEPS[-1], 'index')):
            return t
        t -= dt.timedelta(hours=12)
    return None


# ---------------------------------------------------------------- the hourly series for the app
def sun_altitude(t: dt.datetime, lat: float, lon: float) -> float:
    """Degrees; the formula of sunAltitude in app.js (NOAA)."""
    rad, deg = math.radians, math.degrees
    jd = t.timestamp() / 86400 + 2440587.5
    T = (jd - 2451545) / 36525
    L0 = (280.46646 + T * (36000.76983 + T * 0.0003032)) % 360
    M = 357.52911 + T * (35999.05029 - 0.0001537 * T)
    e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T)
    C = math.sin(rad(M)) * (1.914602 - T * (0.004817 + 0.000014 * T)) + math.sin(rad(2 * M)) * (0.019993 - 0.000101 * T) + math.sin(rad(3 * M)) * 0.000289
    omega = 125.04 - 1934.136 * T
    lam = L0 + C - 0.00569 - 0.00478 * math.sin(rad(omega))
    eps0 = 23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60
    eps = eps0 + 0.00256 * math.cos(rad(omega))
    decl = math.asin(math.sin(rad(eps)) * math.sin(rad(lam)))
    yy = math.tan(rad(eps / 2)) ** 2
    eq = 4 * deg(yy * math.sin(2 * rad(L0)) - 2 * e * math.sin(rad(M)) + 4 * e * yy * math.sin(rad(M)) * math.cos(2 * rad(L0))
                 - 0.5 * yy * yy * math.sin(4 * rad(L0)) - 1.25 * e * e * math.sin(2 * rad(M)))
    u = t.astimezone(UTC)
    tst = (u.hour * 60 + u.minute + u.second / 60 + eq + 4 * lon) % 1440
    ha = tst / 4 - 180
    return deg(math.asin(math.sin(rad(lat)) * math.sin(decl) + math.cos(rad(lat)) * math.cos(decl) * math.cos(rad(ha))))


def clear_sky(t0: dt.datetime, t1: dt.datetime, lat: float, lon: float) -> float:
    """Mean clear-sky global radiation over [t0, t1] (Haurwitz), as clearSky in app.js."""
    n, g = 6, 0.0
    for k in range(n):
        sa = math.sin(math.radians(sun_altitude(t0 + (t1 - t0) * ((k + 0.5) / n), lat, lon)))
        if sa > 0:
            g += 1098 * sa * math.exp(-0.057 / sa)
    return g / n


def clear_sky_hours(run: dt.datetime, steps: list[int], lat: float, lon: float) -> np.ndarray:
    """Clear sky of the hour ENDING at each hour from steps[0] to steps[-1] (index 0 is unused)."""
    return np.array([clear_sky(run + HOUR * (h - 1), run + HOUR * h, lat, lon) for h in range(steps[0], steps[-1] + 1)])


def hourly(vals: np.ndarray, run: dt.datetime, steps: list[int], lat: float, lon: float,
           cs_hours: np.ndarray | None = None) -> tuple[list[dt.datetime], dict]:
    """One member at one point: vals (param, step) as delivered -> hourly series (time = end of the hour for
    precipitation and radiation, as Open-Meteo), from the first to the last step."""
    if cs_hours is None:
        cs_hours = clear_sky_hours(run, steps, lat, lon)
    p = {name: vals[k] for k, name in enumerate(PARAMS)}
    times = [run + HOUR * h for h in range(steps[0], steps[-1] + 1)]
    hours = np.array([h for h in range(steps[0], steps[-1] + 1)], float)
    st = np.array(steps, float)
    lin = lambda a: np.interp(hours, st, a)  # noqa: E731
    out = {'temperature_2m': lin(p['2t'] - 273.15)}
    cloud_scale = 100.0 if np.nanmax(p['tcc']) <= 1.01 else 1.0
    for src, dst in (('tcc', 'cloud_cover'), ('lcc', 'cloud_cover_low'), ('mcc', 'cloud_cover_mid'), ('hcc', 'cloud_cover_high')):
        out[dst] = lin(p[src] * cloud_scale)
    u, v = lin(p['10u']), lin(p['10v'])
    out['wind_speed_10m'] = np.hypot(u, v) * 3.6
    out['wind_direction_10m'] = np.degrees(np.arctan2(-u, -v)) % 360
    precip = np.full(len(hours), np.nan)
    sw = np.full(len(hours), np.nan)
    tp = p['tp'] * 1000   # m -> mm, summed since the start of the run
    for k in range(1, len(steps)):
        a, b = steps[k - 1], steps[k]
        n = b - a
        amount = max(0.0, tp[k] - tp[k - 1]) / n
        mean_sw = max(0.0, p['ssrd'][k] - p['ssrd'][k - 1]) / (n * 3600)
        cs = [cs_hours[h - steps[0]] for h in range(a + 1, b + 1)]
        ratio = mean_sw / (sum(cs) / n) if sum(cs) > 0 else 0.0
        for q, h in enumerate(range(a + 1, b + 1)):
            precip[h - steps[0]] = amount
            sw[h - steps[0]] = ratio * cs[q]
    out['precipitation'] = precip
    out['shortwave_radiation'] = sw
    return times, out


# precipitation in hundredths of a mm, as Open-Meteo's ensemble API (0,33 for 1 mm spread over 3 hours)
DECIMALS = {'temperature_2m': 1, 'precipitation': 2, 'cloud_cover': 0, 'cloud_cover_low': 0, 'cloud_cover_mid': 0,
            'cloud_cover_high': 0, 'shortwave_radiation': 0, 'wind_speed_10m': 1, 'wind_direction_10m': 0}


def _crop(meta: dict) -> Crop:
    c = meta['crop']
    return Crop(c['j0'], c['j1'], c['i0'], c['i1'], c['lat0'], c['lon0'], c['dlat'], c['dlon'])


def ensemble_body(store: RunStore, lat: float, lon: float) -> bytes | None:
    """The answer for the grid cell of (lat, lon) as JSON bytes, made once per cell and run. QA-16 (6 December 2026):
    until then a cell's dict was kept for 64 cells and turned into JSON again on every request (±260 kB, 72.000
    numbers); now the bytes are kept, for every cell of the box (352), ±90 MB at most, and the API sends them as is."""
    idx = store.index()
    if not idx:
        return None
    m = idx[0]
    rc = _crop(m).cell(lat, lon)
    if rc is None:
        return None
    return _cell_bytes(store, m['name'], json.dumps(m, sort_keys=True), rc[0], rc[1])


def ensemble_json(store: RunStore, lat: float, lon: float) -> dict | None:
    """Open-Meteo-shaped ensemble at the nearest grid point: per field _member01 .. _member50, hourly."""
    body = ensemble_body(store, lat, lon)
    return None if body is None else json.loads(body)


@functools.lru_cache(maxsize=400)
def _cell_bytes(store: RunStore, name: str, meta_json: str, j: int, i: int) -> bytes:
    return json.dumps(_cell_json(store, name, meta_json, j, i), separators=(',', ':')).encode()


def _cell_json(store: RunStore, name: str, meta_json: str, j: int, i: int) -> dict:
    m = json.loads(meta_json)
    crop = _crop(m)
    run = dt.datetime.fromisoformat(m['run'])
    arr = store.array(name)
    plat, plon = crop.lat0 + j * crop.dlat, crop.lon0 + i * crop.dlon
    cs = clear_sky_hours(run, m['steps'], plat, plon)
    hourly_out, times = {}, None
    for k, member in enumerate(m['members']):
        times, series = hourly(np.asarray(arr[k, :, :, j, i], dtype=np.float64), run, m['steps'], plat, plon, cs)
        suffix = f'_member{k + 1:02d}'
        for name, values in series.items():
            nd = DECIMALS[name]
            hourly_out[name + suffix] = [None if not np.isfinite(x) else (round(float(x), nd) if nd else int(round(float(x))))
                                         for x in values]
    return {'latitude': round(plat, 4), 'longitude': round(plon, 4), 'model': MODEL_LABEL, 'run': iso_hour(run),
            'members': len(m['members']), 'attribution': ATTRIBUTION,
            'hourly': {'time': [iso_hour(t) for t in times], **hourly_out}}
