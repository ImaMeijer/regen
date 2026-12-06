"""The ECMWF ensemble from ECMWF open data (fase 2): choosing messages from the index, many byte ranges in one
request, cropping the world grid to the Netherlands, and the hourly series in the shape of Open-Meteo. Small GRIB2
messages are made here with ecCodes on a 1 degree world grid; no network."""
import datetime as dt
import json

import numpy as np
import pytest

eccodes = pytest.importorskip('eccodes')

from conftest import AMSTERDAM  # noqa: E402
from regen_backend import ecmwf as ec  # noqa: E402
from regen_backend.harmonie import RunStore  # noqa: E402

UTC = dt.timezone.utc
RUN = dt.datetime(2026, 12, 3, 0, tzinfo=UTC)
PARAM_IDS = {'2t': 167, 'tp': 228, 'tcc': 228164, 'lcc': 3073, 'mcc': 3074, 'hcc': 3075, 'ssrd': 169, '10u': 165, '10v': 166}


def message(param: str, number: int, step: int, value: float) -> bytes:
    h = eccodes.codes_grib_new_from_samples('GRIB2')
    pid = PARAM_IDS[param]
    for k, v in [('productDefinitionTemplateNumber', 11 if param in ('tp', 'ssrd') else 1), ('typeOfLevel', 'surface'),
                 ('paramId', pid), ('perturbationNumber', number), ('numberOfForecastsInEnsemble', 50),
                 ('Ni', 360), ('Nj', 181), ('latitudeOfFirstGridPointInDegrees', 90.0),
                 ('longitudeOfFirstGridPointInDegrees', 180.0), ('latitudeOfLastGridPointInDegrees', -90.0),
                 ('longitudeOfLastGridPointInDegrees', 179.0), ('iDirectionIncrementInDegrees', 1.0),
                 ('jDirectionIncrementInDegrees', 1.0), ('jScansPositively', 0), ('stepUnits', 1)]:
        eccodes.codes_set(h, k, v)
    if param in ('tp', 'ssrd'):
        eccodes.codes_set(h, 'stepRange', f'0-{step}')
    else:
        eccodes.codes_set(h, 'step', step)
    vals = np.full((181, 360), value)
    vals[0, 0] = value + 1   # not a constant field
    eccodes.codes_set_values(h, vals.ravel())
    b = eccodes.codes_get_message(h)
    eccodes.codes_release(h)
    return b


def fake_run(steps, members=(1, 2)):
    """{url: (bytes, index lines)} for a run: per member and step plausible values; plus noise the app does not use."""
    files = {}
    for step in steps:
        parts, lines, off = [], [], 0
        def add(param, number, value, levtype='sfc'):
            nonlocal off
            b = message(param, number, step, value)
            parts.append(b)
            lines.append(json.dumps({'param': param, 'number': str(number), 'type': 'pf', 'levtype': levtype,
                                     'step': str(step), '_offset': off, '_length': len(b)}))
            off += len(b)
        for m in members:
            add('10u', m, -3.0)                    # wind from the east
            add('2t', m, 273.15 + step / 3 + m)    # warms 1 degree per 3 hours
            add('tp', m, 0.001 * step / 3 * m)     # 1 mm (member 1) per 3 hours, summed
            add('ssrd', m, 0.0)
            add('10v', m, 0.0)
            for p, v in (('tcc', 100.0), ('lcc', 80.0), ('mcc', 0.0), ('hcc', 50.0)):
                add(p, m, v)
            add('2t', m, 0.0, levtype='pl')          # an upper-air field with the same name: not taken
        files[ec.run_url(RUN, step, 'grib2')] = b''.join(parts)
        files[ec.run_url(RUN, step, 'index')] = '\n'.join(lines).encode()
    return files


def fake_getter(files, calls):
    def get(url, headers=None):
        calls.append((url, headers))
        body = files[url]
        if not headers or 'Range' not in headers:
            return body, {}
        ranges = [tuple(int(x) for x in r.split('-')) for r in headers['Range'][6:].split(',')]
        if len(ranges) == 1:
            a, b = ranges[0]
            return body[a:b + 1], {'Content-Type': 'application/octet-stream'}
        out = b''
        for a, b in ranges:
            out += (b'--XYZ\r\nContent-Type: application/octet-stream\r\nContent-Range: bytes %d-%d/%d\r\n\r\n' % (a, b, len(body))
                    + body[a:b + 1] + b'\r\n')
        return out + b'--XYZ--\r\n', {'Content-Type': 'multipart/byteranges; boundary=XYZ'}
    return get


def test_select_multipart_and_crop():
    idx = '\n'.join(json.dumps(m) for m in [
        {'param': 'tp', 'levtype': 'sfc', 'type': 'pf', '_offset': 50, '_length': 5},
        {'param': '2t', 'levtype': 'sfc', 'type': 'pf', '_offset': 10, '_length': 5},
        {'param': 'u', 'levtype': 'pl', 'type': 'pf', '_offset': 0, '_length': 5},
        {'param': '2t', 'levtype': 'pl', 'type': 'pf', '_offset': 20, '_length': 5}])
    assert [m['_offset'] for m in ec.select(idx)] == [10, 50]
    body = b'--B\r\nContent-Range: bytes 3-5/9\r\n\r\nabc\r\n--B\r\nContent-Range: bytes 7-8/9\r\n\r\nde\r\n--B--\r\n'
    assert ec.parse_multipart(body, 'multipart/byteranges; boundary=B') == [(3, b'abc'), (7, b'de')]
    c = ec.crop_for(90.0, 180.0, 0.25, 721, 1440)
    assert (c.j0, c.j1, c.i0, c.i1, c.lat0, c.lon0) == (144, 160, 730, 752, 54.0, 2.5)
    assert c.cell(*AMSTERDAM) == (7, 10) and c.cell(48.0, 2.0) is None   # 52,25 N 5,0 E


def test_process_run_and_hourly_series(tmp):
    steps = [24, 27, 30]
    calls = []
    store = RunStore(str(tmp / 'ecmwf'), dt.timedelta(hours=24))
    meta = ec.process_run(RUN, store, getter=fake_getter(fake_run(steps), calls), steps=steps)
    assert meta['members'] == [1, 2] and meta['steps'] == steps and meta['crop']['lat0'] == 54.0
    grib_calls = [c for c in calls if c[0].endswith('.grib2')]
    assert len(grib_calls) == 3, 'one request per step: 18 messages in one Range header'
    d = ec.ensemble_json(store, 52.37, 4.90)
    h = d['hourly']
    assert d['run'] == '2026-12-03T00:00Z' and d['members'] == 2 and d['attribution'].startswith('Bron: ECMWF')
    assert h['time'][0] == '2026-12-04T00:00Z' and h['time'][-1] == '2026-12-04T06:00Z' and len(h['time']) == 7
    assert h['temperature_2m_member01'] == [9.0, 9.3, 9.7, 10.0, 10.3, 10.7, 11.0], 'linear between the steps'
    assert h['temperature_2m_member02'][0] == 10.0
    assert h['precipitation_member01'] == [None, 0.33, 0.33, 0.33, 0.33, 0.33, 0.33], '1 mm per 3 hours, spread evenly'
    assert h['precipitation_member02'][1] == 0.67
    assert h['cloud_cover_member01'][0] == 100 and h['cloud_cover_low_member01'][0] == 80 and h['cloud_cover_high_member01'][0] == 50
    assert h['wind_speed_10m_member01'][0] == pytest.approx(10.8) and h['wind_direction_10m_member01'][0] == 90
    assert h['shortwave_radiation_member01'][1] == 0
    assert ec.ensemble_json(store, 45.0, 1.0) is None
    assert ec.ensemble_json(RunStore(str(tmp / 'leeg'), dt.timedelta(hours=1)), 52.37, 4.9) is None
    # QA-16: the bytes are made once per cell and run, and the API sends them as they are
    b1 = ec.ensemble_body(store, 52.37, 4.90)
    assert ec.ensemble_body(store, 52.36, 4.91) is b1, 'the same cell: the same bytes, not made again'
    from starlette.testclient import TestClient
    from regen_backend.api import create_app
    from regen_backend.store import Store
    r = TestClient(create_app(Store(), model_stores={'ecmwf': store})).get('/v1/ecmwf?lat=52.37&lon=4.90')
    assert r.status_code == 200 and r.headers['content-type'].startswith('application/json')
    assert r.headers['cache-control'] == 'public, max-age=300' and r.headers['access-control-allow-origin'] == '*'
    assert r.json() == d
    assert TestClient(create_app(Store(), model_stores={'ecmwf': store})).get('/v1/ecmwf?lat=45&lon=1').status_code == 404


def test_radiation_keeps_the_share_of_a_clear_sky():
    """Over a 6 hour step at midday the mean is spread by the clear sky: every hour gets the same share of it."""
    run = dt.datetime(2026, 6, 21, 0, tzinfo=UTC)
    steps = [6, 12]
    cs = ec.clear_sky_hours(run, steps, 52.37, 4.9)
    mean_cs = cs[1:].mean()
    vals = np.zeros((len(ec.PARAMS), 2))
    vals[ec.PARAMS.index('2t')] = 290
    vals[ec.PARAMS.index('ssrd'), 1] = 0.5 * mean_cs * 6 * 3600   # half of a clear sky over the step
    _, out = ec.hourly(vals, run, steps, 52.37, 4.9, cs)
    sw = out['shortwave_radiation']
    assert np.allclose(sw[1:] / cs[1:], 0.5)
    assert sw[1:].mean() == pytest.approx(0.5 * mean_cs)


def test_latest_run_takes_the_newest_complete():
    now = dt.datetime(2026, 12, 3, 9, 30, tzinfo=UTC)
    have = {ec.run_url(dt.datetime(2026, 12, 2, 12, tzinfo=UTC), ec.STEPS[-1], 'index')}
    assert ec.latest_run(now, have=lambda u: u in have) == dt.datetime(2026, 12, 2, 12, tzinfo=UTC)
    have.add(ec.run_url(RUN, ec.STEPS[-1], 'index'))
    assert ec.latest_run(now, have=lambda u: u in have) == RUN
    assert ec.latest_run(now, have=lambda u: False) is None
    assert ec.sun_altitude(dt.datetime(2026, 6, 21, 11, 40, tzinfo=UTC), 52.37, 4.9) == pytest.approx(61, abs=0.5)
