"""The radar for the map: the measured images of the last two hours and the nowcast, one byte per cell."""
from __future__ import annotations

import datetime as dt
import json

import numpy as np
import pytest
from starlette.testclient import TestClient

from conftest import AMSTERDAM, AMSTERDAM_CELL, knmi_stamp, write_radar, write_rtcor
from regen_backend import harmonie as hm
from regen_backend import rainmap as rm
from regen_backend.api import create_app
from regen_backend.history import History
from regen_backend.radar import read_nowcast, read_rtcor
from regen_backend.store import Store

UTC = dt.timezone.utc
T0 = dt.datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
MIN5 = dt.timedelta(minutes=5)
# the map cell that holds Amsterdam: 50,4 N + 218 cells of 0,009 degree, 2,6 E + 159 cells of 5,2 / 360 degree
AMS_J, AMS_I = int((AMSTERDAM[0] - 50.4) / 0.009), int((AMSTERDAM[1] - 2.6) / (5.2 / 360))


def measured(tmp, end, cells=None, missing=()):
    return read_rtcor(write_rtcor(str(tmp / f'RAD_NL25_RAC_RT_{end:%Y%m%d%H%M}.h5'), end, cells or {}, missing))


def parts(raw: bytes):
    n = int.from_bytes(raw[4:8], 'little')
    head = json.loads(raw[8:8 + n])
    k = len(head['observed']) + len(head['nowcast'])
    return head, np.frombuffer(raw[8 + n:], dtype=np.uint8).reshape(k, head['ny'], head['nx'])


def test_a_map_cell_takes_the_radar_pixel_under_it(tmp):
    m = rm.RainMap(str(tmp / 'regenkaart'))
    assert m.body(None) is None, 'nothing measured yet'
    # 1,00 mm in five minutes at Amsterdam is 12 mm/h; the pixel beside it has no measurement
    r, c = AMSTERDAM_CELL
    assert m.add(measured(tmp, T0, {(r, c): 100}, missing=[(r, c + 40)]))
    key, raw = m.body(None)
    assert raw[:4] == b'RGR1'
    head, a = parts(raw)
    assert (head['ny'], head['nx']) == (400, 360) and (head['lat0'], head['lon0']) == (50.4045, 2.607222)
    assert (head['zero'], head['per_decade'], head['missing'], head['unit']) == (0.05, 50, 255, 'mm/h')
    assert head['observed'] == ['2026-12-03T12:00Z'] and head['nowcast'] == [] and head['nowcast_issued'] is None
    wet = np.argwhere((a[0] > 0) & (a[0] < 255))
    assert 1 <= len(wet) <= 4, 'one radar pixel of 1 km is one map cell of 1 km, give or take the edges'
    assert all(abs(j - AMS_J) <= 1 and abs(i - AMS_I) <= 1 for j, i in wet), 'rows from south to north, at Amsterdam'
    assert set(a[0][tuple(wet.T)].tolist()) == {1 + round(50 * np.log10(12 / 0.05))} == {120}
    assert 0.05 * 10 ** ((120 - 1) / 50) == pytest.approx(12, rel=0.03), 'and back to mm/h within a step'
    gone = np.argwhere(a[0] == 255)
    # 40 km to the east along a radar row is also 3 km to the south on the map: the radar's rows are not parallels
    assert 1 <= len(gone) <= 4 and all(-5 <= j - AMS_J <= 0 and 36 <= i - AMS_I <= 42 for j, i in gone), 'no measurement is not the same as dry'
    assert (a[0] == 0).sum() == a[0].size - len(wet) - len(gone)
    # nothing changed: no bytes again
    assert m.body(None, have=key) == (key, None)


def test_bytes_follow_the_scale():
    rate = np.array([0.0, 0.049, 0.05, 0.1, 1.0, 10.0, 100.0, 1e6, np.nan])
    assert rm.to_bytes(rate).tolist() == [0, 0, 1, 16, 66, 116, 166, 254, 255]


def test_the_newest_two_hours_are_kept_also_over_a_restart(tmp):
    folder = str(tmp / 'regenkaart')
    m = rm.RainMap(folder)
    for k in range(30):
        m.add(measured(tmp, T0 + MIN5 * k, {AMSTERDAM_CELL: 10 + k}))
    ends = sorted(m.frames)
    assert len(ends) == rm.KEEP == 25 and ends[0] == T0 + MIN5 * 5 and ends[-1] == T0 + MIN5 * 29
    assert not m.add(measured(tmp, T0, {})), 'older than what is kept'
    assert not m.add(measured(tmp, T0 + MIN5 * 29, {})), 'already in'
    now = T0 + MIN5 * 29 + dt.timedelta(minutes=3)
    assert not m.misses(T0 + MIN5 * 20, now) and m.misses(T0 + MIN5 * 30 - dt.timedelta(minutes=5) + MIN5, now + MIN5)
    assert not m.misses(T0, now), 'longer ago than two hours: not wanted'
    again = rm.RainMap(folder)
    assert sorted(again.frames) == ends and (again.frames[ends[-1]] == m.frames[ends[-1]]).all()
    # an image that comes late but belongs to the two hours still gets its place
    del again.frames[ends[3]]
    assert again.add(measured(tmp, ends[3], {})) and sorted(again.frames) == ends


def test_the_nowcast_follows_the_newest_measurement(tmp):
    m = rm.RainMap(str(tmp / 'regenkaart'))
    for k in range(3):
        m.add(measured(tmp, T0 + MIN5 * k, {AMSTERDAM_CELL: 100}))
    # a nowcast issued at the second image: its first two images are not after the newest measurement
    issued = T0 + MIN5
    now = read_nowcast(write_radar(str(tmp / 'RAD_NL25_RAC_FM_x.h5'),
                                   [(knmi_stamp(issued + MIN5 * k), {AMSTERDAM_CELL: 10 * (k + 1)}) for k in range(6)]))
    key, raw = m.body(now)
    head, a = parts(raw)
    assert head['observed'] == ['2026-12-03T12:00Z', '2026-12-03T12:05Z', '2026-12-03T12:10Z']
    assert head['nowcast'] == ['2026-12-03T12:15Z', '2026-12-03T12:20Z', '2026-12-03T12:25Z', '2026-12-03T12:30Z']
    assert head['nowcast_issued'] == '2026-12-03T12:05Z' and a.shape[0] == 7
    # image k of the nowcast is 0,1 * (k + 1) mm in five minutes: the first one kept is k = 2, 3,6 mm/h
    assert a[3].max() == 1 + round(50 * np.log10(3.6 / 0.05)) and a[6].max() == 1 + round(50 * np.log10(7.2 / 0.05))
    assert m.body(now, have=key) == (key, None)
    m.add(measured(tmp, T0 + MIN5 * 3, {}))
    key2, raw2 = m.body(now, have=key)
    assert key2 != key and parts(raw2)[0]['nowcast'][0] == '2026-12-03T12:20Z', 'a new measurement takes the place of a nowcast image'


def test_motion_is_how_the_pattern_moved():
    rng = np.random.default_rng(7)
    a = np.zeros((rm.NY, rm.NX), np.uint8)
    for _ in range(60):   # showers of a few km, all over the map
        j, i, r = rng.integers(20, rm.NY - 20), rng.integers(20, rm.NX - 20), rng.integers(3, 9)
        a[j - r:j + r, i - r:i + r] = rng.integers(20, 120)
    b = np.roll(np.roll(a, -3, axis=0), 4, axis=1)   # 4 cells to the east, 3 to the south
    m = rm.motion(a, b)
    assert len(m) == 4 and all(abs(dx - 4) < 0.2 and abs(dy + 3) < 0.2 for dx, dy in m), m
    assert rm.motion(a, a) == [[0.0, 0.0]] * 4
    dry = np.zeros_like(a)
    assert rm.motion(dry, dry) == [[0.0, 0.0]] * 4, 'nothing to follow: no shift'
    assert rm.motion(a, rng.integers(0, 2, a.shape).astype(np.uint8) * 50) == [[0.0, 0.0]] * 4, 'two images that are not alike: only mixing'
    # rain only in the south-west: the dry quarters take the shift of the whole map
    sw = np.zeros_like(a)
    sw[:rm.NY // 2, :rm.NX // 2] = a[:rm.NY // 2, :rm.NX // 2]
    m = rm.motion(sw, np.roll(sw, 2, axis=1))
    assert all(abs(dx - 2) < 0.3 and abs(dy) < 0.3 for dx, dy in m), m


def test_the_map_says_how_each_image_moves_to_the_next(tmp):
    m = rm.RainMap(str(tmp / 'regenkaart'))
    r, c = AMSTERDAM_CELL
    blob = lambda dc: {(r + j, c + dc + i): 100 for j in range(-6, 7) for i in range(-6, 7)}   # noqa: E731
    for k in range(3):   # a shower of 13 km that goes 2 km to the east every five minutes
        m.add(measured(tmp, T0 + MIN5 * k, blob(2 * k)))
    now = read_nowcast(write_radar(str(tmp / 'RAD_NL25_RAC_FM_m.h5'), [(knmi_stamp(T0 + MIN5 * (2 + k)), blob(4 + 2 * k)) for k in range(3)]))
    head, a = parts(m.body(now)[1])
    assert len(head['observed']) == 3 and len(head['nowcast']) == 2
    assert len(head['motion']) == 4, 'one per pair of images: measured to measured, measured to nowcast, nowcast to nowcast'
    for pair in head['motion']:
        assert len(pair) == 4 and all(abs(dx - 2) < 0.35 and abs(dy) < 0.6 for dx, dy in pair), head['motion']


def test_history_hands_the_images_on_and_asks_again_for_what_the_map_misses(tmp, monkeypatch):
    h = History(str(tmp))
    now = dt.datetime.now(UTC).replace(second=0, microsecond=0)
    end = now - dt.timedelta(minutes=now.minute % 5 + 10)
    img = measured(tmp, end, {AMSTERDAM_CELL: 50})
    h.add('radar_obs', img)
    assert end in h.rainmap.frames and h.has('radar_obs', end)
    # the hourly sums have it, but the map lost it (the first start with the map): not "in", so the backfill fetches it
    h.rainmap.frames.clear()
    assert h.radar.has(end) and not h.has('radar_obs', end)
    old = end - dt.timedelta(hours=5)
    h.radar.add(measured(tmp, old, {}))
    assert h.has('radar_obs', old), 'longer ago than two hours the map does not matter'


def test_rainmap_route(tmp):
    h, store = History(str(tmp)), Store()
    with TestClient(create_app(store, history=h)) as client:
        assert client.get('/v1/rainmap').status_code == 503, 'no image yet'
        h.add('radar_obs', measured(tmp, T0, {AMSTERDAM_CELL: 100}))
        now = read_nowcast(write_radar(str(tmp / 'RAD_NL25_RAC_FM_y.h5'), [(knmi_stamp(T0 + MIN5 * k), {AMSTERDAM_CELL: 100}) for k in range(3)]))
        store.put('nowcast', now, now.issued, 'RAD_NL25_RAC_FM_y.h5')
        r = client.get('/v1/rainmap')
        assert r.status_code == 200 and r.headers['content-encoding'] == 'gzip' and r.headers['access-control-allow-origin'] == '*'
        assert r.headers['cache-control'] == 'public, max-age=300'
        head, a = parts(r.content)
        assert head['observed'] == ['2026-12-03T12:00Z'] and head['nowcast'] == ['2026-12-03T12:05Z', '2026-12-03T12:10Z']
        assert a.shape == (3, 400, 360) and 'KNMI' in head['attribution']
        assert client.get('/v1/rainmap', headers={'If-None-Match': r.headers['etag']}).status_code == 304
        h.add('radar_obs', measured(tmp, T0 + MIN5, {}))
        r2 = client.get('/v1/rainmap', headers={'If-None-Match': r.headers['etag']})
        assert r2.status_code == 200 and parts(r2.content)[0]['observed'][-1] == '2026-12-03T12:05Z'
    assert TestClient(create_app(Store())).get('/v1/rainmap').status_code == 503, 'a server without the history'


def test_mapfield_precipitation_is_the_hour_before(tmp):
    from test_harmonie import RUN, det_run
    store = hm.RunStore(str(tmp / 'harmonie'), dt.timedelta(hours=30))
    with open(det_run(tmp, steps=6), 'rb') as f:   # 0 mm, 0,4 mm, 1,4 mm, 1,4 mm, 1,5 mm since the start
        hm.process_deterministic(f, store)
    key, raw = hm.mapfield(store, 'precipitation', RUN + dt.timedelta(hours=1, minutes=10))
    n = int.from_bytes(raw[4:8], 'little')
    head = json.loads(raw[8:8 + n])
    a = np.frombuffer(raw[8 + n:], dtype='<i2').reshape(len(head['times']), head['ny'], head['nx']) * head['scale']
    assert head['layer'] == 'precipitation' and (head['unit'], head['scale']) == ('mm', 0.02)
    assert head['times'] == ['2026-12-03T14:00Z', '2026-12-03T15:00Z', '2026-12-03T16:00Z', '2026-12-03T17:00Z', '2026-12-03T18:00Z']
    assert (head['ny'], head['nx']) == (4, 6), 'cells of 2 x 2 grid points'
    assert a[:, 0, 0].tolist() == pytest.approx([0.0, 0.4, 1.0, 0.0, 0.1], abs=0.011), 'what fell in the hour before each time'
    assert (a == a[:, :1, :1]).all()
