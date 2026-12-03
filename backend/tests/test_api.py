"""The HTTP API and the ingest plumbing, without network."""
import datetime as dt
import json
import os

from starlette.testclient import TestClient

from conftest import (AMSTERDAM, AMSTERDAM_CELL, fog_part, fog_warning, square, write_observations, write_radar, write_rtcor,
                      write_warnings)
from regen_backend.api import create_app, point_json
from regen_backend.config import Settings
from regen_backend.history import History
from regen_backend.ingest import BY_TOPIC, SOURCES, Ingest, filename_from_event
from regen_backend.store import Store

UTC = dt.timezone.utc


def filled_store(tmp, history: bool = False) -> tuple[Store, Ingest]:
    s = Settings(api_key='', notify_key='', mqtt_client_id='x', data_dir=str(tmp / 'data'))
    store = Store()
    ing = Ingest(s, store, history=History(s.data_dir) if history else None)
    r, c = AMSTERDAM_CELL
    now = dt.datetime.now(UTC).replace(second=0, microsecond=0)
    valid = now - dt.timedelta(minutes=now.minute % 5)
    stamp = lambda t: t.strftime('%d-%b-%Y;%H:%M:00.000').upper()  # noqa: E731
    radar = write_radar(str(tmp / 'RAD_NL25_RAC_FM_x.h5'), [(stamp(valid + dt.timedelta(minutes=5 * k)), {(r, c): 50 * k}) for k in range(3)])
    end = (valid - dt.datetime(1950, 1, 1, tzinfo=UTC)).total_seconds()
    obs = write_observations(str(tmp / 'KMDS_x.nc'), [
        {'id': '06240', 'name': 'Schiphol Airport', 'lat': 52.3172, 'lon': 4.7897, 'ta': 6.1, 'ff': 5.9, 'vv': 3209, 'ww': 10}], end)
    lat, lon = AMSTERDAM
    warn = write_warnings(str(tmp / 'public_warnings_x.json'), valid.isoformat().replace('+00:00', 'Z'), [
        fog_warning([fog_part([[square(lat, lon, 0.3)]], onset=valid.isoformat().replace('+00:00', 'Z'),
                              expires=(valid + dt.timedelta(hours=3)).isoformat().replace('+00:00', 'Z'))])])
    measured = write_rtcor(str(tmp / 'RAD_NL25_RAC_RT_x.h5'), valid, {(r, c): 3})
    for src, path in zip(SOURCES, (radar, obs, warn, measured)):
        assert ing.load(src, path)
    return store, ing


def test_point_json_shape(tmp_path):
    store, _ = filled_store(tmp_path)
    d = point_json(store, *AMSTERDAM)
    assert d['version'] == 1 and d['attribution'].startswith('Bron: KNMI')
    slots = d['nowcast']['slots']
    assert len(slots) == 3 and [s['mmh'] for s in slots] == [0.0, 6.0, 12.0]
    assert all(s['start'].endswith('Z') for s in slots)  # UTC everywhere (F14)
    st = d['observations']['stations'][0]
    assert st['name'] == 'Schiphol' and st['dist_km'] == 9.5 and st['desc'] == 'Nevel'
    w = d['warnings']['active']
    assert len(w) == 1 and w[0]['color_nl'] == 'geel'
    assert d['past'] is None  # no history given
    json.dumps(d)  # serialisable


def test_point_json_past(tmp_path):
    store, ing = filled_store(tmp_path, history=True)
    d = point_json(store, *AMSTERDAM, history=ing.history)
    p = d['past']
    assert len(p['hours']) == 26 and all(h.endswith(':00:00Z') for h in p['hours'])
    assert p['radar']['source'] == 'KNMI nl_rdr_data_rtcor_5m 1.0' and len(p['radar']['mm']) == 26
    assert p['fields'][0] == 'temp'
    # one 10-minute file: at most the extremes of one past hour (when it ends one), never a temperature on the hour
    assert all(len(st[f]) == 26 and st['temp'] == [None] * 26 for st in p['stations'] for f in p['fields'])
    json.dumps(d)


def test_point_outside_radar(tmp_path):
    store, _ = filled_store(tmp_path)
    d = point_json(store, 45.0, 0.0)
    assert d['nowcast'] is None and d['observations']['stations'] == [] and d['warnings']['active'] == []


def test_http_point_and_errors(tmp_path):
    store, _ = filled_store(tmp_path)
    with TestClient(create_app(store)) as client:
        r = client.get('/v1/point', params={'lat': '52.37012', 'lon': '4.9'})
        assert r.status_code == 200
        assert r.headers['access-control-allow-origin'] == '*' and 'max-age=60' in r.headers['cache-control']
        assert r.json()['lat'] == 52.37  # rounded to 3 decimals (about 100 m)
        for bad in ({'lat': 'x', 'lon': '4'}, {'lat': '52'}, {'lat': '91', 'lon': '4'}, {'lat': 'nan', 'lon': '4'}):
            assert client.get('/v1/point', params=bad).status_code == 400


def test_health(tmp_path):
    with TestClient(create_app(Store())) as client:
        r = client.get('/health')
        assert r.status_code == 503 and r.json()['ok'] is False
    store, ing = filled_store(tmp_path, history=True)
    with TestClient(create_app(store, history=ing.history)) as client:
        r = client.get('/health')
        assert r.status_code == 200, r.json()
        assert r.json()['sources']['nowcast']['fresh'] and r.json()['sources']['radar_obs']['fresh']
        assert r.json()['history']['hours'] == 26 and r.json()['history']['observation_files'] in (0, 1)


class FakeRuns:
    """A model store as /health sees it: only its index, newest run first."""
    def __init__(self, run):
        self.run = run

    def index(self):
        return [{'run': self.run.isoformat(), 'processed': None}] if self.run else []


def test_health_counts_the_models(tmp_path):
    """v53: the app uses the own models by default, so a model that stopped makes /health fail (bewaking)."""
    store, ing = filled_store(tmp_path, history=True)
    now = dt.datetime.now(UTC)
    fresh = {'harmonie': FakeRuns(now - dt.timedelta(hours=3)), 'harmonie_eps': FakeRuns(now - dt.timedelta(hours=3)),
             'ecmwf': FakeRuns(now - dt.timedelta(hours=20))}
    with TestClient(create_app(store, history=ing.history, model_stores=fresh)) as client:
        r = client.get('/health')
        assert r.status_code == 200, r.json()
        s = r.json()['sources']
        assert s['harmonie']['fresh'] and s['harmonie_eps']['fresh'] and s['ecmwf']['fresh']
        assert 170 < s['harmonie']['age_minutes'] < 190 and r.json()['models']['ecmwf']['runs'] == 1
    for kind, run in (('ecmwf', now - dt.timedelta(hours=31)), ('harmonie', now - dt.timedelta(hours=7)), ('harmonie_eps', None)):
        with TestClient(create_app(store, history=ing.history, model_stores={**fresh, kind: FakeRuns(run)})) as client:
            r = client.get('/health')
            assert r.status_code == 503 and r.json()['ok'] is False and not r.json()['sources'][kind]['fresh'], kind
            assert all(v['fresh'] for k, v in r.json()['sources'].items() if k != kind)


def test_store_keeps_newest(tmp_path):
    store, ing = filled_store(tmp_path)
    old = write_warnings(str(tmp_path / 'old.json'), '2020-01-01T00:00:00Z', [])
    assert not ing.load(SOURCES[2], old)
    assert store.get('warnings').filename == 'public_warnings_x.json'


def test_bad_file_is_reported_not_fatal(tmp_path):
    store, ing = filled_store(tmp_path)
    bad = tmp_path / 'broken.h5'
    bad.write_bytes(b'not hdf5')
    assert not ing.load(SOURCES[0], str(bad))
    assert 'broken.h5' in store.errors['nowcast'][1]
    assert store.get('nowcast').filename == 'RAD_NL25_RAC_FM_x.h5'  # the good one stays


def test_notification_events():
    ev = lambda data: json.dumps({'specversion': '1.0', 'type': 'nl.knmi.dataplatform.file.created', 'data': data}).encode()  # noqa: E731
    assert filename_from_event(ev({'filename': 'RAD_NL25_RAC_FM_202611301640.h5'})) == 'RAD_NL25_RAC_FM_202611301640.h5'
    assert filename_from_event(ev({'url': 'https://api.dataplatform.knmi.nl/open-data/v1/datasets/radar_forecast/versions/2.0/files/RAD_x.h5/url'})) == 'RAD_x.h5'
    assert filename_from_event(ev({'filename': '../etc/passwd'})) is None
    assert filename_from_event(b'not json') is None
    assert 'dataplatform/file/v1/radar_forecast/2.0/created' in BY_TOPIC


def test_on_message_queues_known_topics(tmp_path):
    _, ing = filled_store(tmp_path)
    ing.on_message('dataplatform/file/v1/radar_forecast/2.0/created', json.dumps({'data': {'filename': 'RAD_y.h5'}}).encode())
    ing.on_message('dataplatform/file/v1/something_else/1.0/created', json.dumps({'data': {'filename': 'z'}}).encode())
    assert ing.jobs.qsize() == 1 and ing.jobs.get()[1] == 'RAD_y.h5'


def test_fetch_skips_cap_xml_and_downloads_once(tmp_path):
    store, ing = filled_store(tmp_path)

    class FakeClient:
        calls = []

        def download(self, dataset, version, filename, target_dir):
            self.calls.append(filename)
            os.makedirs(target_dir, exist_ok=True)
            write_warnings(os.path.join(target_dir, filename), '2030-01-01T00:00:00Z', [])

    ing.client = FakeClient()
    ing.fetch(SOURCES[2], '2.49.0.0.528.0.NL.x.xml')
    ing.fetch(SOURCES[2], 'public_warnings_new.json')
    first = store.get('warnings')
    ing.fetch(SOURCES[2], 'public_warnings_new.json')  # already read: no second download, no second read
    assert FakeClient.calls == ['public_warnings_new.json']
    assert store.get('warnings') is first and first.filename == 'public_warnings_new.json'
