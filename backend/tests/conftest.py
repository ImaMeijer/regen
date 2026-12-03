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


# ---------------------------------------------------------------- GRIB1 and HARMONIE tars (fase 2)
def ibm_bytes(x: float, up: bool) -> bytes:
    """IBM float, rounded so that the decoded value is <= x when up is False for positive x (and >= for negative,
    by rounding the magnitude up): the reference value must not exceed the smallest value."""
    import math
    if x == 0:
        return b'\0\0\0\0'
    sign = 0x80 if x < 0 else 0
    a, e = abs(x), 64
    while a >= 1:
        a /= 16
        e += 1
    while a < 1 / 16:
        a *= 16
        e -= 1
    m = math.ceil(a * (1 << 24)) if up else math.floor(a * (1 << 24))
    if m >= 1 << 24:
        m >>= 4
        e += 1
    return bytes([sign | e]) + m.to_bytes(3, 'big')


def grib1(values, param, ltype=105, level=0, tri=0, p1=0, p2=0, la1=50.0, lo1=2.0, di=0.5, dj=0.5, nbits=16, D=0,
          bitmap=None, table=253) -> bytes:
    """One GRIB1 message, simple packing on a regular lat-lon grid; values (nj, ni) with row 0 at la1 (south)."""
    import math
    import struct
    v = np.asarray(values, dtype=np.float64)
    nj, ni = v.shape
    flat = v.ravel()
    if bitmap is not None:
        bm = np.asarray(bitmap, bool).ravel()
        flat = flat[bm]
    scaled = flat * 10.0 ** D
    lo = float(scaled.min()) if scaled.size else 0.0
    from regen_backend.grib1 import ibm_float
    rb = ibm_bytes(lo, up=lo < 0)
    R = ibm_float(rb)
    span = float(scaled.max() - R) if scaled.size else 0.0
    E = 0 if nbits == 0 or span == 0 else math.ceil(math.log2(span / (2 ** nbits - 1)))
    if nbits:
        x = np.round((scaled - R) / 2.0 ** E).astype(np.uint64)
        bits = ((x[:, None] >> np.arange(nbits - 1, -1, -1, dtype=np.uint64)) & 1).astype(np.uint8).ravel()
        data = np.packbits(bits).tobytes()
        unused = (8 - (len(bits) % 8)) % 8
    else:
        data, unused = b'', 0
    s16 = lambda n: (abs(n) | (0x8000 if n < 0 else 0)).to_bytes(2, 'big')  # noqa: E731
    s24 = lambda n: (abs(n) | (0x800000 if n < 0 else 0)).to_bytes(3, 'big')  # noqa: E731
    flag = 0x80 | (0x40 if bitmap is not None else 0)
    pds = bytearray(28)
    pds[0:3] = (28).to_bytes(3, 'big')
    pds[3], pds[4], pds[5], pds[6], pds[7], pds[8], pds[9] = table, 96, 1, 255, flag, param, ltype
    pds[10:12] = level.to_bytes(2, 'big')
    pds[12:17] = bytes([26, 12, 3, 13, 0])
    pds[17], pds[18], pds[19], pds[20] = 1, p1, p2, tri
    pds[24] = 21
    pds[26:28] = s16(D)
    gds = bytearray(32)
    gds[0:3] = (32).to_bytes(3, 'big')
    gds[3], gds[4], gds[5] = 0, 255, 0
    gds[6:8], gds[8:10] = ni.to_bytes(2, 'big'), nj.to_bytes(2, 'big')
    gds[10:13], gds[13:16] = s24(round(la1 * 1000)), s24(round(lo1 * 1000))
    gds[16] = 0x80
    gds[17:20], gds[20:23] = s24(round((la1 + (nj - 1) * dj) * 1000)), s24(round((lo1 + (ni - 1) * di) * 1000))
    gds[23:25], gds[25:27] = round(di * 1000).to_bytes(2, 'big'), round(dj * 1000).to_bytes(2, 'big')
    gds[27] = 0x40
    bms = b''
    if bitmap is not None:
        b = np.packbits(np.asarray(bitmap, bool).ravel().astype(np.uint8)).tobytes()
        bms = (6 + len(b)).to_bytes(3, 'big') + bytes([0, 0, 0]) + b
    bds = bytearray(11)
    bds[0:3] = (11 + len(data)).to_bytes(3, 'big')
    bds[3] = unused
    bds[4:6] = s16(E)
    bds[6:10] = rb
    bds[10] = nbits
    body = bytes(pds) + bytes(gds) + bms + bytes(bds) + data + b'7777'
    return b'GRIB' + (8 + len(body)).to_bytes(3, 'big') + b'\x01' + body


def harmonie_tar(path, run, steps: dict, member_steps: dict | None = None) -> str:
    """A KNMI HARMONIE tar: steps {step: [grib bytes]} as the deterministic files, or member_steps {member: {step:
    [grib bytes]}} as ensemble files; run a UTC datetime."""
    import io
    import tarfile
    with tarfile.open(path, 'w') as tf:
        def add(name, parts):
            data = b''.join(parts)
            ti = tarfile.TarInfo(name)
            ti.size = len(data)
            tf.addfile(ti, io.BytesIO(data))
        stamp = run.strftime('%Y%m%d%H%M')
        for s, parts in (steps or {}).items():
            add(f'HA43_N20_{stamp}_{s:03d}00_GB', parts)
        for m, per in (member_steps or {}).items():
            for s, parts in per.items():
                add(f'harm43_v1_ned_uwcw_meteo_{m:03d}_{stamp}_{s:03d}00_GB', parts)
    return path
