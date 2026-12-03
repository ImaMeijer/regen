"""KNMI 10-minute in-situ observations (dataset 10-minute-in-situ-meteorological-observations 1.0, NetCDF4).

Every file holds one 10-minute interval for all stations; `time` is the END of the interval (seconds since
1950-01-01 UTC). Offshore platforms are left out: they measure the sea, not the land around a user."""
from __future__ import annotations

import datetime as dt
import math
import re
from dataclasses import dataclass

import h5py
import numpy as np

from .geo import haversine_km

EPOCH = dt.datetime(1950, 1, 1, tzinfo=dt.timezone.utc)

# Offshore platforms and lightships (WMO ids). New platforms show up in the file now and then; the name check in
# is_offshore catches the usual naming (block codes like "P11-B", wind farms, "Alpha"/"platform").
OFFSHORE_IDS = {'06201', '06203', '06204', '06205', '06206', '06207', '06208', '06211', '06212', '06213', '06214',
                '06216', '06218', '06239', '06252', '06317', '06320', '06321'}
_OFFSHORE_WORDS = ('platform', 'alpha', 'hollandse kust', 'buitengaats', 'lichteiland', 'zeeplatform', 'borssele')


_BLOCK_NAME = re.compile(r'^[A-Z]{1,3}\d*(-[A-Z0-9]+)+$')  # "K14-FA-1C", "P11-B", "J6-A", "AWG-1"


def is_offshore(station_id: str, name: str) -> bool:
    n = name.lower()
    return station_id in OFFSHORE_IDS or any(w in n for w in _OFFSHORE_WORDS) or bool(_BLOCK_NAME.match(name))


def clean_name(name: str) -> str:
    """'Schiphol Airport' -> 'Schiphol', 'Groningen Airport Eelde' -> 'Groningen Eelde'."""
    return ' '.join(w for w in name.split() if w.lower() != 'airport').strip()


# WMO code table 4680 (present weather from an automatic station, "WaWa") -> Dutch wording in the words the app's
# descKind already understands. Codes 20-29 describe the past hour, not now, and so do not count as weather now.
def ww_text(ww: float | None) -> str | None:
    if ww is None or math.isnan(ww):
        return None
    w = int(round(ww))
    if w in (4, 5):
        return 'Heiig'
    if w == 10:
        return 'Nevel'
    if 30 <= w <= 35:
        return 'Mist'
    if w in (40, 41, 43):
        return 'Regen'
    if w in (42, 44):
        return 'Zware regen'
    if w == 45:
        return 'Sneeuw'
    if w == 46:
        return 'Zware sneeuw'
    if w in (47, 48, 54, 55, 56, 64, 65, 66):
        return 'IJzel (onderkoelde regen)'
    if 50 <= w <= 53:
        return 'Motregen'
    if w in (57, 58):
        return 'Motregen en regen'
    if w == 61:
        return 'Lichte regen'
    if w in (60, 62):
        return 'Regen'
    if w == 63:
        return 'Zware regen'
    if w in (67, 68):
        return 'Regen en sneeuw'
    if w in (70, 71):
        return 'Lichte sneeuw'
    if w == 72:
        return 'Sneeuw'
    if w == 73:
        return 'Zware sneeuw'
    if 74 <= w <= 76:
        return 'IJsregen'
    if w == 77:
        return 'Motsneeuw'
    if w == 80 or 81 <= w <= 84:
        return 'Regenbuien' if w != 84 else 'Zware regenbuien'
    if 85 <= w <= 87:
        return 'Sneeuwbuien'
    if w == 89:
        return 'Hagel'
    if 90 <= w <= 96:
        return 'Onweer'
    if w == 99:
        return 'Windhoos'
    return None  # 0-3, 11, 12, 18, 20-29: nothing that falls or hangs in the air right now


def cloud_text(okta: float | None) -> str | None:
    if okta is None or math.isnan(okta):
        return None
    n = int(round(okta))
    if n == 9:
        return None  # sky obscured (fog): the weather code says more
    if n == 0:
        return 'Onbewolkt'
    if n <= 2:
        return 'Licht bewolkt'
    if n <= 5:
        return 'Half bewolkt'
    if n <= 7:
        return 'Zwaar bewolkt'
    return 'Geheel bewolkt'


def feels_like(t: float | None, wind_ms: float | None, rh: float | None) -> float | None:
    """Wind chill (JAG/TI, as the KNMI uses it) below 10 degC with wind, heat index (Rothfusz) from 27 degC; else
    the air temperature."""
    if t is None or math.isnan(t):
        return None
    if wind_ms is not None and not math.isnan(wind_ms):
        v = wind_ms * 3.6
        if t <= 10 and v >= 4.8:
            return round(13.12 + 0.6215 * t - 11.37 * v ** 0.16 + 0.3965 * t * v ** 0.16, 1)
    if t >= 27 and rh is not None and not math.isnan(rh) and rh >= 40:
        f = t * 9 / 5 + 32
        hi = (-42.379 + 2.04901523 * f + 10.14333127 * rh - 0.22475541 * f * rh - 6.83783e-3 * f * f
              - 5.481717e-2 * rh * rh + 1.22874e-3 * f * f * rh + 8.5282e-4 * f * rh * rh - 1.99e-6 * f * f * rh * rh)
        return round((hi - 32) * 5 / 9, 1)
    return round(t, 1)


@dataclass
class Observations:
    time: dt.datetime            # end of the 10-minute interval (UTC)
    stations: list[dict]         # land stations with their values (None where not measured)
    filename: str

    def near(self, lat: float, lon: float, max_km: float) -> list[dict]:
        out = []
        for s in self.stations:
            d = haversine_km(lat, lon, s['lat'], s['lon'])
            if d <= max_km:
                out.append({**s, 'dist_km': round(d, 1)})
        return sorted(out, key=lambda s: s['dist_km'])


def _val(f: h5py.File, name: str, i: int) -> float | None:
    if name not in f:
        return None
    v = float(np.asarray(f[name][i]).ravel()[0])
    return None if math.isnan(v) else v


def _strings(a) -> list[str]:
    return [x.decode() if isinstance(x, bytes) else str(x) for x in a]


def read_observations(path: str, filename: str | None = None) -> Observations:
    with h5py.File(path, 'r') as f:
        secs = float(np.asarray(f['time'][:]).ravel()[0])
        time = EPOCH + dt.timedelta(seconds=round(secs))
        ids, names = _strings(f['station'][:]), _strings(f['stationname'][:])
        lats, lons = f['lat'][:], f['lon'][:]
        stations = []
        for i, sid in enumerate(ids):
            name = names[i]
            if is_offshore(sid, name) or not (50 < lats[i] < 54 and 3 < lons[i] < 8):
                continue  # sea platforms, and the Caribbean stations
            g = lambda k: _val(f, k, i)  # noqa: E731
            ta, ff, rh, ww, n = g('ta'), g('ff'), g('rh'), g('ww'), g('n')
            stations.append({
                'id': sid, 'name': clean_name(name), 'lat': round(float(lats[i]), 4), 'lon': round(float(lons[i]), 4),
                'temp': ta, 'feel': feels_like(ta, ff, rh), 'humidity': rh, 'pressure': g('pp'),
                'wind_ms': ff, 'gust_ms': g('fx'), 'wind_dir': g('dd'), 'visibility_m': g('vv'),
                'ww': None if ww is None else int(round(ww)), 'cloud_okta': None if n is None else int(round(n)),
                'sun_wm2': g('qg'), 'rain_mmh': g('rg'),
                'desc': ww_text(ww) or cloud_text(n),
                # kept for the history (history.py), not in the JSON of now: lowest and highest temperature of the
                # 10 minutes, dew point, minutes of sunshine and seconds of rain in the 10 minutes
                'tmin': g('tn'), 'tmax': g('tx'), 'dew': g('td'), 'sun_min': g('ss'), 'rain_s': g('dr'),
            })
    return Observations(time, stations, filename or path.replace('\\', '/').split('/')[-1])
