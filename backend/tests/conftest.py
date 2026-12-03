"""Builders for small files in the exact structure of the KNMI files (checked against real files of
30 November 2026), so the tests need no network and no downloaded data."""
from __future__ import annotations

import json
import os
import sys

import h5py
import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

AMSTERDAM = (52.37, 4.90)
AMSTERDAM_CELL = (398, 347)  # (row, col) in the real KNMI radar grid


def _geographic(f) -> None:
    g = f.create_group('geographic')
    g.attrs['geo_column_offset'] = np.array([0.0], dtype=np.float32)
    g.attrs['geo_row_offset'] = np.array([3650.0], dtype=np.float32)
    g.attrs['geo_pixel_size_x'] = np.array([1.0], dtype=np.float32)
    g.attrs['geo_pixel_size_y'] = np.array([-1.0], dtype=np.float32)
    g.attrs['geo_number_columns'] = np.array([700], dtype=np.int32)
    g.attrs['geo_number_rows'] = np.array([765], dtype=np.int32)
    g.attrs['geo_dim_pixel'] = np.bytes_('KM,KM')
    g.attrs['geo_pixel_def'] = np.bytes_('LU')
    p = g.create_group('map_projection')
    p.attrs['projection_proj4_params'] = np.bytes_('+proj=stere +lat_0=90 +lon_0=0 +lat_ts=60 +a=6378137 +b=6356752 +x_0=0 +y_0=0 +units=km')


def _precip_image(f, name: str, cells: dict, missing_cells=()) -> h5py.Group:
    img = f.create_group(name)
    img.attrs['image_geo_parameter'] = np.bytes_('PRECIP_[MM]')
    cal = img.create_group('calibration')
    cal.attrs['calibration_formulas'] = np.bytes_('GEO=0.010000*PV+0.000000')
    cal.attrs['calibration_missing_data'] = np.array([65534], dtype=np.int32)
    cal.attrs['calibration_out_of_image'] = np.array([65535], dtype=np.int32)
    data = np.zeros((765, 700), dtype=np.uint16)
    for (r, c), v in cells.items():
        data[r, c] = v
    for r, c in missing_cells:
        data[r, c] = 65534
    img.create_dataset('image_data', data=data, compression='gzip')
    return img


def write_radar(path: str, images: list[tuple[str, dict]], missing_cells=()) -> str:
    """images: [(valid 'DD-MON-YYYY;HH:MM:SS.000', {(row, col): raw value})]; every other pixel is 0."""
    with h5py.File(path, 'w') as f:
        _geographic(f)
        o = f.create_group('overview')
        o.attrs['number_image_groups'] = np.array([len(images)], dtype=np.int32)
        for k, (valid, cells) in enumerate(images, 1):
            _precip_image(f, f'image{k}', cells, missing_cells).attrs['image_datetime_valid'] = np.bytes_(valid)
    return path


def knmi_stamp(t) -> str:
    return t.strftime('%d-%b-%Y;%H:%M:00.000').upper()


def write_rtcor(path: str, end, cells: dict, missing_cells=()) -> str:
    """A measured radar file (nl_rdr_data_rtcor_5m): the 5 minutes ending at `end` (a UTC datetime), raw values in
    hundredths of a mm; every other pixel is 0. Image 2 and 3 (quality, adjustment) are left out: not read."""
    import datetime as dt
    with h5py.File(path, 'w') as f:
        _geographic(f)
        o = f.create_group('overview')
        o.attrs['number_image_groups'] = np.array([1], dtype=np.int32)
        o.attrs['product_datetime_start'] = np.bytes_(knmi_stamp(end - dt.timedelta(minutes=5)))
        o.attrs['product_datetime_end'] = np.bytes_(knmi_stamp(end))
        o.attrs['product_group_name'] = np.bytes_('RAD_NL25_COR_NA')
        _precip_image(f, 'image1', cells, missing_cells)
    return path


def write_observations(path: str, stations: list[dict], end_seconds: float) -> str:
    """stations: dicts with id, name, lat, lon and any of the KNMI variable names (ta, ff, ww, n, vv, ...)."""
    n = len(stations)
    s = h5py.string_dtype()
    with h5py.File(path, 'w') as f:
        f.create_dataset('station', data=np.array([x['id'] for x in stations], dtype=object), dtype=s)
        f.create_dataset('stationname', data=np.array([x['name'] for x in stations], dtype=object), dtype=s)
        f.create_dataset('lat', data=np.array([x['lat'] for x in stations], dtype=np.float64))
        f.create_dataset('lon', data=np.array([x['lon'] for x in stations], dtype=np.float64))
        f.create_dataset('time', data=np.array([end_seconds], dtype=np.float64))
        for var in ('ta', 'tn', 'tx', 'td', 'rh', 'pp', 'ff', 'dd', 'fx', 'vv', 'ww', 'n', 'qg', 'ss', 'rg', 'dr'):
            col = np.full((n, 1), np.nan)
            for i, x in enumerate(stations):
                if var in x:
                    col[i, 0] = x[var]
            f.create_dataset(var, data=col)
    return path


def square(lat: float, lon: float, d: float) -> list:
    return [[lon - d, lat - d], [lon + d, lat - d], [lon + d, lat + d], [lon - d, lat + d], [lon - d, lat - d]]


def write_warnings(path: str, generated_at: str, warnings: list[dict]) -> str:
    doc = {'metadata': {'schema_version': '0.7', 'generated_at': generated_at, 'domain': 'public'},
           'num_warning_sets': len(warnings), 'num_warnings': len(warnings), 'warnings': warnings}
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(doc, f)
    return path


def fog_warning(parts: list[dict], status='active') -> dict:
    return {'domain': 'public', 'phenomenon': 'fog', 'warning_type': 'warning', 'status': status,
            'operational_status': 'Actual', 'onset': '2026-11-29T18:00:00Z', 'expires': '2026-11-30T09:00:00Z',
            'texts': {'nl': {'headline': 'Plaatselijk dichte mist.', 'description': 'Mist, plaatselijk dicht.'}},
            'parts': parts}


def fog_part(polygons: list, color='yellow', onset='2026-11-29T18:00:00Z', expires='2026-11-30T09:00:00Z', status='active') -> dict:
    return {'severity': 'Moderate', 'color': color, 'status': status, 'onset': onset, 'expires': expires,
            'area': {'type': 'MultiPolygon', 'coordinates': polygons},
            'area_description': {'nl': 'West-Nederland'},
            'guidance': {'nl': {'impact': 'Vertraging op de weg.', 'instruction': 'Rijd langzamer.'}},
            'probability_percentage_range': '60-90'}


@pytest.fixture
def tmp(tmp_path):
    return tmp_path
