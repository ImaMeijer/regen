"""Getting KNMI files in: once at start-up (the newest file per source), then live through the KNMI Notification
Service (MQTT over WebSockets). Polling the API instead counts as abuse under KNMI fair use, so without a
notification key the server only reads what is already on disk plus one start-up fetch.

Every file of the observations and the measured radar also goes to the history (history.py). After a start,
backfill() fetches the files of the last day that the history misses, once, in name order."""
from __future__ import annotations

import datetime as dt
import glob
import json
import logging
import os
import queue
import shutil
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Callable

from .beheer import listen_forever
from .config import Settings
from .history import PAST_HOURS, History, floor_hour, name_at, time_in_name
from .knmi import DEPRECATION_FILE, OpenDataClient, is_throttle
from .observations import read_observations
from .radar import read_nowcast, read_rtcor
from .store import Store, utcnow
from .weather_warnings import read_warnings

log = logging.getLogger('regen.ingest')


@dataclass(frozen=True)
class Source:
    kind: str
    dataset: str
    version: str
    suffix: str
    read: Callable[[str], object]
    time_of: Callable[[object], object]
    step: dt.timedelta | None = None                # a file every step: kept in the history, filled in after a start
    keep: Callable[[object], object] = lambda v: v  # what the store keeps of the newest file


# 3 December 2026, 19:00 UTC: the KNMI first put the 10-minute file there almost empty (91 kB, no land station at all)
# and the full one a few minutes later under the same name. Such a file is refused (Ingest.incomplete_reason) and
# fetched again after a while.
RETRY_INCOMPLETE = (300, 3)   # seconds to wait, and how many times
# Fair use of the KNMI (7 December 2026): after a 429 (too many requests), a 5xx or a lost connection wait before asking
# again, longer after every next one, and never keep asking a server that says 429. The backfill used to go straight
# on to the next file. Now it waits BACKFILL_WAIT, doubling up to BACKFILL_WAIT_MAX, and stops after BACKFILL_GIVE_UP
# such errors in a row; the live notifications go on, and the next start fills in the rest.
BACKFILL_WAIT, BACKFILL_WAIT_MAX, BACKFILL_GIVE_UP = 60, 600, 4


def _temp_stations(obs) -> int:
    return sum(1 for s in obs.stations if s.get('temp') is not None)


class Incomplete(Exception):
    pass


SOURCES = [
    Source('nowcast', 'radar_forecast', '2.0', '.h5', read_nowcast, lambda v: v.issued),
    Source('observations', '10-minute-in-situ-meteorological-observations', '1.0', '.nc', read_observations, lambda v: v.time,
           step=dt.timedelta(minutes=10)),
    Source('warnings', 'KNMI-public-weather-warnings', '1.0', '.json', read_warnings, lambda v: v.issued),
    # the measured radar, for the hours that have passed: the history keeps the image, the store only its time (/health)
    Source('radar_obs', 'nl_rdr_data_rtcor_5m', '1.0', '.h5', read_rtcor, lambda v: v.end,
           step=dt.timedelta(minutes=5), keep=lambda v: None),
]
BY_TOPIC = {f'dataplatform/file/v1/{s.dataset}/{s.version}/created': s for s in SOURCES}
BY_KIND = {s.kind: s for s in SOURCES}


class Ingest:
    def __init__(self, settings: Settings, store: Store, client: OpenDataClient | None = None,
                 history: History | None = None):
        self.s, self.store, self.history = settings, store, history
        self.client = client or (OpenDataClient(settings.api_key, deprecation_file=os.path.join(settings.data_dir, DEPRECATION_FILE))
                                 if settings.api_key else None)
        self._sleep = time.sleep
        self.jobs: queue.Queue[tuple[Source, str]] = queue.Queue()
        self.incomplete: dict[str, int] = {}   # file name -> times it came in incomplete

    def _dir(self, src: Source) -> str:
        return os.path.join(self.s.data_dir, src.dataset)

    def load(self, src: Source, path: str, quiet: bool = False) -> bool:
        """Read a file: into the history (every file of a source with a step), and into the store when it is the
        newest. True when the store took it."""
        try:
            value = src.read(path)
            problem = self.incomplete_reason(src, value)
            if problem:
                raise Incomplete(problem)
            if self.history and src.step:
                self.history.add(src.kind, value)
        except Incomplete as e:   # not into the store nor the history: the full file follows (fetch tries again)
            name = os.path.basename(path)
            self.incomplete[name] = self.incomplete.get(name, 0) + 1
            log.warning('%s: %s overgeslagen, %s', src.kind, name, e)
            self.store.fail(src.kind, f'{name}: {e}')
            return False
        except Exception as e:  # noqa: BLE001 - a bad file must not stop the server
            log.exception('kon %s niet lezen', path)
            self.store.fail(src.kind, f'{os.path.basename(path)}: {e}')
            return False
        changed = self.store.put(src.kind, src.keep(value), src.time_of(value), os.path.basename(path))
        if not quiet:
            log.info('%s: %s %s', src.kind, os.path.basename(path), 'geladen' if changed else 'ouder dan het nieuwste, alleen bewaard')
        return changed

    def incomplete_reason(self, src: Source, value) -> str | None:
        """Observations without a single land station with a temperature, or with fewer than half of the newest
        good file, are not complete yet; None for anything else."""
        if src.kind != 'observations':
            return None
        n = _temp_stations(value)
        cur = self.store.get(src.kind)
        prev = _temp_stations(cur.value) if cur and cur.value is not None else 0
        if n == 0:
            return 'onvolledig: geen enkel station met temperatuur'
        if prev and n < prev / 2:
            return f'onvolledig: {n} stations met temperatuur, het vorige bestand had er {prev}'
        return None

    def load_from_disk(self) -> None:
        """Newest file per source already on disk: data right after a restart, without a request to the KNMI. When
        the newest is not complete (refused), the one before it."""
        for src in SOURCES:
            for path in sorted(glob.glob(os.path.join(self._dir(src), '*' + src.suffix)), reverse=True):
                if self.load(src, path):
                    break

    def fetch(self, src: Source, filename: str) -> None:
        if not filename.endswith(src.suffix):
            return  # the warnings dataset also publishes CAP XML
        target = os.path.join(self._dir(src), filename)
        cur = self.store.get(src.kind)
        if cur and cur.filename == filename and os.path.exists(target):
            return  # already read (from disk at start-up, or a repeated notification)
        t = time_in_name(filename)
        if self.history and src.step and t and cur and cur.data_time >= t and self.history.has(src.kind, t):
            return  # a replayed notification for a file the history already has
        try:
            if not os.path.exists(target):
                if not self.client:
                    raise RuntimeError('geen KNMI_API_KEY')
                self.client.download(src.dataset, src.version, filename, self._dir(src))
        except Exception as e:  # noqa: BLE001
            log.warning('%s: downloaden van %s mislukt: %s', src.kind, filename, e)
            self.store.fail(src.kind, f'downloaden mislukt: {e}')
            return
        self.load(src, target)
        if filename in self.incomplete:   # remove it, and fetch it again in a while: the KNMI replaces it
            try:
                os.remove(target)
            except OSError:
                pass
            wait, times = RETRY_INCOMPLETE
            if self.incomplete[filename] <= times:
                t = threading.Timer(wait, self.jobs.put, args=((src, filename),))
                t.daemon = True
                t.start()
            return
        self._prune(src)

    def _prune(self, src: Source) -> None:
        files = sorted(glob.glob(os.path.join(self._dir(src), '*' + src.suffix)))
        for old in files[:-self.s.keep_files]:
            try:
                os.remove(old)
            except OSError:
                pass

    def fetch_latest(self) -> None:
        """One listing per source: the newest file, or when that one is not complete yet, the newest before it that
        is. Used at start-up and by `python -m regen_backend fetch`."""
        for src in SOURCES:
            try:
                names = self.client.latest(src.dataset, src.version, 3, src.suffix) if self.client else []
            except Exception as e:  # noqa: BLE001
                log.warning('%s: lijst ophalen mislukt: %s', src.kind, e)
                self.store.fail(src.kind, f'lijst ophalen mislukt: {e}')
                continue
            for name in names:
                self.fetch(src, name)
                if name not in self.incomplete:
                    break

    def backfill(self, now: dt.datetime | None = None, hours: int = PAST_HOURS + 1) -> int:
        """Fetch the files of the last `hours` hours (default PAST_HOURS + 1) that the history misses: after a start, or after a gap in
        the notifications longer than the 24 hours the KNMI keeps them. One listing per few hundred names, then one
        download per missing file; a whole day is about 470 requests (a registered key may do 1.000 an hour).
        Downloads go to a folder of their own, so pruning by the live thread cannot remove one before it is read.
        Returns the number of files read."""
        if not self.history or not self.client or hours <= 0:
            return 0
        now = now or utcnow()
        done, errors, wait = 0, 0, BACKFILL_WAIT

        def throttled(e: Exception) -> bool:
            """True when the backfill has to stop; waits first when it may go on."""
            nonlocal errors, wait
            if not is_throttle(e):
                return False
            errors += 1
            if errors >= BACKFILL_GIVE_UP:
                log.warning('aanvullen gestopt na %d fouten op rij (%s); de rest volgt bij de volgende start', errors, e)
                return True
            log.info('aanvullen wacht %d s na: %s', wait, e)
            self._sleep(wait)
            wait = min(wait * 2, BACKFILL_WAIT_MAX)
            return False

        stop = False
        for src in SOURCES:
            if stop:
                break
            cur = self.store.get(src.kind)
            if not src.step or not cur:
                continue  # without a file name to build the others from (the start-up fetch failed; the log says why)
            first = floor_hour(now) - dt.timedelta(hours=hours)
            wanted, t = set(), first + src.step  # the file ending at `first` belongs to the hour before
            while t <= now - src.step:
                if not self.history.has(src.kind, t):
                    wanted.add(t)
                t += src.step
            if not wanted:
                continue
            log.info('%s: %d bestanden aanvullen vanaf %s', src.kind, len(wanted), min(wanted).isoformat())
            last = max(wanted)
            tmp = tempfile.mkdtemp(prefix='aanvullen-', dir=self.s.data_dir)
            try:
                after = name_at(cur.filename, min(wanted) - src.step)
                while wanted and not stop:
                    try:
                        names = [n for n in self.client.after(src.dataset, src.version, after) if n.endswith(src.suffix)]
                    except Exception as e:  # noqa: BLE001
                        log.warning('%s: lijst voor aanvullen mislukt: %s', src.kind, e)
                        stop = throttled(e)
                        break
                    for name in names:
                        t = time_in_name(name)
                        if t not in wanted:
                            continue
                        wanted.discard(t)
                        if self.history.has(src.kind, t):
                            continue  # came in live meanwhile
                        try:
                            path = self.client.download(src.dataset, src.version, name, tmp)
                        except Exception as e:  # noqa: BLE001
                            log.warning('%s: aanvullen van %s mislukt: %s', src.kind, name, e)
                            if throttled(e):
                                stop = True
                                break
                            continue
                        errors, wait = 0, BACKFILL_WAIT
                        self.load(src, path, quiet=True)
                        os.remove(path)
                        done += 1
                    if stop or not names or (time_in_name(names[-1]) or last) >= last:
                        break
                    after = names[-1]
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
            log.info('%s: aanvullen klaar%s', src.kind, f', {len(wanted)} niet bij het KNMI gevonden' if wanted else '')
        return done

    # ---- live: KNMI Notification Service ----
    def _worker(self) -> None:
        while True:
            src, name = self.jobs.get()
            try:  # v59-iteratie (QA-17): one unexpected error used to end this thread, and with it all live updates
                self.fetch(src, name)
            except Exception:  # noqa: BLE001
                log.exception('%s: %s', src.kind, name)

    def on_message(self, topic: str, payload: bytes) -> None:
        src = BY_TOPIC.get(topic)
        if not src:
            return
        name = filename_from_event(payload)
        if name:
            self.jobs.put((src, name))

    def start_listening(self) -> threading.Thread | None:
        if not self.s.notify_key:
            log.warning('geen KNMI_NOTIFY_KEY: geen live updates (alleen wat bij het starten is opgehaald)')
            return None
        threading.Thread(target=self._worker, name='ingest-worker', daemon=True).start()
        t = threading.Thread(target=self._mqtt_loop, name='knmi-mqtt', daemon=True)
        t.start()
        return t

    def _client_id(self) -> str:
        if self.s.mqtt_client_id:
            return self.s.mqtt_client_id
        path = os.path.join(self.s.data_dir, 'mqtt-client-id')
        if os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                return f.read().strip()
        os.makedirs(self.s.data_dir, exist_ok=True)
        cid = str(uuid.uuid4())
        with open(path, 'w', encoding='utf-8') as f:
            f.write(cid)
        return cid

    def _mqtt_loop(self) -> None:
        # QA-17: a first connection that fails is retried, and the client starts again after anything unexpected
        listen_forever(self._client_id(), self.s.notify_key, list(BY_TOPIC), self.on_message)


def filename_from_event(payload: bytes) -> str | None:
    """The event (CloudEvents JSON) carries data.filename; fall back to the last part of data.url."""
    try:
        ev = json.loads(payload)
    except ValueError:
        return None
    data = ev.get('data') if isinstance(ev, dict) else None
    if not isinstance(data, dict):
        return None
    name = data.get('filename')
    if not name and isinstance(data.get('url'), str):
        name = data['url'].split('?')[0].rstrip('/').split('/')[-1]
        if name == 'url':  # .../files/<name>/url
            name = data['url'].split('?')[0].rstrip('/').split('/')[-2]
    return name if isinstance(name, str) and name and '/' not in name and '\\' not in name else None
