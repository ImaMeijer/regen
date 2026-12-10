"""The radar for the map (regenkaart): the measured images of the last two hours and the nowcast, on a grid in
longitude and latitude over the box of the models (harmonie.NL_BOX), one byte per cell.

The KNMI radar is on a polar stereographic grid of 1 km (radar.py). The map wants longitude and latitude, as the wind
and the outline of the country: every cell of the map takes the radar pixel under its middle. The map grid is 400 x
360 cells of about 1 km, so nothing of the radar's detail is lost and nothing is made up.

A byte is the intensity: 0 = dry (below ZERO mm/h), 255 = no measurement, else mm/h = ZERO * 10^((byte - 1) /
PER_DECADE): 0,1 mm/h is 16, 1 mm/h 66, 10 mm/h 116, 100 mm/h 166. A step is 4,7 %, finer than a colour scale shows.

Between two images the showers move, tonight's ones five kilometres in five minutes: more than a shower's core is
wide. A map that only mixes two images lets a shower fade out in one place and come up in the next. So the map also
gets, for every pair of images that follow each other, how the pattern moved (`motion`): then it can shift both images
to the moment in between before it mixes them.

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


MOTION_MAX = 14          # cells in one step: a pattern does not move faster than this (170 km/h in five minutes)
MOTION_MIN_WET = 0.01    # a part of the map needs this share of wet cells to say how it moves
MOTION_MIN_PEAK = 0.35   # and the two images have to look alike this much (correlation at the best shift)


def _shift(a: np.ndarray, b: np.ndarray) -> tuple[float, float, float]:
    """How the pattern of `a` lies in `b`: (cells to the east, cells to the north, how alike 0..1). The peak of the
    cross-correlation within MOTION_MAX cells, with a parabola through its neighbours for the part of a cell."""
    a = a - a.mean()
    b = b - b.mean()
    norm = float(np.sqrt((a * a).sum() * (b * b).sum()))
    if norm <= 0:
        return 0.0, 0.0, 0.0
    w = MOTION_MAX
    c = np.fft.irfft2(np.conj(np.fft.rfft2(a)) * np.fft.rfft2(b), s=a.shape)
    c = np.roll(np.roll(c, w, 0), w, 1)[:2 * w + 1, :2 * w + 1]
    j, i = np.unravel_index(int(np.argmax(c)), c.shape)

    def part(m, p0, q):
        d = m - 2 * p0 + q
        return 0.0 if d == 0 else float(np.clip(0.5 * (m - q) / d, -0.5, 0.5))

    dy = j - w + (part(c[j - 1, i], c[j, i], c[j + 1, i]) if 0 < j < 2 * w else 0.0)
    dx = i - w + (part(c[j, i - 1], c[j, i], c[j, i + 1]) if 0 < i < 2 * w else 0.0)
    return float(dx), float(dy), float(c[j, i] / norm)


def motion(a: np.ndarray, b: np.ndarray) -> list[list[float]]:
    """How the showers moved from image a to image b (bytes of the map): four shifts [cells east, cells north], for
    the south-west, south-east, north-west and north-east quarter of the map. The map lets the shift run on smoothly
    between the middles of the quarters, so a flow that turns over the country is followed. A quarter with hardly
    any rain, or where the two images do not look alike, takes the shift of the whole map; when that is not clear
    either the shift is zero and the map only mixes."""
    fa = np.where(a == MISSING, 0, a).astype(np.float32)
    fb = np.where(b == MISSING, 0, b).astype(np.float32)
    wet = float(((fa > 0) | (fb > 0)).mean())
    # one shower on a dry map still shows how it moves; a few loose wet cells (clutter) do not
    gx, gy, peak = _shift(fa, fb) if wet >= MOTION_MIN_WET / 20 else (0.0, 0.0, 0.0)
    if peak < MOTION_MIN_PEAK:
        gx = gy = 0.0
    out = []
    hy, hx = NY // 2, NX // 2
    for rows in (slice(0, hy), slice(hy, NY)):
        for cols in (slice(0, hx), slice(hx, NX)):
            qa, qb = fa[rows, cols], fb[rows, cols]
            dx, dy = gx, gy
            if peak >= MOTION_MIN_PEAK and float(((qa > 0) | (qb > 0)).mean()) >= MOTION_MIN_WET:
                qx, qy, qp = _shift(qa, qb)
                # a quarter may differ from the whole, but not wildly: a wrong match would tear the picture
                if qp >= MOTION_MIN_PEAK and abs(qx - gx) <= 4 and abs(qy - gy) <= 4:
                    dx, dy = qx, qy
            out.append([round(dx, 2), round(dy, 2)])
    return out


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
        self._motion: dict[tuple, list] = {}              # (what the two images are) -> motion, made once per pair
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
            # how the showers move from every image to the next: once per pair, kept while the pair is there
            names = [('m', e) for e in ends] + [('n', nowcast.issued, t) for t in ntimes]
            frames = [self.frames[e] for e in ends] + nframes
            pairs = list(zip(names, names[1:]))
            self._motion = {k: v for k, v in self._motion.items() if k in set(pairs)}
            for k, (pair, fa, fb) in enumerate(zip(pairs, frames, frames[1:])):
                if pair not in self._motion:
                    self._motion[pair] = motion(fa, fb)
            head = {
                'version': 1, 'nx': NX, 'ny': NY,
                'lat0': round(NL_BOX[0] + 0.5 * (NL_BOX[1] - NL_BOX[0]) / NY, 6), 'lon0': round(NL_BOX[2] + 0.5 * (NL_BOX[3] - NL_BOX[2]) / NX, 6),
                'dlat': round((NL_BOX[1] - NL_BOX[0]) / NY, 6), 'dlon': round((NL_BOX[3] - NL_BOX[2]) / NX, 6),
                'zero': ZERO, 'per_decade': PER_DECADE, 'missing': MISSING, 'unit': 'mm/h', 'step_minutes': 5,
                'observed': [iso(e) for e in ends], 'nowcast': [iso(t) for t in ntimes],
                'nowcast_issued': iso(nowcast.issued) if nowcast else None,
                # per pair of images that follow each other (measured, then nowcast): [[east, north] x 4] in cells, for
                # the quarters SW, SE, NW, NE (see `motion`)
                'motion': [self._motion[p] for p in pairs],
                'attribution': ATTRIBUTION,
            }
            hb = json.dumps(head, separators=(',', ':')).encode()
            return key, MAGIC + len(hb).to_bytes(4, 'little') + hb + b''.join(self.frames[e].tobytes() for e in ends) + b''.join(f.tobytes() for f in nframes)
