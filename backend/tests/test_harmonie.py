"""HARMONIE on the server (fase 2): the GRIB1 reader, processing a run and an ensemble file, the point series in the
shape of Open-Meteo, the model worker and the endpoints. Without network: small GRIB1 files are made here."""
import datetime as dt
import json
import os

import numpy as np
import pytest
from starlette.testclient import TestClient

import sqlite3

from conftest import AMSTERDAM, grib1, harmonie_tar, write_observations
from regen_backend.history import ObsHistory
from regen_backend.observations import read_observations
from regen_backend import harmonie as hm
from regen_backend.api import create_app
from regen_backend.config import Settings
from regen_backend.grib1 import ibm_float, messages
from regen_backend.models import SOURCES, ModelWorker, run_of
from regen_backend.store import Store

UTC = dt.timezone.utc
RUN = dt.datetime(2026, 12, 3, 13, tzinfo=UTC)
NJ, NI = 9, 13          # 50..54 N, 2..8 E in steps of 0,5 degree
AMS = (5, 6)            # (row, col) of Amsterdam in that grid: 52,5 N, 5,0 E


def field(v):
    return np.full((NJ, NI), float(v))


# ---------------------------------------------------------------- GRIB1
def test_grib1_roundtrip_bits_bitmap_and_constants():
    rng = np.random.default_rng(1)
    v = rng.uniform(-30, 40, (NJ, NI))
    for nbits, tol in ((16, 0.002), (24, 1e-5), (12, 0.02)):
        (m,) = list(messages(grib1(v, 11, level=2, nbits=nbits)))
        assert m.key == (11, 105, 2, 0) and m.grid.ni == NI and m.grid.nj == NJ and m.grid.dj == 0.5
        assert np.allclose(m.values(), v, atol=tol)
    bm = rng.uniform(size=(NJ, NI)) > 0.3
    (m,) = list(messages(grib1(v, 66, bitmap=bm)))
    out = m.values()
    assert np.isnan(out[~bm]).all() and np.allclose(out[bm], v[bm], atol=0.002)
    (m,) = list(messages(grib1(field(0), 201, tri=4, nbits=0)))   # graupel: a constant field, 0 bits
    assert (m.values() == 0).all()
    two = grib1(field(1), 71) + b'junk' + grib1(field(2), 73)
    assert [m.param for m in messages(two)] == [71, 73]
    assert ibm_float(bytes([0xC2, 0x76, 0xA0, 0x00])) == pytest.approx(-118.625)   # the textbook example


# ---------------------------------------------------------------- one deterministic run
def det_step(s, temp_c=8.0, acc_mm=0.0, rad_j=0.0, u=-4.0, v=0.0):
    k = lambda key, val, **kw: grib1(field(val), key[0], ltype=key[1], level=key[2], tri=key[3], **kw)  # noqa: E731
    return [k(hm.T2, temp_c + 273.15), k(hm.RH2, 0.9), k(hm.U10, u), k(hm.V10, v), k(hm.GU10, u * 2, p1=max(s - 1, 0), p2=s),
            k(hm.GV10, 0), k(hm.TCC, 1.0), k(hm.LCC, 0.75), k(hm.MCC, 0.0), k(hm.HCC, 0.5), k(hm.VIS, 800),
            k(hm.PACC, acc_mm, p2=s), k(hm.RAIN, acc_mm, p2=s), k(hm.SNOW, 0, p2=s, nbits=0), k(hm.GRAUPEL, 0, p2=s, nbits=0),
            k(hm.RAD, rad_j, p2=s, nbits=24),
            grib1(field(1000), 1, ltype=103)]   # something the app does not use


def det_run(tmp, run=RUN, steps=4, warm=0.0):
    acc = [0.0, 0.0, 0.4, 1.4, 1.4, 1.5][:steps]
    rad = [0, 3600 * 100, 3600 * 250, 3600 * 250, 3600 * 250, 3600 * 250][:steps]
    return harmonie_tar(str(tmp / f'HARM43_V1_P1_{run:%Y%m%d%H}.tar'), run,
                        {s: det_step(s, temp_c=8.0 + s + warm, acc_mm=acc[s], rad_j=rad[s]) for s in range(steps)})


def test_process_deterministic_and_point_series(tmp):
    store = hm.RunStore(str(tmp / 'harmonie'), dt.timedelta(hours=30))
    with open(det_run(tmp), 'rb') as f:
        meta = hm.process_deterministic(f, store, 'x.tar')
    assert meta['steps'] == 4 and meta['crop']['lat0'] == 50.0 and meta['crop']['lon0'] == 2.5
    d = hm.forecast_json(store, *AMSTERDAM, now=RUN + dt.timedelta(hours=1, minutes=10), past_hours=2)
    h = d['hourly']
    assert h['time'] == ['2026-12-03T12:00Z', '2026-12-03T13:00Z', '2026-12-03T14:00Z', '2026-12-03T15:00Z', '2026-12-03T16:00Z']
    g = lambda f: h[f'{f}_{hm.MODEL_ID}']  # noqa: E731
    assert g('temperature_2m') == [None, None, 9.0, 10.0, 11.0], 'step 0 is never used: the hour comes from a run before it'
    assert g('precipitation') == [None, None, 0.0, 0.4, 1.0]          # in the hour BEFORE each time, in tenths of a mm
    assert g('rain') == g('precipitation') and g('snowfall') == [None, None, 0.0, 0.0, 0.0]
    assert g('shortwave_radiation') == [None, None, 100, 150, 0]       # mean W/m2 of the hour before
    assert g('wind_speed_10m')[2] == pytest.approx(14.4) and g('wind_direction_10m')[2] == 90   # from the east
    assert g('wind_gusts_10m')[2] == pytest.approx(28.8)
    assert (g('cloud_cover')[2], g('cloud_cover_low')[2], g('cloud_cover_high')[2]) == (100, 75, 50)
    assert g('visibility')[2] == 800 and g('relative_humidity_2m')[2] == 90
    assert g('apparent_temperature')[2] == pytest.approx(13.12 + 0.6215 * 9 - 11.37 * 14.4 ** 0.16 + 0.3965 * 9 * 14.4 ** 0.16, abs=0.06)
    assert d['run'] == '2026-12-03T13:00Z' and d['latitude'] == 52.5 and d['longitude'] == 5.0
    assert hm.forecast_json(store, 48.0, 2.0, RUN) is None    # outside the box


def test_newer_run_takes_over_and_old_runs_go(tmp):
    store = hm.RunStore(str(tmp / 'harmonie'), dt.timedelta(hours=30))
    for run, warm in ((RUN, 0.0), (RUN + dt.timedelta(hours=1), 100.0)):
        with open(det_run(tmp, run, warm=warm), 'rb') as f:
            hm.process_deterministic(f, store)
    d = hm.forecast_json(store, *AMSTERDAM, now=RUN + dt.timedelta(hours=2), past_hours=1)
    t = d['hourly'][f'temperature_2m_{hm.MODEL_ID}']
    # 14:00 from the 13:00 run (step 1); 15:00 and later from the 14:00 run
    assert d['hourly']['time'][:3] == ['2026-12-03T14:00Z', '2026-12-03T15:00Z', '2026-12-03T16:00Z']
    assert t[:3] == [9.0, 109.0, 110.0] and d['runs_used'] == ['2026-12-03T13:00Z', '2026-12-03T14:00Z']
    with open(det_run(tmp, RUN + dt.timedelta(hours=40)), 'rb') as f:
        hm.process_deterministic(f, store)
    assert [m['name'] for m in store.index(force=True)] == ['2026120505'], 'runs older than 30 hours go'


# ---------------------------------------------------------------- the ensemble
def eps_step(s, member, temp_c, acc_mm):
    k = lambda key, val, **kw: grib1(field(val), key[0], ltype=key[1], level=key[2], tri=key[3], **kw)  # noqa: E731
    return [k(hm.T2, temp_c + 273.15), k(hm.U10, 3.0), k(hm.V10, 4.0), k(hm.TCC, 0.5),
            k(hm.RAIN, acc_mm, p2=s), k(hm.SNOW, 0, p2=s, nbits=0), k(hm.GRAUPEL, 0, p2=s, nbits=0)]


def eps_file(tmp, run, members=(0, 6, 7), steps=4):
    per = {m: {s: eps_step(s, m, temp_c=5 + m + s, acc_mm=0.5 * s * (m > 0)) for s in range(steps)} for m in members}
    return harmonie_tar(str(tmp / f'harm43_v1_P2a_{run:%Y%m%d%H}.tar'), run, None, per)


def test_ensemble_lagged_members_and_measured_past(tmp):
    store = hm.RunStore(str(tmp / 'eps'), dt.timedelta(hours=7))
    r2 = RUN + dt.timedelta(hours=1)
    for run, members in ((RUN, (0, 1, 2)), (r2, (0, 6, 7))):
        with open(eps_file(tmp, run, members), 'rb') as f:
            meta = hm.process_ensemble(f, store)
    assert meta['members'] == [0, 6, 7]
    now = r2 + dt.timedelta(minutes=30)
    measured = {r2: 0.3}  # radar: 0,3 mm in 13:00-14:00
    d = hm.ensemble_json(store, *AMSTERDAM, now=now, measured_mm=measured, past_hours=1, min_members=4)
    h = d['hourly']
    assert d['members'] == 5, 'one control (the newest) and the perturbed members of both files'
    assert h['time'] == ['2026-12-03T13:00Z', '2026-12-03T14:00Z', '2026-12-03T15:00Z', '2026-12-03T16:00Z'], \
        'up to where every member still has a value (the older file ends at 16:00)'
    keys = [k for k in h if k.startswith('temperature_2m')]
    assert keys == ['temperature_2m', 'temperature_2m_member01', 'temperature_2m_member02', 'temperature_2m_member03', 'temperature_2m_member04']
    assert h['temperature_2m'] == [None, None, 6.0, 7.0], 'control of the 14:00 run, from its step 1'
    assert h['temperature_2m_member01'] == [None, None, 12.0, 13.0], 'member 6 of the newest file first'
    assert h['temperature_2m_member03'] == [None, 7.0, 8.0, 9.0], 'member 1 of the 13:00 run'
    assert all(h[k][1] == 0.3 for k in h if k.startswith('precipitation')), 'the hour that passed: the radar, for all'
    assert h['precipitation_member03'][2:] == [0.5, 0.5]
    assert hm.EPS_DECIMALS['precipitation'] == 2 and hm.DECIMALS['precipitation'] == 1,         'the ensemble in hundredths and the run in tenths, as Open-Meteo gave them'
    assert h['wind_speed_10m_member01'][2] == pytest.approx(18.0) and h['cloud_cover'][2] == 50


# ---------------------------------------------------------------- the worker and the endpoints
class FakeClient:
    def __init__(self, files):
        self.files, self.opened = files, []

    def latest(self, dataset, version, count=1, suffix=None):
        return sorted((n for n in self.files if dataset.endswith('p1') == n.startswith('HARM43')), reverse=True)[:count]

    def open_stream(self, dataset, version, filename, timeout=120):
        self.opened.append(filename)
        return open(self.files[filename], 'rb')


def test_worker_catches_up_once_and_skips_what_it_has(tmp):
    now = RUN + dt.timedelta(hours=28, minutes=20)
    runs = [RUN + dt.timedelta(hours=k) for k in range(0, 27)]
    files = {}
    for r in runs[:1] + runs[-2:]:
        df = det_run(tmp, r)
        files[os.path.basename(df)] = df
    ef = eps_file(tmp, runs[-1], members=(0, 6, 7, 8, 9, 10))
    files[os.path.basename(ef)] = ef
    s = Settings(api_key='x', notify_key='', mqtt_client_id='x', data_dir=str(tmp / 'data'))
    ObsHistory(os.path.join(s.data_dir, 'metingen.sqlite')).add(read_observations(write_observations(
        str(tmp / 'o.nc'), [{'id': '06240', 'name': 'Schiphol', 'lat': 52.3172, 'lon': 4.7897, 'ta': 5.0}],
        (RUN - dt.datetime(1950, 1, 1, tzinfo=UTC)).total_seconds())))
    w = ModelWorker(s, client=FakeClient(files), wait=0)
    queued = w.catch_up(now)
    assert queued == ['HARM43_V1_P1_2026120415.tar', 'HARM43_V1_P1_2026120414.tar', 'HARM43_V1_P1_2026120313.tar',
                      'harm43_v1_P2a_2026120415.tar'], 'the two newest runs, one of a day ago, and the ensemble'
    while not w.jobs.empty():
        w.handle(*w.jobs.get())
    assert len(w.stores['harmonie'].index(force=True)) == 3 and len(w.stores['harmonie_eps'].index(force=True)) == 1
    # every run is also kept on the stations (verification.py), for checking it later
    db = sqlite3.connect(os.path.join(s.data_dir, 'modelruns.sqlite'))
    assert db.execute('SELECT count(*) FROM harmonie').fetchone()[0] == 3 * 4, '3 runs x 4 steps on 1 station'
    row = db.execute('SELECT step, temperature_2m, precipitation, wind_direction_10m FROM harmonie WHERE run = ? AND step = 3',
                     (int(runs[-1].timestamp()),)).fetchone()
    assert row == (3, 11.0, 1.0, 90.0)
    eps = db.execute('SELECT members, prob_rain, temp_p50 FROM harmonie_eps ORDER BY valid').fetchall()
    assert eps == [(5, 1.0, 14.0), (5, 1.0, 15.0), (5, 1.0, 16.0)], 'the 5 perturbed members of the one file, steps 1-3'
    db.close()
    assert w.catch_up(now) == [] and w.handle(SOURCES[0], 'HARM43_V1_P1_2026120415.tar') is None, 'never twice'
    assert run_of('harm43_v1_P2a_2026120313.tar') == RUN and run_of('iets.tar') is None
    # the endpoints read what the worker wrote
    app = create_app(Store(), model_stores=w.stores)
    with TestClient(app) as c:
        r = c.get('/v1/forecast', params={'lat': AMSTERDAM[0], 'lon': AMSTERDAM[1]})
        assert r.status_code == 200 and 'max-age=300' in r.headers['cache-control']
        body = r.json()
        assert body['attribution'].startswith('Bron: KNMI') and body['run'] == '2026-12-04T15:00Z'
        assert c.get('/v1/forecast', params={'lat': 45, 'lon': 1}).status_code == 404
        assert c.get('/v1/ensemble', params={'lat': AMSTERDAM[0], 'lon': AMSTERDAM[1]}).status_code == 200
        assert c.get('/v1/forecast', params={'lat': 'x', 'lon': 1}).status_code == 400
        assert c.get('/health').json()['models']['harmonie']['runs'] == 3
    empty = create_app(Store(), model_stores={k: hm.RunStore(str(tmp / 'leeg' / k), dt.timedelta(hours=1)) for k in w.stores})
    with TestClient(empty) as c:
        assert c.get('/v1/forecast', params={'lat': 52, 'lon': 5}).status_code == 503


def test_a_failing_file_is_given_up_also_across_restarts(tmp):
    """3 December: the worker was killed (out of memory) on one ensemble file and restarted 41 times, downloading it
    again each time. Attempts are now counted on disk before each try, so a crash counts too."""
    class Broken:
        opened = []

        def open_stream(self, dataset, version, filename, timeout=120):
            self.opened.append(filename)
            raise OSError('verbinding weg')

    s = Settings(api_key='x', notify_key='', mqtt_client_id='x', data_dir=str(tmp / 'data'))
    name = 'harm43_v1_P2a_2026120314.tar'
    w = ModelWorker(s, client=Broken(), retries=2, wait=0)
    assert w.handle(SOURCES[1], name) is None and len(Broken.opened) == 2 and w.tries()[name] == 2
    w._set_tries(name, 3)   # as if it crashed once more halfway
    again = ModelWorker(s, client=Broken(), retries=2, wait=0)   # a restart
    assert again.handle(SOURCES[1], name) is None and len(Broken.opened) == 3, 'one last try, then never again'
    assert again.given_up(name) and not again.wanted(SOURCES[1], name)
    assert again.handle(SOURCES[1], name) is None and len(Broken.opened) == 3


def test_ensemble_runs_on_while_15_members_are_left(tmp):
    """v50: the lagged set reaches as far as 15 perturbed members do (the 3 newest files), not only as far as all 30."""
    store = hm.RunStore(str(tmp / 'eps'), dt.timedelta(hours=7))
    for k in range(6):   # 6 hourly files of 5 members, 4 steps each (0..3 h)
        run = RUN + dt.timedelta(hours=k)
        with open(eps_file(tmp, run, (0, *range(1 + 5 * k, 6 + 5 * k))), 'rb') as f:
            hm.process_ensemble(f, store)
    newest = RUN + dt.timedelta(hours=5)
    d = hm.ensemble_json(store, *AMSTERDAM, now=newest + dt.timedelta(minutes=30), past_hours=0)
    h = d['hourly']
    assert d['members'] == 31 and h['time'][-1] == iso(newest + dt.timedelta(hours=1)),         'the 3rd newest file (run 3 hours earlier) ends 2 hours after the newest run starts: 1 hour after now'
    nn = lambda i: sum(h[k][i] is not None for k in h if k.startswith('temperature_2m_member'))  # noqa: E731
    assert all(nn(i) >= 15 for i in range(len(h['time']))) and nn(-1) == 15, 'never fewer than 15 members, 15 at the end'
    full = hm.ensemble_json(store, *AMSTERDAM, now=newest + dt.timedelta(minutes=30), past_hours=5, min_members=30)
    assert full['hourly']['time'][-1] == iso(newest - dt.timedelta(hours=2)), 'with all 30: only as far as the oldest file'


def iso(t):
    return hm.iso_hour(t)


# ---------------------------------------------------------------- the wind field for the map
def wind_parts(raw: bytes):
    n = int.from_bytes(raw[4:8], 'little')
    head = json.loads(raw[8:8 + n])
    a = np.frombuffer(raw[8 + n:], dtype=np.int8).reshape(len(head['times']), 2, head['ny'], head['nx'])
    return head, a


def wind_run(tmp, run, u, v, steps=4):
    """A run whose wind at 10 m is the arrays u and v (m/s, the whole test grid) at every step."""
    def parts(s):
        p = det_step(s)
        p[2] = grib1(np.asarray(u, float), hm.U10[0], ltype=hm.U10[1], level=hm.U10[2], tri=hm.U10[3])
        p[3] = grib1(np.asarray(v, float), hm.V10[0], ltype=hm.V10[1], level=hm.V10[2], tri=hm.V10[3])
        return p
    return harmonie_tar(str(tmp / f'HARM43_V1_P1_{run:%Y%m%d%H}.tar'), run, {s: parts(s) for s in range(steps)})


def test_windfield_is_the_box_per_hour_as_int8(tmp):
    store = hm.RunStore(str(tmp / 'harmonie'), dt.timedelta(hours=30))
    assert hm.windfield(store, RUN) is None, 'no run yet'
    with open(det_run(tmp, steps=6), 'rb') as f:   # 4 m/s from the east everywhere: u = -4, v = 0
        hm.process_deterministic(f, store)
    key, raw = hm.windfield(store, RUN + dt.timedelta(hours=1, minutes=10))
    assert raw[:4] == b'RGW1'
    head, a = wind_parts(raw)
    # the current hour up to the end of the run; step 0 is never used
    assert head['times'] == [iso(RUN + dt.timedelta(hours=k)) for k in range(1, 6)]
    assert head['run'] == '2026-12-03T13:00Z' and head['runs_used'] == ['2026-12-03T13:00Z']
    # the box of the test grid is 9 rows x 12 columns of 0,5 degree: 4 x 6 cells of 2 x 2, the odd row left out
    assert (head['ny'], head['nx'], head['dlat'], head['dlon']) == (4, 6, 1.0, 1.0)
    assert (head['lat0'], head['lon0']) == (50.25, 2.75), 'the middle of the first cell'
    assert (head['scale'], head['missing'], head['layers'], head['unit']) == (0.25, -128, ['u', 'v'], 'm/s')
    assert 'KNMI' in head['attribution']
    assert (a[:, 0] == -16).all() and (a[:, 1] == 0).all()
    # the same number as the point series: 14,4 km/h from 90 degrees
    d = hm.forecast_json(store, *AMSTERDAM, now=RUN + dt.timedelta(hours=1, minutes=10), past_hours=0)
    u, v = a[0, :, 2, 2] * head['scale']
    assert np.hypot(u, v) * 3.6 == pytest.approx(d['hourly'][f'wind_speed_10m_{hm.MODEL_ID}'][0])
    assert np.degrees(np.arctan2(-u, -v)) % 360 == d['hourly'][f'wind_direction_10m_{hm.MODEL_ID}'][0]
    # nothing changed: no bytes made again; a new hour is a new key
    assert hm.windfield(store, RUN + dt.timedelta(hours=1, minutes=50), have=key) == (key, None)
    key2, raw2 = hm.windfield(store, RUN + dt.timedelta(hours=2), have=key)
    assert key2 != key and wind_parts(raw2)[0]['times'][0] == iso(RUN + dt.timedelta(hours=2))
    assert hm.windfield(store, RUN + dt.timedelta(hours=9)) is None, 'the run does not reach this hour'


def test_windfield_means_cells_clips_and_takes_the_hour_from_the_right_run(tmp):
    store = hm.RunStore(str(tmp / 'harmonie'), dt.timedelta(hours=30))
    cols = np.tile(np.arange(NI, dtype=float), (NJ, 1))        # u = the number of the column, in m/s
    with open(wind_run(tmp, RUN, cols, np.full((NJ, NI), 40.0)), 'rb') as f:
        hm.process_deterministic(f, store)
    head, a = wind_parts(hm.windfield(store, RUN + dt.timedelta(hours=1))[1])
    # the box starts at column 1: cells of columns (1, 2), (3, 4) ..., so 1,5 m/s, 3,5 m/s ... in steps of 0,25 m/s
    assert a[0, 0, 0].tolist() == pytest.approx([6, 14, 22, 30, 38, 46], abs=1)
    assert (a[:, 1] == 127).all(), '40 m/s does not fit: the highest value, never the one for missing'
    # a newer run: its first hour still comes from the run before it, as in the point series
    with open(wind_run(tmp, RUN + dt.timedelta(hours=1), np.full((NJ, NI), 2.0), np.full((NJ, NI), -6.0)), 'rb') as f:
        hm.process_deterministic(f, store)
    head, a = wind_parts(hm.windfield(store, RUN + dt.timedelta(hours=1, minutes=5))[1])
    assert head['times'][:2] == ['2026-12-03T14:00Z', '2026-12-03T15:00Z']
    assert head['run'] == '2026-12-03T14:00Z' and head['runs_used'] == ['2026-12-03T13:00Z', '2026-12-03T14:00Z']
    assert a[0, 1, 0, 0] == 127 and (a[1, 0] == 8).all() and (a[1, 1] == -24).all()
    assert len(head['times']) == 4, 'up to the end of the newest run (step 3 of the run of 14:00)'


def test_windfield_route_gzips_keeps_and_answers_304(tmp, monkeypatch):
    store = hm.RunStore(str(tmp / 'harmonie'), dt.timedelta(hours=30))
    app = create_app(Store(), model_stores={'harmonie': store})
    monkeypatch.setattr('regen_backend.api.utcnow', lambda: RUN + dt.timedelta(hours=1, minutes=10))
    with TestClient(app) as client:
        assert client.get('/v1/windfield').status_code == 503, 'no run yet'
        with open(det_run(tmp, steps=6), 'rb') as f:
            hm.process_deterministic(f, store)
        r = client.get('/v1/windfield')
        assert r.status_code == 200 and r.headers['content-type'] == 'application/octet-stream'
        assert r.headers['content-encoding'] == 'gzip' and r.headers['access-control-allow-origin'] == '*'
        assert r.headers['cache-control'] == 'public, max-age=300' and 'Accept-Encoding' in r.headers['vary']
        head, a = wind_parts(r.content)
        assert len(head['times']) == 5 and (a[:, 0] == -16).all()
        plain = client.get('/v1/windfield', headers={'Accept-Encoding': 'identity'})
        assert 'content-encoding' not in plain.headers and plain.content == r.content
        assert client.get('/v1/windfield', headers={'If-None-Match': r.headers['etag']}).status_code == 304
        # kept: while the run and the hour stay the same the field is not made again
        monkeypatch.setattr(hm.np, 'rint', lambda *a, **k: pytest.fail('the field was made again'))
        assert client.get('/v1/windfield').content == r.content
        monkeypatch.undo()
        # the next hour is a new field with a new ETag
        monkeypatch.setattr('regen_backend.api.utcnow', lambda: RUN + dt.timedelta(hours=2, minutes=1))
        r2 = client.get('/v1/windfield', headers={'If-None-Match': r.headers['etag']})
        assert r2.status_code == 200 and r2.headers['etag'] != r.headers['etag'] and len(wind_parts(r2.content)[0]['times']) == 4
    assert create_app(Store()).routes and TestClient(create_app(Store())).get('/v1/windfield').status_code == 503


# ---------------------------------------------------------------- the pressure, kept beside the run for the map
def field_parts(raw: bytes):
    n = int.from_bytes(raw[4:8], 'little')
    head = json.loads(raw[8:8 + n])
    assert (8 + n) % 2 == 0, 'the numbers start at an even byte'
    a = np.frombuffer(raw[8 + n:], dtype='<i2').reshape(len(head['times']), head['ny'], head['nx'])
    return head, a


def pressure_run(tmp, run, pa, steps=4):
    """A run whose pressure at sea level is the array pa (Pa, the whole test grid) plus 100 Pa per step."""
    def parts(s):
        p = det_step(s)
        p[-1] = grib1(np.asarray(pa, float) + 100 * s, hm.PMSL[0], ltype=hm.PMSL[1], level=hm.PMSL[2], tri=hm.PMSL[3], nbits=24)
        return p
    return harmonie_tar(str(tmp / f'HARM43_V1_P1_{run:%Y%m%d%H}.tar'), run, {s: parts(s) for s in range(steps)})


def test_pressure_is_kept_beside_the_run_and_the_point_series_stays_as_it_was(tmp):
    store = hm.RunStore(str(tmp / 'harmonie'), dt.timedelta(hours=30))
    cols = 100000 + 400 * np.tile(np.arange(NI, dtype=float), (NJ, 1))    # 1000 hPa + 4 hPa per column
    with open(pressure_run(tmp, RUN, cols), 'rb') as f:
        meta = hm.process_deterministic(f, store)
    assert meta['fields'] == hm.DET_FIELDS and 'pressure_msl' not in meta['fields'], 'the list of the point series is untouched'
    assert meta['extra'] == ['pressure_msl']
    x = store.extra_array('2026120313')
    assert x.shape == (1, 4, 9, 12) and x.dtype == np.float32
    assert x[0, 0, 0, :3].tolist() == pytest.approx([1004, 1008, 1012], abs=0.01), 'in hPa; the box starts at column 1'
    assert x[0, 2, 0, 0] == pytest.approx(1006, abs=0.01)
    # a run from before the pressure was kept still gives its hours to the point series
    old = RUN - dt.timedelta(hours=1)
    arr = np.asarray(store.array('2026120313')).copy()
    store.save(hm.run_name(old), arr, {**{k: v for k, v in meta.items() if k != 'extra'}, 'run': old.isoformat()})
    d = hm.forecast_json(store, *AMSTERDAM, now=RUN, past_hours=0)
    assert d['runs_used'] == ['2026-12-03T12:00Z', '2026-12-03T13:00Z'] and d['hourly'][f'temperature_2m_{hm.MODEL_ID}'][:2] == [8.0, 8.0]
    # old runs go with everything they have (the view on the file first: Windows does not remove a file that is open)
    del x
    with open(det_run(tmp, RUN + dt.timedelta(hours=40)), 'rb') as f:
        hm.process_deterministic(f, store)
    assert sorted(os.listdir(tmp / 'harmonie')) == ['2026120505.extra.npy', '2026120505.json', '2026120505.npy']


def test_mapfield_pressure_per_hour_as_int16(tmp):
    store = hm.RunStore(str(tmp / 'harmonie'), dt.timedelta(hours=30))
    now = RUN + dt.timedelta(hours=1, minutes=10)
    assert hm.mapfield(store, 'pressure', now) is None, 'no run yet'
    plain = np.zeros((15, 4, 9, 12), np.float32)
    meta0 = {'run': (RUN - dt.timedelta(hours=1)).isoformat(), 'steps': 4, 'fields': hm.DET_FIELDS,
             'crop': {'j0': 0, 'j1': 9, 'i0': 1, 'i1': 13, 'lat0': 50.0, 'lon0': 2.5, 'dlat': 0.5, 'dlon': 0.5}}
    store.save('2026120312', plain, meta0)
    assert hm.mapfield(store, 'pressure', now) is None, 'a run without the pressure does not count'
    cols = 100000 + 400 * np.tile(np.arange(NI, dtype=float), (NJ, 1))
    with open(pressure_run(tmp, RUN, cols), 'rb') as f:
        hm.process_deterministic(f, store)
    key, raw = hm.mapfield(store, 'pressure', now)
    assert raw[:4] == b'RGF1'
    head, a = field_parts(raw)
    assert head['layer'] == 'pressure' and (head['unit'], head['scale'], head['missing'], head['dtype']) == ('hPa', 0.05, -32768, 'int16')
    # only the run that has it: its steps 1..3, although the older run would give 14:00 as well
    assert head['times'] == ['2026-12-03T14:00Z', '2026-12-03T15:00Z', '2026-12-03T16:00Z'] and head['runs_used'] == ['2026-12-03T13:00Z']
    # 9 rows x 12 columns of the box in cells of 4 x 4: 2 rows of 3, the odd row left out; the middle of the first cell
    assert (head['ny'], head['nx'], head['dlat'], head['dlon'], head['lat0'], head['lon0']) == (2, 3, 2.0, 2.0, 50.75, 3.25)
    # columns 1..4 are 1004..1016 hPa: 1010 on average, plus 1 hPa at step 1
    assert (a[0, :, 0] * head['scale']).tolist() == pytest.approx([1011, 1011], abs=0.03)
    assert (a[0, 0] * head['scale']).tolist() == pytest.approx([1011, 1027, 1043], abs=0.03)
    assert (a[2, 0, 0] - a[0, 0, 0]) * head['scale'] == pytest.approx(2, abs=0.06)
    assert hm.mapfield(store, 'pressure', now + dt.timedelta(minutes=30), have=key) == (key, None)
    assert hm.mapfield(store, 'pressure', RUN + dt.timedelta(hours=5)) is None


def test_the_pressure_comes_from_the_run_of_the_wind_or_not_at_all(tmp):
    """Isobars over the wind of the map: every hour from the run the wind takes for it, never from another one."""
    store = hm.RunStore(str(tmp / 'harmonie'), dt.timedelta(hours=30))
    r13, r14, r15 = RUN, RUN + dt.timedelta(hours=1), RUN + dt.timedelta(hours=2)
    for run, pa in ((r13, 100000.0), (r14, 100400.0)):       # 1000 hPa and 1004 hPa, plus 1 hPa per step
        with open(pressure_run(tmp, run, np.full((NJ, NI), pa), steps=6), 'rb') as f:
            hm.process_deterministic(f, store)
    now = r14 + dt.timedelta(minutes=10)
    # the newest run started this hour: the wind takes 14:00 from the run of 13:00 and the rest from that of 14:00,
    # and the pressure does the same
    wind, _ = wind_parts(hm.windfield(store, now)[1])
    head, a = field_parts(hm.mapfield(store, 'pressure', now)[1])
    assert head['run'] == wind['run'] == '2026-12-03T14:00Z' and head['runs_used'] == wind['runs_used'] == ['2026-12-03T13:00Z', '2026-12-03T14:00Z']
    assert head['times'] == wind['times']
    assert (a[:2, 0, 0] * head['scale']).tolist() == pytest.approx([1001, 1005], abs=0.03), '14:00 is step 1 of 13:00, 15:00 step 1 of 14:00'
    # asked by the name of the run: the same bytes for the newest, and for the run before it the field as it was
    # when that one was the newest
    key, raw = hm.mapfield(store, 'pressure', now, run='2026-12-03T14:00Z')
    assert raw == hm.mapfield(store, 'pressure', now)[1]
    assert hm.mapfield(store, 'pressure', now, have=key, run='2026-12-03T14:00Z') == (key, None)
    key13, raw13 = hm.mapfield(store, 'pressure', now, run='2026-12-03T13:00Z')
    head, a = field_parts(raw13)
    assert key13 != key and head['run'] == '2026-12-03T13:00Z' and head['runs_used'] == ['2026-12-03T13:00Z']
    assert head['times'] == [iso(r13 + dt.timedelta(hours=k)) for k in range(1, 6)]
    assert (a[:2, 0, 0] * head['scale']).tolist() == pytest.approx([1001, 1002], abs=0.03), 'steps 1 and 2 of 13:00, although 14:00 is there'
    assert hm.mapfield(store, 'pressure', now, run='2026-12-03T12:00Z') is None, 'a run that is not there'
    assert hm.mapfield(store, 'pressure', now, run='2026-12-03T16:00Z') is None, 'nor one that has yet to come'
    # a newer run WITHOUT the pressure: the wind is of that run, so there are no isobars; not those of the run before
    arr = np.asarray(store.array('2026120314')).copy()
    meta = {k: v for k, v in store.index()[0].items() if k not in ('extra', 'name')}
    store.save(hm.run_name(r15), arr, {**meta, 'run': r15.isoformat()})
    later = r15 + dt.timedelta(hours=1, minutes=10)
    assert wind_parts(hm.windfield(store, later)[1])[0]['run'] == '2026-12-03T15:00Z'
    assert hm.mapfield(store, 'pressure', later) is None
    assert hm.mapfield(store, 'pressure', later, run='2026-12-03T15:00Z') is None
    # the run before it still gives its own, for a map that still shows the wind of that run
    head, a = field_parts(hm.mapfield(store, 'pressure', later, run='2026-12-03T14:00Z')[1])
    assert head['runs_used'] == ['2026-12-03T14:00Z'] and head['times'][0] == '2026-12-03T16:00Z'
    assert a[0, 0, 0] * head['scale'] == pytest.approx(1006, abs=0.03), 'step 2 of the run of 14:00'
    # the next run has it again, and its first hour (from the run of 15:00, which has none) is left out
    r16 = RUN + dt.timedelta(hours=3)
    with open(pressure_run(tmp, r16, np.full((NJ, NI), 101000.0), steps=6), 'rb') as f:
        hm.process_deterministic(f, store)
    at16 = r16 + dt.timedelta(minutes=10)
    wind, _ = wind_parts(hm.windfield(store, at16)[1])
    head, a = field_parts(hm.mapfield(store, 'pressure', at16, run='2026-12-03T16:00Z')[1])
    assert wind['runs_used'] == ['2026-12-03T15:00Z', '2026-12-03T16:00Z'] and wind['times'][0] == '2026-12-03T16:00Z'
    assert head['runs_used'] == ['2026-12-03T16:00Z'] and head['times'] == wind['times'][1:], 'no pressure for the hour the wind has from 15:00'


def test_field_route(tmp, monkeypatch):
    store = hm.RunStore(str(tmp / 'harmonie'), dt.timedelta(hours=30))
    monkeypatch.setattr('regen_backend.api.utcnow', lambda: RUN + dt.timedelta(hours=1, minutes=10))
    with TestClient(create_app(Store(), model_stores={'harmonie': store})) as client:
        assert client.get('/v1/field').status_code == 400 and 'pressure' in client.get('/v1/field?layer=x').json()['error']
        assert client.get('/v1/field?layer=pressure').status_code == 503
        with open(pressure_run(tmp, RUN, np.full((NJ, NI), 101300.0)), 'rb') as f:
            hm.process_deterministic(f, store)
        r = client.get('/v1/field?layer=pressure')
        assert r.status_code == 200 and r.headers['content-encoding'] == 'gzip' and r.headers['access-control-allow-origin'] == '*'
        head, a = field_parts(r.content)
        assert head['layer'] == 'pressure' and (a[0] * head['scale']).tolist() == [[1014.0] * 3] * 2
        assert client.get('/v1/field?layer=pressure', headers={'If-None-Match': r.headers['etag']}).status_code == 304
        # the wind keeps its own bytes beside it
        w = client.get('/v1/windfield')
        assert w.status_code == 200 and w.content[:4] == b'RGW1' and w.headers['etag'] != r.headers['etag']
        assert client.get('/v1/field?layer=pressure').content == r.content
        # by the name of the run of the wind: the same field, under its own address
        named = client.get('/v1/field?layer=pressure&run=2026-12-03T13:00Z')
        assert named.status_code == 200 and named.content == r.content and named.headers['etag'] == r.headers['etag']
        assert field_parts(named.content)[0]['run'] == wind_parts(w.content)[0]['run'] == '2026-12-03T13:00Z'
        assert client.get('/v1/field?layer=pressure&run=2026-12-03T13:00Z', headers={'If-None-Match': named.headers['etag']}).status_code == 304
        for bad in ('gisteren', '2026-12-03T13:30Z', '2026120313', ''):
            assert client.get(f'/v1/field?layer=pressure&run={bad}').status_code == 400, bad
        gone = client.get('/v1/field?layer=pressure&run=2026-12-03T09:00Z')
        assert gone.status_code == 404 and 'run' in gone.json()['error'] and gone.headers['access-control-allow-origin'] == '*'
        # a newer run: the map that still shows the wind of 13:00 keeps getting the lines of 13:00
        with open(pressure_run(tmp, RUN + dt.timedelta(hours=1), np.full((NJ, NI), 100000.0)), 'rb') as f:
            hm.process_deterministic(f, store)
        monkeypatch.setattr('regen_backend.api.utcnow', lambda: RUN + dt.timedelta(hours=2, minutes=10))
        old = field_parts(client.get('/v1/field?layer=pressure&run=2026-12-03T13:00Z').content)
        new = field_parts(client.get('/v1/field?layer=pressure&run=2026-12-03T14:00Z').content)
        assert old[0]['run'] == '2026-12-03T13:00Z' and (old[1][0] * old[0]['scale']).tolist() == [[1015.0] * 3] * 2, 'step 2 of 13:00'
        assert new[0]['run'] == '2026-12-03T14:00Z' and (new[1][0] * new[0]['scale']).tolist() == [[1001.0] * 3] * 2, 'step 1 of 14:00'
        assert field_parts(client.get('/v1/field?layer=pressure').content)[0]['run'] == '2026-12-03T14:00Z'
    assert TestClient(create_app(Store())).get('/v1/field?layer=pressure').status_code == 503


def test_field_route_keeps_the_last_three_runs_asked_for(tmp, monkeypatch):
    store = hm.RunStore(str(tmp / 'harmonie'), dt.timedelta(hours=30))
    for k in range(4):
        with open(pressure_run(tmp, RUN + dt.timedelta(hours=k), np.full((NJ, NI), 100000.0), steps=8), 'rb') as f:
            hm.process_deterministic(f, store)
    monkeypatch.setattr('regen_backend.api.utcnow', lambda: RUN + dt.timedelta(hours=4, minutes=10))
    made, rint = [], hm.np.rint
    monkeypatch.setattr(hm.np, 'rint', lambda *a, **k: (made.append(1), rint(*a, **k))[1])
    with TestClient(create_app(Store(), model_stores={'harmonie': store})) as client:
        ask = lambda h: client.get(f'/v1/field?layer=pressure&run=2026-12-03T{13 + h}:00Z')
        heads = [field_parts(ask(h).content)[0] for h in range(4)]
        assert [h['run'][11:13] for h in heads] == ['13', '14', '15', '16'] and all(h['times'][0] == '2026-12-03T17:00Z' for h in heads)
        n = len(made)
        assert all(ask(h).status_code == 200 for h in (3, 2, 1)) and len(made) == n, 'the last three are kept'
        assert ask(0).status_code == 200 and len(made) > n, 'the one before those was let go and is made again'



# ---------------------------------------------------------------- the rain kept for the research (research.py)
def test_the_rain_of_the_first_hours_is_kept_per_run(tmp, monkeypatch):
    from regen_backend import research
    packed = research.pack(np.array([np.nan, 0.004, 0.126, 700.0, -1.0]))
    assert packed.dtype == np.uint16 and packed.tolist() == [65535, 0, 13, 65534, 0], 'hundredths of a mm, NaN apart'
    back = research.unpack(packed)
    assert np.isnan(back[0]) and back[2] == pytest.approx(0.13)
    data = str(tmp / 'data')
    store = hm.RunStore(str(tmp / 'harmonie'), dt.timedelta(hours=30))
    with open(det_run(tmp, steps=6), 'rb') as f:
        meta = hm.process_deterministic(f, store, 'HARM43_V1_P1_2026120313.tar')
    path = research.keep_rain(data, 'harmonie', store, meta)
    assert path.replace('\\', '/').endswith('onderzoek/harmonie/202612/2026120313.npz')
    with np.load(path) as z:
        assert z['mm'].dtype == np.uint16 and z['mm'].shape == (5, NJ, NI - 1), 'steps 1 to 5 on the box (12 of 13 columns)'
    mm, kept = research.load_rain(path)
    assert kept['steps'] == [1, 2, 3, 4, 5] and kept['run'] == RUN.isoformat() and kept['crop'] == meta['crop']
    assert kept['kind'] == 'harmonie' and kept['file'] == 'HARM43_V1_P1_2026120313.tar' and 'members' not in kept
    assert mm[:, AMS[0], AMS[1] - 1].tolist() == pytest.approx([0.0, 0.4, 1.0, 0.0, 0.1]), 'the hour BEFORE each step'
    monkeypatch.setattr(research, 'KEEP_STEPS', 3)
    assert research.load_rain(research.keep_rain(data, 'harmonie', store, meta))[1]['steps'] == [1, 2, 3], 'written anew'
    assert research.keep_rain(data, 'harmonie', store, {**meta, 'steps': 1}) is None, 'a run with step 0 only: nothing'
    monkeypatch.undo()
    eps = hm.RunStore(str(tmp / 'eps'), dt.timedelta(hours=7))
    with open(eps_file(tmp, RUN, (0, 6, 7)), 'rb') as f:
        emeta = hm.process_ensemble(f, eps)
    mm, kept = research.load_rain(research.keep_rain(data, 'harmonie_eps', eps, emeta))
    assert mm.shape == (3, 3, NJ, NI - 1) and kept['members'] == [0, 6, 7] and kept['steps'] == [1, 2, 3]
    assert mm[0].max() == 0 and (mm[1:] == 0.5).all(), 'the control dry, members 6 and 7 half a mm in every hour'
    assert not [n for n in os.listdir(os.path.dirname(path)) if n.endswith('.part')]


def test_the_worker_keeps_the_rain_and_goes_on_when_that_fails(tmp, monkeypatch):
    from regen_backend import research
    s = Settings(api_key='x', notify_key='', mqtt_client_id='x', data_dir=str(tmp / 'data'))
    runs = [RUN, RUN + dt.timedelta(hours=40)]
    files = {os.path.basename(p): p for p in [det_run(tmp, r) for r in runs] + [eps_file(tmp, RUN)]}
    w = ModelWorker(s, client=FakeClient(files), wait=0)
    assert w.handle(SOURCES[0], 'HARM43_V1_P1_2026120313.tar') and w.handle(SOURCES[1], 'harm43_v1_P2a_2026120313.tar')
    first = research.rain_path(s.data_dir, 'harmonie', RUN)
    assert os.path.exists(first) and os.path.exists(research.rain_path(s.data_dir, 'harmonie_eps', RUN))
    assert w.handle(SOURCES[0], 'HARM43_V1_P1_2026120505.tar')
    assert [m['name'] for m in w.stores['harmonie'].index(force=True)] == ['2026120505'], 'the run store let the old run go'
    assert os.path.exists(first) and os.path.exists(research.rain_path(s.data_dir, 'harmonie', runs[1])), 'the rain stays'
    monkeypatch.setattr(research, 'keep_rain', lambda *a: 1 / 0)
    late = det_run(tmp, RUN + dt.timedelta(hours=41))
    w.client.files[os.path.basename(late)] = late
    assert w.handle(SOURCES[0], os.path.basename(late))['run'] == (RUN + dt.timedelta(hours=41)).isoformat(), \
        'a failure while keeping the rain never stops the run'
