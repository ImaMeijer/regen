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
    beheer.start_watchdog(s, every=0.01, exit=lambda code: exited.set())
    assert exited.wait(2), 'the watchdog calls exit'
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
