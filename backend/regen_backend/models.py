"""The model worker (fase 2): a process of its own next to the API (`python -m regen_backend modellen`, service
regen-modellen), so that reading 1 to 2,3 GB an hour never slows the answers of the API.

It listens to the KNMI Notification Service for new HARMONIE files (a client id of its own, so it never pushes the
API's MQTT session out), streams each new tar from the KNMI, keeps the Netherlands of it on disk (harmonie.py) and
leaves the rest. After a start it catches up once: the newest runs, and for the deterministic model also the run of
a day ago, so that the hours of today that have passed are covered from the first minute. KNMI fair use: one
download per new file, never one it already has, and waiting longer after every failure.

The ECMWF ensemble (ecmwf.py) has no notifications: every half hour one small request asks whether a newer run of
00 or 12 UTC is complete; then the 9 fields of its 47 steps are fetched (about 10,6 GB, twice a day)."""
from __future__ import annotations

import datetime as dt
import json
import logging
import os
import queue
import re
import ssl
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Callable

from . import ecmwf
from .config import Settings
from .harmonie import RunStore, process_deterministic, process_ensemble
from .ingest import filename_from_event
from .knmi import OpenDataClient
from .verification import RunArchive

log = logging.getLogger('regen.modellen')
UTC = dt.timezone.utc


@dataclass(frozen=True)
class ModelSource:
    kind: str
    dataset: str
    version: str
    process: Callable
    keep: dt.timedelta       # runs older than this (from the newest) go
    newest: int              # how many of the newest files to have after a start
    also_hours_back: int     # and one file that started this many hours ago (0 = not)


SOURCES = [
    ModelSource('harmonie', 'harmonie_arome_cy43_p1', '1.0', process_deterministic, dt.timedelta(hours=30), 2, 27),
    ModelSource('harmonie_eps', 'harmonie_arome_cy43_p2a', '1.0', process_ensemble, dt.timedelta(hours=7), 6, 0),
]
BY_TOPIC = {f'dataplatform/file/v1/{s.dataset}/{s.version}/created': s for s in SOURCES}
_RUN = re.compile(r'_(\d{10})\.tar$')


def run_of(filename: str) -> dt.datetime | None:
    """HARM43_V1_P1_2026120313.tar, harm43_v1_P2a_2026120313.tar -> 2026-12-03 13:00 UTC."""
    m = _RUN.search(filename)
    return dt.datetime.strptime(m.group(1), '%Y%m%d%H').replace(tzinfo=UTC) if m else None


ECMWF_KEEP = dt.timedelta(hours=24)   # the newest run and the one before
MAX_TRIES = 4   # attempts per file, counted on disk: also a crash (out of memory) counts, so a restart never loops


def stores(data_dir: str) -> dict[str, RunStore]:
    out = {s.kind: RunStore(os.path.join(data_dir, 'modellen', s.kind), s.keep) for s in SOURCES}
    out['ecmwf'] = RunStore(os.path.join(data_dir, 'modellen', 'ecmwf'), ECMWF_KEEP)
    return out


class ModelWorker:
    def __init__(self, settings: Settings, client: OpenDataClient | None = None, retries: int = 4, wait: float = 30):
        self.s = settings
        self.client = client or OpenDataClient(settings.api_key, timeout=300)
        self.stores = stores(settings.data_dir)
        self.archive = RunArchive(settings.data_dir)
        self.jobs: queue.Queue[tuple[ModelSource, str]] = queue.Queue()
        self.retries, self.wait = retries, wait

    # ---- attempts per file, kept on disk so that they survive a crash and a restart ----
    def _tries_path(self) -> str:
        return os.path.join(self.s.data_dir, 'modellen', 'pogingen.json')

    def tries(self) -> dict:
        try:
            with open(self._tries_path(), encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def _set_tries(self, key: str, n: int | None) -> None:
        t = self.tries()
        if n is None:
            t.pop(key, None)
        else:
            t[key] = n
        if len(t) > 200:   # old entries: keep the newest names
            t = dict(sorted(t.items())[-200:])
        os.makedirs(os.path.dirname(self._tries_path()), exist_ok=True)
        tmp = self._tries_path() + '.part'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(t, f)
        os.replace(tmp, self._tries_path())

    def given_up(self, key: str) -> bool:
        return self.tries().get(key, 0) >= MAX_TRIES

    def wanted(self, src: ModelSource, filename: str, now: dt.datetime | None = None) -> bool:
        run = run_of(filename)
        if run is None or not filename.endswith('.tar'):
            return False
        store = self.stores[src.kind]
        idx = store.index(force=True)
        newest = dt.datetime.fromisoformat(idx[0]['run']) if idx else None
        if newest and run < newest - src.keep:
            return False   # too old to be kept (a late, replayed notification)
        if self.given_up(filename):
            log.warning('%s: %s overgeslagen na %d mislukte pogingen', src.kind, filename, MAX_TRIES)
            return False
        return not store.has(run.strftime('%Y%m%d%H'))

    def handle(self, src: ModelSource, filename: str) -> dict | None:
        if not self.wanted(src, filename):
            return None
        delay = self.wait
        for attempt in range(1, self.retries + 1):
            done = self.tries().get(filename, 0)
            if done >= MAX_TRIES:
                return None
            self._set_tries(filename, done + 1)   # before: a crash halfway counts too
            t0 = time.monotonic()
            try:
                with self.client.open_stream(src.dataset, src.version, filename) as stream:
                    meta = src.process(stream, self.stores[src.kind], filename)
                self._set_tries(filename, None)
                log.info('%s: %s verwerkt in %.0f s (run %s, %d stappen%s)', src.kind, filename, time.monotonic() - t0,
                         meta['run'], meta['steps'], f", leden {meta['members']}" if meta.get('members') else '')
                self.keep_on_stations(src, meta)
                return meta
            except Exception as e:  # noqa: BLE001 - one bad file must not stop the worker
                log.warning('%s: %s mislukt (poging %d van %d): %s', src.kind, filename, attempt, self.retries, e)
                if attempt < self.retries:
                    time.sleep(delay)
                    delay *= 2   # KNMI fair use: wait longer after every failure
        return None

    def keep_on_stations(self, src: ModelSource, meta: dict) -> None:
        """The run on the KNMI stations, for checking it later (verification.py); never stops the processing."""
        try:
            store = self.stores[src.kind]
            n = self.archive.add_ensemble(store) if src.kind == 'harmonie_eps' else self.archive.add_deterministic(store, meta)
            log.info('%s: %d rijen op de stations bewaard', src.kind, n)
        except Exception:  # noqa: BLE001
            log.exception('%s: bewaren op de stations mislukt', src.kind)

    def catch_up(self, now: dt.datetime | None = None) -> list[str]:
        """What a start needs: the newest files of each source, and for HARMONIE one run of a day ago."""
        now = now or dt.datetime.now(UTC)
        queued = []
        for src in SOURCES:
            try:
                names = self.client.latest(src.dataset, src.version, max(src.newest, 1) + (40 if src.also_hours_back else 0), '.tar')
            except Exception as e:  # noqa: BLE001
                log.warning('%s: lijst ophalen mislukt: %s', src.kind, e)
                continue
            names = sorted((n for n in names if run_of(n)), key=run_of, reverse=True)
            pick = names[:src.newest]
            if src.also_hours_back:
                back = now.replace(minute=0, second=0, microsecond=0) - dt.timedelta(hours=src.also_hours_back)
                older = [n for n in names if run_of(n) <= back]
                if older:
                    pick.append(older[0])
            for n in pick:
                if self.wanted(src, n, now):
                    self.jobs.put((src, n))
                    queued.append(n)
        return queued

    # ---- ECMWF: every half hour a look whether a newer run is complete ----
    def ecmwf_once(self, now: dt.datetime | None = None) -> dict | None:
        run = ecmwf.latest_run(now or dt.datetime.now(UTC))
        store = self.stores['ecmwf']
        if run is None or store.has(run.strftime('%Y%m%d%H')):
            return None
        key = 'ecmwf-' + run.strftime('%Y%m%d%H')
        delay = self.wait
        for attempt in range(1, self.retries + 1):
            done = self.tries().get(key, 0)
            if done >= MAX_TRIES:
                log.warning('ecmwf: run %s overgeslagen na %d mislukte pogingen', run.isoformat(), MAX_TRIES)
                return None
            self._set_tries(key, done + 1)
            try:
                meta = ecmwf.process_run(run, store)
                self._set_tries(key, None)
                log.info('ecmwf: run %s verwerkt in %d s, %d MB, %d leden', meta['run'], meta['seconds'], meta['megabytes'], len(meta['members']))
                return meta
            except Exception as e:  # noqa: BLE001
                log.warning('ecmwf: run %s mislukt (poging %d van %d): %s', run.isoformat(), attempt, self.retries, e)
                if attempt < self.retries:
                    time.sleep(delay)
                    delay *= 2
        return None

    def ecmwf_loop(self, every: float = 1800) -> None:
        while True:
            try:
                self.ecmwf_once()
            except Exception:  # noqa: BLE001
                log.exception('ecmwf')
            time.sleep(every)

    # ---- live: KNMI Notification Service ----
    def on_message(self, topic: str, payload: bytes) -> None:
        src = BY_TOPIC.get(topic)
        name = filename_from_event(payload) if src else None
        if src and name:
            self.jobs.put((src, name))

    def work(self) -> None:
        while True:
            src, name = self.jobs.get()
            try:
                self.handle(src, name)
            except Exception:  # noqa: BLE001
                log.exception('%s: %s', src.kind, name)

    def _client_id(self) -> str:
        path = os.path.join(self.s.data_dir, 'mqtt-client-id-modellen')
        if os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                return f.read().strip()
        os.makedirs(self.s.data_dir, exist_ok=True)
        cid = 'regen-modellen-' + str(uuid.uuid4())
        with open(path, 'w', encoding='utf-8') as f:
            f.write(cid)
        return cid

    def listen(self) -> None:
        import paho.mqtt.client as mqtt
        from paho.mqtt.packettypes import PacketTypes
        from paho.mqtt.properties import Properties

        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=self._client_id(), protocol=mqtt.MQTTv5, transport='websockets')
        c.tls_set(tls_version=ssl.PROTOCOL_TLS_CLIENT)
        c.username_pw_set('token', self.s.notify_key)

        def on_connect(client, userdata, flags, reason_code, props=None):
            log.info('MQTT verbonden (%s), sessie aanwezig: %s', reason_code, getattr(flags, 'session_present', '?'))
            for topic in BY_TOPIC:
                client.subscribe(topic, qos=1)

        c.on_connect = on_connect
        c.on_message = lambda client, userdata, msg: self.on_message(msg.topic, msg.payload)
        props = Properties(PacketTypes.CONNECT)
        props.SessionExpiryInterval = 24 * 3600
        c.reconnect_delay_set(min_delay=5, max_delay=300)
        c.connect('mqtt.dataplatform.knmi.nl', 443, keepalive=60, clean_start=False, properties=props)
        c.loop_forever(retry_first_connection=True)

    def run_forever(self, catch_up: bool = True) -> None:
        threading.Thread(target=self.work, name='modellen-werk', daemon=True).start()
        threading.Thread(target=self.ecmwf_loop, name='ecmwf', daemon=True).start()
        if catch_up:
            log.info('inhalen: %s', ', '.join(self.catch_up()) or 'niets')
        if self.s.notify_key:
            self.listen()
        else:
            log.warning('geen KNMI_NOTIFY_KEY: geen nieuwe runs (alleen het inhalen bij het starten)')
            while True:
                time.sleep(3600)
