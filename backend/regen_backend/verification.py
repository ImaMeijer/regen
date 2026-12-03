"""Every model run on the KNMI stations, kept for good (fase 2, steps 2 and 3; audit F7 and F8): with the measurements
in metingen.sqlite (history.py) the temperature bias, the spin-up, whether a 30 % chance of rain comes true 30 % of
the time, and how often the band holds the measurement can be checked later.

Written by the model worker into a database of its own, modelruns.sqlite, next to metingen.sqlite (whose station
table it reads). Times are Unix seconds UTC.
- harmonie: per run, station and step the values of the deterministic run at the grid point of the station
  (precipitation in the hour before `valid`, as the app reads it). About 3.200 rows per run, ±2,5 GB per year.
- harmonie_eps: per issue (the newest ensemble file) and station, per valid hour where all members of the lagged set
  have a value: the number of members, the share with at least 0,1 mm in the hour before, the median of that rain, and
  the 10/50/90 % of the temperature. About 3.000 rows per hour, ±2,5 GB per year."""
from __future__ import annotations

import datetime as dt
import logging
import os
import sqlite3

import numpy as np

from .harmonie import DET_FIELDS, EPS_FIELDS, Crop, RunStore

log = logging.getLogger('regen.verificatie')
UTC = dt.timezone.utc
HOUR = dt.timedelta(hours=1)
DET_COLS = ['temperature_2m', 'relative_humidity_2m', 'precipitation', 'wind_speed_10m', 'wind_direction_10m',
            'wind_gusts_10m', 'cloud_cover', 'cloud_cover_low', 'cloud_cover_mid', 'cloud_cover_high',
            'shortwave_radiation', 'visibility']

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS harmonie (run INTEGER NOT NULL, station TEXT NOT NULL, step INTEGER NOT NULL,
    valid INTEGER NOT NULL, {', '.join(c + ' REAL' for c in DET_COLS)}, PRIMARY KEY (run, station, step)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS harmonie_eps (issued INTEGER NOT NULL, station TEXT NOT NULL, valid INTEGER NOT NULL,
    members INTEGER NOT NULL, prob_rain REAL, precip_p50 REAL, temp_p10 REAL, temp_p50 REAL, temp_p90 REAL,
    PRIMARY KEY (issued, station, valid)) WITHOUT ROWID;
"""


def stations(data_dir: str) -> list[tuple[str, float, float]]:
    """(id, lat, lon) of the land stations the history knows; [] before the API has written any."""
    path = os.path.join(data_dir, 'metingen.sqlite')
    if not os.path.exists(path):
        return []
    try:
        con = sqlite3.connect(f'file:{path}?mode=ro', uri=True, timeout=10)
        try:
            return [(r[0], r[1], r[2]) for r in con.execute('SELECT id, lat, lon FROM station')]
        finally:
            con.close()
    except sqlite3.Error as e:
        log.warning('stations lezen mislukt: %s', e)
        return []


def _crop(meta: dict) -> Crop:
    c = meta['crop']
    return Crop(c['j0'], c['j1'], c['i0'], c['i1'], c['lat0'], c['lon0'], c['dlat'], c['dlon'])


def _f(v) -> float | None:
    return None if v is None or not np.isfinite(v) else round(float(v), 2)


class RunArchive:
    def __init__(self, data_dir: str):
        self.data_dir = data_dir
        self.path = os.path.join(data_dir, 'modelruns.sqlite')
        os.makedirs(data_dir, exist_ok=True)
        self.db = sqlite3.connect(self.path, check_same_thread=False, timeout=30)
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript(SCHEMA)

    def add_deterministic(self, store: RunStore, meta: dict) -> int:
        st = stations(self.data_dir)
        if not st:
            return 0
        crop, run = _crop(meta), dt.datetime.fromisoformat(meta['run'])
        arr = store.array(meta['name'] if 'name' in meta else run.strftime('%Y%m%d%H'))
        cols = [DET_FIELDS.index(c) for c in DET_COLS]
        rows = []
        for sid, lat, lon in st:
            rc = crop.cell(lat, lon)
            if rc is None:
                continue
            series = np.asarray(arr[:, :, rc[0], rc[1]], dtype=np.float64)
            for s in range(meta['steps']):
                rows.append((int(run.timestamp()), sid, s, int((run + HOUR * s).timestamp()), *(_f(series[c, s]) for c in cols)))
        with self.db:
            self.db.executemany(f'INSERT OR REPLACE INTO harmonie VALUES ({", ".join("?" * (4 + len(DET_COLS)))})', rows)
        return len(rows)

    def add_ensemble(self, store: RunStore, files: int = 6) -> int:
        """The lagged set of the newest `files` ensemble files, from the newest run's step 1 to where all have values."""
        st = stations(self.data_dir)
        idx = [m for m in store.index(force=True) if m.get('members')][:files]
        if not st or not idx:
            return 0
        newest = dt.datetime.fromisoformat(idx[0]['run'])
        crop = _crop(idx[0])
        end = min(dt.datetime.fromisoformat(m['run']) + HOUR * (m['steps'] - 1) for m in idx)
        ip, it = EPS_FIELDS.index('precipitation'), EPS_FIELDS.index('temperature_2m')
        arrays = [(m, store.array(m['name'])) for m in idx]
        rows = []
        for sid, lat, lon in st:
            rc = crop.cell(lat, lon)
            if rc is None:
                continue
            per = []   # (run, steps, values (member, field, step)) of the perturbed members
            for m, arr in arrays:
                keep = [k for k, mem in enumerate(m['members']) if mem != 0]
                per.append((dt.datetime.fromisoformat(m['run']), m['steps'],
                            np.asarray(arr[keep, :, :, rc[0], rc[1]], dtype=np.float64)))
            t = newest + HOUR
            while t <= end:
                pr, tt = [], []
                for run, steps, v in per:
                    s = int((t - run) / HOUR)
                    if 1 <= s < steps:
                        pr.extend(v[:, ip, s])
                        tt.extend(v[:, it, s])
                pr, tt = np.array(pr), np.array(tt)
                pr, tt = pr[np.isfinite(pr)], tt[np.isfinite(tt)]
                if len(pr) >= 5 and len(tt) >= 5:
                    rows.append((int(newest.timestamp()), sid, int(t.timestamp()), int(len(pr)), _f((pr >= 0.1).mean()),
                                 _f(np.median(pr)), *(_f(q) for q in np.percentile(tt, [10, 50, 90]))))
                t += HOUR
        with self.db:
            self.db.executemany('INSERT OR REPLACE INTO harmonie_eps VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', rows)
        return len(rows)
