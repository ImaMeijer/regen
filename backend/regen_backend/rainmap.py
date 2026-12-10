"""The radar for the map (regenkaart): the measured images of the last two hours and the nowcast, on a grid in
longitude and latitude over the box of the models (harmonie.NL_BOX), one byte per cell.

The KNMI radar is on a polar stereographic grid of 1 km (radar.py). The map wants longitude and latitude, as the wind
and the outline of the country: every cell of the map takes the radar pixel under its middle. The map grid is 400 x
360 cells of about 1 km, so nothing of the radar's detail is lost and nothing is made up.

A byte is the intensity: 0 = dry (below ZERO mm/h), 255 = no measurement, else mm/h = ZERO * 10^((byte - 1) /
PER_DECADE): 0,1 mm/h is 16, 1 mm/h 66, 10 mm/h 116, 100 mm/h 166. A step is 4,7 %, finer than a colour scale shows.

`RainMap` keeps the newest KEEP measured images (two hours and the image at their start), in memory and in one file,
so a restart has them at once. history.History hands it every measured image; the nowcast comes from the store when
the map is asked for (`body`)."""
from __future__ import annotations

import datetime as dt
import json
import logging
import os
import threading

import numpy as np

from .harmonie import NL_BOX
from .radar import Grid, Nowcast, RadarImage

log = logging.getLogger('regen.regenkaart')
UTC = dt.timezone.utc
NY, NX = 400, 360                    # 3,6 degrees of latitude and 5,2 of longitude: about 1,0 km a cell at 52 N
ZERO, PER_DECADE, MISSING = 0.05, 50, 255
KEEP = 25                            # measured images: two hours of five minutes, both ends included
WINDOW = dt.timedelta(minutes=5 * KEEP)
MAGIC = b'RGR1'
ATTRIBUTION = ('Bron: KNMI (CC BY 4.0), radar (nl_rdr_data_rtcor_5m) en radarverwachting (radar_forecast), door de app '
               'overgezet op lengte en breedte')


def source_index(grid: Grid) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(rows, cols, inside) of the radar pixel under the middle of every map cell, map rows from south to north."""
    lat = NL_BOX[0] + (np.arange(NY) + 0.5) * (NL_BOX[1] - NL_BOX[0]) / NY
    lon = NL_BOX[2] + (np.arange(NX) + 0.5) * (NL_BOX[3] - NL_BOX[2]) / NX
    lon, lat = np.meshgrid(lon, lat)
    p = grid.proj                    # geo.PolarStereographic.forward, for arrays
    phi = np.radians(lat)
    es = p.e * np.sin(phi)
    rho = p.a * p.mc * (np.tan(np.pi / 4 - phi / 2) / ((1 - es) / (1 + es)) ** (p.e / 2)) / p.tc
    dl = np.radians(lon - p.lon_0)
    col = np.floor(rho * np.sin(dl) / grid.px - grid.col_offset).astype(np.int64)
    row = np.floor(-rho * np.cos(dl) / grid.py - grid.row_offset).astype(np.int64)
    inside = (col >= 0) & (col < grid.ncols) & (row >= 0) & (row < grid.nrows)
    return np.clip(row, 0, grid.nrows - 1), np.clip(col, 0, grid.ncols - 1), inside


def to_bytes(rate: np.ndarray) -> np.ndarray:
    """mm/h per map cell (NaN = no measurement) -> the bytes of the map."""
    ok = np.isfinite(rate)
    with np.errstate(divide='ignore', invalid='ignore'):
        v = 1 + np.rint(PER_DECADE * np.log10(np.maximum(np.where(ok, rate, 0), 1e-9) / ZERO))
    out = np.where(ok & (rate >= ZERO), np.clip(v, 1, 254), 0)
    return np.where(ok, out, MISSING).astype(np.uint8)


def iso(t: dt.datetime) -> str:
    return t.astimezone(UTC).strftime('%Y-%m-%dT%H:%MZ')


class RainMap:
    def __init__(self, folder: str):
        self.folder = folder
        os.makedirs(folder, exist_ok=True)
        self.path = os.path.join(folder, 'gemeten.npz')
        self.lock = threading.Lock()
        self.frames: dict[dt.datetime, np.ndarray] = {}   # end of the five minutes -> (NY, NX) uint8
        self._index: tuple | None = None                  # (what the grid is, rows, cols, inside)
        self._nowcast: tuple | None = None                # (key, times, frames) of the nowcast made last
        self._load()

    def _load(self) -> None:
        try:
            with np.load(self.path) as z:
                ends, data = z['ends'], z['data']
            if data.shape[1:] == (NY, NX) and data.dtype == np.uint8:
                self.frames = {dt.datetime.fromtimestamp(int(e), UTC): data[k] for k, e in enumerate(ends)}
        except FileNotFoundError:
            pass
        except Exception:  # noqa: BLE001 - a broken file is no reason not to start: the images come again
            log.exception('regenkaart: %s niet te lezen, begint leeg', self.path)

    def _save(self) -> None:
        ends = sorted(self.frames)
        tmp = self.path + '.part.npz'
        np.savez_compressed(tmp, ends=np.array([int(e.timestamp()) for e in ends], dtype=np.int64),
                            data=np.stack([self.frames[e] for e in ends]) if ends else np.zeros((0, NY, NX), np.uint8))
        os.replace(tmp, self.path)

    def _source(self, grid: Grid) -> tuple:
        what = (grid.ncols, grid.nrows, grid.px, grid.py, grid.col_offset, grid.row_offset, grid.proj.lon_0, grid.proj.mc)
        if self._index is None or self._index[0] != what:
            self._index = (what, *source_index(grid))
        return self._index[1:]

    def misses(self, end: dt.datetime, now: dt.datetime) -> bool:
        """True for an image of the last two hours that is not in: the backfill after a start fetches it again."""
        return now - WINDOW < end <= now and end not in self.frames

    def add(self, img: RadarImage) -> bool:
        """Take a measured image in when it belongs to the newest KEEP; True when it did."""
        with self.lock:
            if img.end in self.frames:
                return False
            if len(self.frames) >= KEEP and img.end < min(self.frames):
                return False
            rows, cols, inside = self._source(img.grid)
            rate = np.where(img.bad, np.nan, img.centi_mm.astype(np.float32) * 0.12)   # hundredths of a mm in 5 min -> mm/h
            self.frames[img.end] = to_bytes(np.where(inside, rate[rows, cols], np.nan))
            for old in sorted(self.frames)[:-KEEP]:
                del self.frames[old]
            try:
                self._save()
            except OSError:
                log.exception('regenkaart: bewaren mislukt')
            return True

    def _nowcast_frames(self, nowcast: Nowcast | None, last: dt.datetime) -> tuple[list[dt.datetime], list[np.ndarray]]:
        """The images of the nowcast after the newest measurement; made once per nowcast and newest measurement."""
        if nowcast is None:
            return [], []
        key = (nowcast.issued, last)
        if self._nowcast is None or self._nowcast[0] != key:
            rows, cols, inside = self._source(nowcast.grid)
            keep = [k for k, v in enumerate(nowcast.valid) if v > last]
            self._nowcast = (key, [nowcast.valid[k] for k in keep],
                             [to_bytes(np.where(inside, nowcast.mm[k][rows, cols] * 12, np.nan)) for k in keep])
        return self._nowcast[1], self._nowcast[2]

    def body(self, nowcast: Nowcast | None, have: str | None = None) -> tuple[str, bytes | None] | None:
        """The map as bytes: (key, bytes), or (key, None) while the caller's `have` still holds; None without a
        measured image.

        'RGR1', the length of the header (uint32, little endian), the header as JSON (UTF-8), then per image NY rows
        from south to north of NX bytes from west to east: first the measured images (`observed`, the END of their
        five minutes), then those of the nowcast after the newest measurement (`nowcast`). lat0 and lon0 are the
        middle of the first cell."""
        with self.lock:
            ends = sorted(self.frames)
            if not ends:
                return None
            key = f"{iso(ends[0])}-{iso(ends[-1])}-{len(ends)}-{iso(nowcast.issued) if nowcast else 'geen'}"
            if key == have:
                return key, None
            ntimes, nframes = self._nowcast_frames(nowcast, ends[-1])
            head = {
                'version': 1, 'nx': NX, 'ny': NY,
                'lat0': round(NL_BOX[0] + 0.5 * (NL_BOX[1] - NL_BOX[0]) / NY, 6), 'lon0': round(NL_BOX[2] + 0.5 * (NL_BOX[3] - NL_BOX[2]) / NX, 6),
                'dlat': round((NL_BOX[1] - NL_BOX[0]) / NY, 6), 'dlon': round((NL_BOX[3] - NL_BOX[2]) / NX, 6),
                'zero': ZERO, 'per_decade': PER_DECADE, 'missing': MISSING, 'unit': 'mm/h', 'step_minutes': 5,
                'observed': [iso(e) for e in ends], 'nowcast': [iso(t) for t in ntimes],
                'nowcast_issued': iso(nowcast.issued) if nowcast else None, 'attribution': ATTRIBUTION,
            }
            hb = json.dumps(head, separators=(',', ':')).encode()
            return key, MAGIC + len(hb).to_bytes(4, 'little') + hb + b''.join(self.frames[e].tobytes() for e in ends) + b''.join(f.tobytes() for f in nframes)
