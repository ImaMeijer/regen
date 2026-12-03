"""KNMI radar nowcast (dataset radar_forecast 2.0, files RAD_NL25_RAC_FM_YYYYMMDDHHMM.h5).

One file holds 25 images on the same 1 km grid: image1 is the latest observed 5-minute accumulation, image2 to
image25 the pySTEPS nowcast up to two hours ahead. Each image is the precipitation sum in mm over the 5 minutes
that END at its image_datetime_valid (UTC); the app works with slots that START at t, so a slot starts 5
minutes before the valid time. Intensity in mm/h = sum over 5 minutes x 12."""
from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass

import h5py
import numpy as np

from .geo import PolarStereographic, parse_proj4

STEP = dt.timedelta(minutes=5)
_MONTHS = {m: i for i, m in enumerate(['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'], 1)}


def _text(v) -> str:
    if isinstance(v, bytes):
        return v.decode()
    if isinstance(v, np.ndarray):
        return _text(v.ravel()[0])
    return str(v)


def _num(v) -> float:
    return float(np.asarray(v).ravel()[0])


def parse_knmi_time(s: str) -> dt.datetime:
    """'30-NOV-2026;16:35:00.000' (UTC) -> aware datetime."""
    day, mon, rest = s.split('-', 2)
    year, clock = rest.split(';')
    hh, mm, ss = clock.split(':')
    return dt.datetime(int(year), _MONTHS[mon.upper()], int(day), int(hh), int(mm), int(float(ss)), tzinfo=dt.timezone.utc)


@dataclass
class Grid:
    proj: PolarStereographic
    col_offset: float
    row_offset: float
    px: float
    py: float
    ncols: int
    nrows: int

    def cell(self, lat: float, lon: float) -> tuple[int, int] | None:
        """(row, col) of the pixel holding the point, None outside the grid. Pixel coordinates refer to the
        upper-left corner (geo_pixel_def LU): x = (col + col_offset) * px, y = (row + row_offset) * py."""
        x, y = self.proj.forward(lat, lon)
        col = math.floor(x / self.px - self.col_offset)
        row = math.floor(y / self.py - self.row_offset)
        if 0 <= col < self.ncols and 0 <= row < self.nrows:
            return row, col
        return None


@dataclass
class Nowcast:
    issued: dt.datetime          # valid time of image1 (the latest radar image)
    valid: list[dt.datetime]     # end of each 5-minute slot
    mm: np.ndarray               # (steps, rows, cols) float32, mm per 5 minutes, NaN = missing
    grid: Grid
    filename: str

    def point(self, lat: float, lon: float) -> list[dict] | None:
        """Slots for a point: [{'start': datetime, 'mmh': float|None}], None outside the radar grid."""
        rc = self.grid.cell(lat, lon)
        if rc is None:
            return None
        row, col = rc
        out = []
        for k, end in enumerate(self.valid):
            v = float(self.mm[k, row, col])
            out.append({'start': end - STEP, 'mmh': None if math.isnan(v) else round(v * 12, 2)})
        return out


def read_grid(f: h5py.File) -> Grid:
    g = f['geographic']
    p = parse_proj4(_text(g['map_projection'].attrs['projection_proj4_params']))
    if p.get('proj') != 'stere' or float(p.get('lat_0', 0)) != 90:
        raise ValueError(f'onverwachte radarprojectie: {p}')
    if _text(g.attrs['geo_dim_pixel']).upper() != 'KM,KM':
        raise ValueError('radarrooster niet in km')
    # +a and +b are always metres in proj4; +units=km only sets the output unit, so work in km
    proj = PolarStereographic(float(p['a']) / 1000, float(p['b']) / 1000, float(p['lat_ts']), float(p.get('lon_0', 0)))
    return Grid(proj, _num(g.attrs['geo_column_offset']), _num(g.attrs['geo_row_offset']),
                _num(g.attrs['geo_pixel_size_x']), _num(g.attrs['geo_pixel_size_y']),
                int(_num(g.attrs['geo_number_columns'])), int(_num(g.attrs['geo_number_rows'])))


def _calibration(img) -> tuple[float, float, set[int]]:
    """(gain, offset, raw values that mean missing or outside the image) of an image group."""
    cal = img['calibration']
    formula = _text(cal.attrs['calibration_formulas'])  # 'GEO=0.010000*PV+0.000000'
    gain, offset = (float(x) for x in formula.split('=')[1].replace('*PV', '').split('+'))
    return gain, offset, {int(_num(cal.attrs['calibration_missing_data'])), int(_num(cal.attrs['calibration_out_of_image']))}


# A five-minute sum above this (50 mm, 600 mm/h) is no rain but a radar artefact; capping it also keeps an hour's sum
# of twelve images inside uint16 (history.py stores hundredths of a mm).
MAX_CENTI_MM = 5000


@dataclass
class RadarImage:
    """One measured five-minute radar image (dataset nl_rdr_data_rtcor_5m 1.0, files RAD_NL25_RAC_RT_YYYYMMDDHHMM.h5):
    the precipitation sum over the 5 minutes that END at `end`, corrected with rain gauges, on the nowcast grid."""
    end: dt.datetime
    centi_mm: np.ndarray         # (rows, cols) uint16, hundredths of a mm in the 5 minutes; 0 where bad
    bad: np.ndarray              # (rows, cols) bool, missing or outside the radar image
    grid: Grid
    filename: str


def read_rtcor(path: str, filename: str | None = None) -> RadarImage:
    with h5py.File(path, 'r') as f:
        grid = read_grid(f)
        end = parse_knmi_time(_text(f['overview'].attrs['product_datetime_end']))
        img = f['image1']
        unit = _text(img.attrs['image_geo_parameter'])
        if unit != 'PRECIP_[MM]':
            raise ValueError(f'image1: onverwachte grootheid {unit}')
        gain, offset, bad_values = _calibration(img)
        raw = img['image_data'][:]
    if raw.shape != (grid.nrows, grid.ncols):
        raise ValueError(f'image1: vorm {raw.shape} past niet bij het rooster')
    bad = np.isin(raw, list(bad_values))
    centi = np.rint((raw.astype(np.float32) * gain + offset) * 100)
    centi[bad] = 0
    centi = np.clip(centi, 0, MAX_CENTI_MM).astype(np.uint16)
    return RadarImage(end, centi, bad, grid, filename or path.replace('\\', '/').split('/')[-1])


def read_nowcast(path: str, filename: str | None = None) -> Nowcast:
    with h5py.File(path, 'r') as f:
        grid = read_grid(f)
        n = int(_num(f['overview'].attrs['number_image_groups']))
        valid, layers = [], []
        for k in range(1, n + 1):
            img = f[f'image{k}']
            unit = _text(img.attrs['image_geo_parameter'])
            if unit != 'PRECIP_[MM]':
                raise ValueError(f'image{k}: onverwachte grootheid {unit}')
            gain, offset, bad_values = _calibration(img)
            raw = img['image_data'][:]
            mm = raw.astype(np.float32) * gain + offset
            mm[np.isin(raw, list(bad_values))] = np.nan
            if mm.shape != (grid.nrows, grid.ncols):
                raise ValueError(f'image{k}: vorm {mm.shape} past niet bij het rooster')
            layers.append(mm)
            valid.append(parse_knmi_time(_text(img.attrs['image_datetime_valid'])))
    order = np.argsort([v.timestamp() for v in valid])
    valid = [valid[i] for i in order]
    return Nowcast(valid[0], valid, np.stack([layers[i] for i in order]), grid, filename or path.replace('\\', '/').split('/')[-1])
