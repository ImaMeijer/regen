"""Keeping the server alive and its data safe (beheer.py, QA-rapport iteratie 1): the watchdog, the heartbeat, the
nightly copy and its way back, the deployed version, the MQTT client that keeps trying, and the ingest worker that
survives an error. Without network."""
import datetime as dt
import os
import queue
import sqlite3
import threading
import time
import types

import pytest

from regen_backend import beheer
from regen_backend.config import Settings
from regen_backend.ingest import Ingest
from regen_backend.store import Store

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 6, 12, 0, tzinfo=UTC)


def store_with(**ages_min):
    s = Store()
    for kind, age in ages_min.items():
        s.put(kind, object(), NOW - dt.timedelta(minutes=age), f'{kind}.h5')
    return s


def test_watchdog_only_when_every_frequent_source_is_old_and_the_process_ran_long_enough():
    started = NOW - dt.timedelta(hours=2)
    assert beheer.stale_reason(store_with(nowcast=5, observations=8), NOW, started) is None
    assert beheer.stale_reason(store_with(nowcast=80, observations=8), NOW, started) is None, 'one late dataset is the KNMI'
    why = beheer.stale_reason(store_with(nowcast=80, observations=95), NOW, started)
    assert why and 'nowcast 80 min oud' in why and 'observations 95 min oud' in why
    assert 'ontbreekt' in beheer.stale_reason(Store(), NOW, started)
    assert beheer.stale_reason(Store(), NOW, NOW - dt.timedelta(minutes=30)) is None, 'not within 45 minutes of a start'


def test_watchdog_thread_stops_the_process(monkeypatch):
    exited = threading.Event()
    s = store_with(nowcast=200, observations=200)
    real_now = dt.datetime.now(UTC)
    monkeypatch.setattr(beheer, 'stale_reason', lambda store, now, started: 'te oud' if store is s else None)

    # the thread must end after exit: left running it shares the patched time.sleep of
    # test_listen_forever_keeps_trying and makes that one flaky
    t = beheer.start_watchdog(s, every=0.01, exit=lambda code: exited.set())
    assert exited.wait(2), 'the watchdog calls exit'
    t.join(2)
    assert not t.is_alive()
    assert dt.datetime.now(UTC) - real_now < dt.timedelta(seconds=5)


def test_heartbeat_pings_ok_or_fail(tmp_path, monkeypatch):
    sent = []

    class Resp:
        def read(self):
            return b''

    def fake_urlopen(req, timeout=20):
        sent.append((req.full_url, req.data))
        return Resp()

    monkeypatch.setattr(beheer.urllib.request, 'urlopen', fake_urlopen)
    monkeypatch.setattr(beheer, 'disk_problem', lambda path: None)
    assert beheer.heartbeat(str(tmp_path), 'https://hc.example/abc', get=lambda url: (200, b'{}')) == 'ok'
    assert sent[-1][0] == 'https://hc.example/abc'
    r = beheer.heartbeat(str(tmp_path), 'https://hc.example/abc/', get=lambda url: (503, b'{}'))
    assert r == '/health gaf 503' and sent[-1][0] == 'https://hc.example/abc/fail' and sent[-1][1] == b'/health gaf 503'

    def down(url):
        raise OSError('verbinding geweigerd')
    monkeypatch.setattr(beheer, 'disk_problem', lambda path: 'schijf bijna vol: 2.0 GB vrij (3%)')
    r = beheer.heartbeat(str(tmp_path), 'https://hc.example/abc', get=down)
    assert '/health onbereikbaar' in r and 'schijf bijna vol' in r and sent[-1][0].endswith('/fail')
    n = len(sent)
    monkeypatch.setattr(beheer, 'disk_problem', lambda path: None)
    assert beheer.heartbeat(str(tmp_path), '', get=lambda url: (200, b'')) == 'ok' and len(sent) == n, 'no address, no ping'


def test_disk_problem_thresholds(monkeypatch):
    usage = types.SimpleNamespace(total=64e9, used=0, free=20e9)
    monkeypatch.setattr(beheer.shutil, 'disk_usage', lambda p: usage)
    assert beheer.disk_problem('/') is None
    usage.free = 5e9
    assert 'bijna vol' in beheer.disk_problem('/'), 'under 10 %'
    usage.total, usage.free = 20e9, 2.5e9
    assert 'bijna vol' in beheer.disk_problem('/'), 'under 3 GB'


def make_db(path, rows):
    con = sqlite3.connect(path)
    con.execute('CREATE TABLE obs (station TEXT, t INTEGER, ta REAL)')
    con.executemany('INSERT INTO obs VALUES (?, ?, ?)', rows)
    con.commit()
    return con


def test_backup_restore_and_keep(tmp_path):
    data = tmp_path / 'data'
    data.mkdir()
    live = make_db(str(data / 'metingen.sqlite'), [('06240', 1, 6.1), ('06260', 1, 5.4)])  # stays open, as on the server
    make_db(str(data / 'modelruns.sqlite'), [('06240', 2, 7.0)]).close()
    days = [dt.datetime(2026, 12, d, 3, 0, tzinfo=UTC) for d in (1, 2, 3, 4, 5)]
    for d in days:
        written = beheer.backup(str(data), keep=3, now=d)
    assert sorted(os.listdir(data / 'reservekopie')) == ['20261203', '20261204', '20261205'], 'the newest 3 nights stay'
    assert [os.path.basename(p) for p in written] == ['metingen.sqlite.gz', 'modelruns.sqlite.gz']
    back = tmp_path / 'terug.sqlite'
    beheer.restore(written[0], str(back))
    con = sqlite3.connect(str(back))
    assert con.execute('SELECT COUNT(*), SUM(ta) FROM obs').fetchone() == (2, pytest.approx(11.5))
    assert con.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
    con.close()
    live.close()


def test_backup_without_databases_writes_nothing(tmp_path):
    assert beheer.backup(str(tmp_path), now=NOW) == []


def two_nights(tmp_path):
    data = tmp_path / 'data'
    data.mkdir()
    make_db(str(data / 'metingen.sqlite'), [('06240', 1, 6.1), ('06260', 1, 5.4)]).close()
    make_db(str(data / 'modelruns.sqlite'), [('06240', 2, 7.0)]).close()
    for d in (4, 5):
        beheer.backup(str(data), now=dt.datetime(2026, 12, d, 2, 40, tzinfo=UTC))
    return data


def test_offsite_sends_the_newest_night_unpacked_and_stamps_after_check(tmp_path):
    data = two_nights(tmp_path)
    calls, seen = [], {}

    def fake_run(cmd, check):
        assert check and cmd[0] == 'restic'
        calls.append(cmd[1:])
        if cmd[1] == 'backup':  # restic gets plain databases, so it only stores what changed since the last night
            stage = cmd[-1]
            seen['files'] = sorted(os.listdir(stage))
            con = sqlite3.connect(os.path.join(stage, 'metingen.sqlite'))
            seen['rows'] = con.execute('SELECT COUNT(*) FROM obs').fetchone()[0]
            con.close()
    assert beheer.offsite(str(data), run=fake_run, now=NOW) == 'nacht 20261205 staat in R2'
    assert [c[0] for c in calls] == ['unlock', 'backup', 'forget', 'check']
    assert calls[1][:4] == ['backup', '--host', 'regen', '--tag'] and calls[1][4] == '20261205'
    assert calls[1][-1] == str(data / 'reservekopie' / 'buiten'), 'the same path every night'
    assert calls[2] == ['forget', '--host', 'regen', '--keep-daily', '7', '--keep-weekly', '4', '--keep-monthly', '12', '--prune']
    assert seen == {'files': ['metingen.sqlite', 'modelruns.sqlite'], 'rows': 2}
    assert not (data / 'reservekopie' / 'buiten').exists(), 'the unpacked copy does not stay'
    assert (data / 'reservekopie' / 'buiten.ok').read_text(encoding='utf-8').startswith('2026-12-06T12:00')
    beheer.backup(str(data), keep=1, now=dt.datetime(2026, 12, 6, 2, 40, tzinfo=UTC))
    assert sorted(os.listdir(data / 'reservekopie')) == ['20261206', 'buiten.ok'], 'the nightly clean-up leaves the stamp'


def test_offsite_failure_leaves_no_stamp(tmp_path):
    import subprocess
    data = two_nights(tmp_path)

    def failing(cmd, check):
        if cmd[1] == 'check':
            raise subprocess.CalledProcessError(1, cmd)
    with pytest.raises(subprocess.CalledProcessError):
        beheer.offsite(str(data), run=failing, now=NOW)
    assert sorted(os.listdir(data / 'reservekopie')) == ['20261204', '20261205'], 'no stamp, no unpacked copy left'
    empty = tmp_path / 'leeg'
    (empty / 'reservekopie').mkdir(parents=True)
    with pytest.raises(RuntimeError, match='geen reservekopie'):
        beheer.offsite(str(empty), run=failing)


def test_heartbeat_says_when_a_copy_is_too_old(tmp_path):
    data = two_nights(tmp_path)
    root = data / 'reservekopie'
    now = dt.datetime.now(UTC)
    assert beheer.backup_problems(str(data), now) == [], 'fresh copies, and no stamp yet: R2 is not checked'
    old = (now - dt.timedelta(hours=30)).timestamp()
    for p in root.glob('*/*.gz'):
        os.utime(p, (old, old))
    assert beheer.backup_problems(str(data), now) == ['reservekopie op de server is 30 uur oud']
    (root / 'buiten.ok').write_text('x', encoding='utf-8')
    os.utime(root / 'buiten.ok', (old, old))
    probs = beheer.backup_problems(str(data), now)
    assert probs[-1] == 'reservekopie buiten de server is 30 uur oud' and len(probs) == 2
    for p in root.glob('*/*.gz'):
        p.unlink()
    assert beheer.backup_problems(str(data), now)[0] == 'reservekopie op de server ontbreekt'
    assert beheer.backup_problems(str(tmp_path / 'leeg'), now) == [], 'locally there is no reservekopie/ at all'


def test_version(tmp_path):
    p = tmp_path / 'VERSIE'
    assert beheer.version(str(p)) is None
    p.write_text('c967cfe 2026-12-06\n', encoding='utf-8')
    assert beheer.version(str(p)) == 'c967cfe 2026-12-06'


def test_listen_forever_keeps_trying(monkeypatch):
    """A first connection that fails raises nothing (connect_async), and a client that stops is started again."""
    import paho.mqtt.client as mqtt
    made, sleeps = [], []

    class FakeClient:
        def __init__(self, *a, **k):
            made.append(self)
            self.connected_async = None

        def tls_set(self, **k): pass
        def username_pw_set(self, *a): pass
        def reconnect_delay_set(self, **k): pass

        def connect_async(self, host, port, **k):
            self.connected_async = (host, port)

        def connect(self, *a, **k):
            raise AssertionError('connect() raises when the broker is away; connect_async must be used')

        def loop_forever(self, retry_first_connection=False):
            assert retry_first_connection, 'the first connection is retried too'
            if len(made) == 1:
                raise OSError('broker onbereikbaar')
            return 0

    class Stop(Exception):
        pass

    def fake_sleep(s):
        sleeps.append(s)
        if len(sleeps) >= 2:
            raise Stop

    monkeypatch.setattr(mqtt, 'Client', FakeClient)
    monkeypatch.setattr(beheer.time, 'sleep', fake_sleep)
    with pytest.raises(Stop):
        beheer.listen_forever('id', 'key', ['t'], lambda topic, payload: None, restart_after=60)
    assert len(made) == 2 and made[0].connected_async == ('mqtt.dataplatform.knmi.nl', 443) and sleeps == [60, 60]


def test_ingest_worker_survives_an_error(tmp_path, monkeypatch):
    s = Settings(api_key='', notify_key='', mqtt_client_id='x', data_dir=str(tmp_path))
    ing = Ingest(s, Store())
    done = queue.Queue()

    def fetch(src, name):
        if name == 'kapot':
            raise RuntimeError('onverwacht')
        done.put(name)

    monkeypatch.setattr(ing, 'fetch', fetch)
    threading.Thread(target=ing._worker, daemon=True).start()
    ing.jobs.put((types.SimpleNamespace(kind='radar'), 'kapot'))
    ing.jobs.put((types.SimpleNamespace(kind='radar'), 'goed'))
    assert done.get(timeout=2) == 'goed', 'the next notification is still handled'
    time.sleep(0.01)


def test_ecmwf_request_is_tried_again_after_a_dropped_connection():
    import http.client
    import urllib.error
    from regen_backend import ecmwf as ec
    calls, waits = [], []

    def flaky(url, headers=None, timeout=120):
        calls.append(url)
        if len(calls) <= 2:
            raise http.client.RemoteDisconnected('Remote end closed connection without response')
        return b'ok', {}

    assert ec.get_patiently('https://x/a.grib2', get=flaky, sleep=waits.append) == (b'ok', {})
    assert len(calls) == 3 and waits == [5, 20]

    def missing(url, headers=None, timeout=120):
        raise urllib.error.HTTPError(url, 404, 'Not Found', {}, None)
    waits.clear()
    with pytest.raises(urllib.error.HTTPError):
        ec.get_patiently('https://x/b', get=missing, sleep=waits.append)
    assert waits == [], 'a missing file is not asked again'

    def always_down(url, headers=None, timeout=120):
        raise ConnectionResetError('weg')
    waits.clear()
    with pytest.raises(ConnectionResetError):
        ec.get_patiently('https://x/c', get=always_down, sleep=waits.append)
    assert waits == [5, 20, 60], 'four tries in all'


def test_ecmwf_run_gets_a_new_round_after_two_hours(tmp_path, monkeypatch):
    from regen_backend import models
    run = dt.datetime(2026, 12, 6, 0, tzinfo=UTC)
    monkeypatch.setattr(models.ecmwf, 'latest_run', lambda now: run)
    s = Settings(api_key='x', notify_key='', mqtt_client_id='x', data_dir=str(tmp_path))
    w = models.ModelWorker(s, client=object(), wait=0)
    attempts = []

    def failing(r, store):
        attempts.append(r)
        raise OSError('Remote end closed connection without response')

    t0 = dt.datetime(2026, 12, 6, 9, 0, tzinfo=UTC)
    assert w.ecmwf_once(t0, process=failing) is None and len(attempts) == models.MAX_TRIES
    assert w.ecmwf_once(t0 + dt.timedelta(minutes=30), process=failing) is None and len(attempts) == 4, 'a pause first'
    # the stamp is the real time of the last attempt; two hours later a new round starts
    later = dt.datetime.now(UTC) + dt.timedelta(hours=2, seconds=5)
    assert w.ecmwf_once(later, process=failing) is None and len(attempts) == 8
    meta = {'run': run.isoformat(), 'seconds': 1, 'megabytes': 1, 'members': [1]}
    assert w.ecmwf_once(later + dt.timedelta(hours=2), process=lambda r, st: attempts.append(r) or meta) is meta
    assert 'ecmwf-2026120600' not in w.tries() and 'ecmwf-2026120600@' not in w.tries(), 'cleared after success'
    # three rounds at most
    w._set_tries('ecmwf-2026120600', 12)
    n = len(attempts)
    assert w.ecmwf_once(later + dt.timedelta(hours=9), process=failing) is None and len(attempts) == n


def test_knmi_error_codes_and_what_counts_as_throttling():
    import urllib.error
    from regen_backend.knmi import KnmiError, is_throttle
    assert is_throttle(KnmiError('429 bij …', 429)) and is_throttle(KnmiError('503 bij …', 503))
    assert not is_throttle(KnmiError('404 bij …', 404)) and not is_throttle(KnmiError('geen sleutel'))
    assert is_throttle(urllib.error.URLError('weg')) and is_throttle(TimeoutError()) and not is_throttle(ValueError())


def test_user_agent_says_how_to_reach_us(monkeypatch):
    from regen_backend import knmi
    monkeypatch.delenv('REGEN_CONTACT', raising=False)
    assert knmi.user_agent() == 'regen-backend/0.2 (+https://github.com/ImaMeijer/regen)'
    monkeypatch.setenv('REGEN_CONTACT', 'support@regenapp.nl')
    assert knmi.user_agent() == 'regen-backend/0.2 (+https://github.com/ImaMeijer/regen; support@regenapp.nl)'


def test_deprecation_header_is_kept_per_dataset_and_shown_by_health(tmp_path, monkeypatch):
    from starlette.testclient import TestClient
    from regen_backend import knmi
    from regen_backend.api import create_app
    path = tmp_path / knmi.DEPRECATION_FILE
    c = knmi.OpenDataClient('sleutel', deprecation_file=str(path))

    class Resp:
        def __init__(self, headers):
            self.headers = headers

        def read(self):
            return b'{}'

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    answers = [Resp({'X-KNMI-Deprecation': 'version 1.0 retires on 2027-06-01'}), Resp({})]
    monkeypatch.setattr(knmi.urllib.request, 'urlopen', lambda req, timeout=60: answers.pop(0))
    c._get(f'{knmi.API}/datasets/harmonie_arome_cy43_p1/versions/1.0/files?maxKeys=1')
    c._get(f'{knmi.API}/datasets/radar_forecast/versions/2.0/files?maxKeys=1')
    seen = knmi.read_deprecations(str(path))
    assert list(seen) == ['harmonie_arome_cy43_p1/1.0'] and seen['harmonie_arome_cy43_p1/1.0']['value'].startswith('version 1.0')
    body = TestClient(create_app(Store(), data_dir=str(tmp_path))).get('/health').json()
    assert body['knmi_deprecation'] == seen
    assert 'knmi_deprecation' not in TestClient(create_app(Store(), data_dir=str(tmp_path / 'leeg'))).get('/health').json()


def test_backfill_waits_after_429_and_stops_after_four(tmp_path):
    """Fair use of the KNMI: wait after a 429 or 5xx, longer each time, never keep asking a server that says 429."""
    from regen_backend import ingest as ing_mod
    from regen_backend.history import History
    from regen_backend.knmi import KnmiError
    s = Settings(api_key='', notify_key='', mqtt_client_id='x', data_dir=str(tmp_path))
    store = Store()
    obs = next(src for src in ing_mod.SOURCES if src.kind == 'observations')
    now = dt.datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
    store.put('observations', object(), now - dt.timedelta(minutes=10), 'KMDS__OPER_P___10M_OBS_L2_202612071150.nc')

    class Throttled:
        downloads = 0

        def after(self, dataset, version, start_after, max_keys=500):
            t = now - dt.timedelta(hours=3)
            names = []
            while t < now:
                names.append(f"KMDS__OPER_P___10M_OBS_L2_{t.strftime('%Y%m%d%H%M')}.nc")
                t += dt.timedelta(minutes=10)
            return names

        def download(self, *a):
            Throttled.downloads += 1
            raise KnmiError('429 bij …: Too Many Requests', 429)

    i = ing_mod.Ingest(s, store, client=Throttled(), history=History(s.data_dir))
    i.SOURCES = [obs]
    waits = []
    i._sleep = waits.append
    assert i.backfill(now=now, hours=3) == 0
    assert waits == [60, 120, 240], 'growing waits, then it stops'
    assert Throttled.downloads == 4, 'never more than four requests that get a 429'
