"""Keeping the server alive and its data safe (QA-rapport van versie 56, iteratie 1, 6 december 2026).

- listen_forever: the KNMI notifications (MQTT) for both services. Until then `connect()` ran once: when the broker
  could not be reached at that moment (a restart during a short outage), the exception ended the thread of the API
  silently, or the whole model service, which systemd gives up on after 5 starts. Now the first connection is retried
  as well, and anything unexpected starts the client again after a minute.
- watchdog: the API process stops itself when radar and observations, which arrive every 5 and 10 minutes, are
  both older than WATCHDOG_STALE while it has been running at least that long. systemd starts it again
  (Restart=always): at the start it fetches the newest files and connects again. When the KNMI itself has a problem a
  restart changes nothing, but it costs a few seconds per WATCHDOG_STALE at most.
- hartslag: every 5 minutes (timer regen-hartslag) the local /health and the free disk space; the result goes to a
  ping address of an outside service (HARTSLAG_URL, for example healthchecks.io), which warns when the pings stop or
  say "fail". Without HARTSLAG_URL it does nothing.
- reservekopie: every night (timer regen-reservekopie) a consistent copy of metingen.sqlite and modelruns.sqlite
  (the SQLite backup API, safe while the services write), checked and compressed, in the data folder; the newest
  RESERVE_KEEP nights stay.
- kopie buiten (7 December 2026, QA-6): after each good night (OnSuccess of regen-reservekopie) the newest copy,
  unpacked, goes encrypted to Cloudflare R2 with restic, which keeps 7 days, 4 weeks and 12 months and reads back a
  part of what is there. Unpacked, because restic then only stores what changed (a gzip differs completely every
  night). The access is in /etc/regen/kopie.env (regen-kopiesleutels); without it nothing happens. The heartbeat says
  "fail" when the newest copy on the server, or the newest one in R2 once there has been one, is older than 26 hours.
- version: the commit the server runs, written by deploy.sh, for /health."""
from __future__ import annotations

import datetime as dt
import gzip
import logging
import os
import shutil
import sqlite3
import ssl
import subprocess
import threading
import time
import urllib.error
import urllib.request

log = logging.getLogger(__name__)

MQTT_HOST, MQTT_PORT = 'mqtt.dataplatform.knmi.nl', 443


# ---- KNMI notifications -------------------------------------------------------------------------------------------
def listen_forever(client_id: str, notify_key: str, topics, on_message, restart_after: float = 60) -> None:
    """Subscribe to `topics` and call on_message(topic, payload) for each notification, for ever."""
    import paho.mqtt.client as mqtt
    from paho.mqtt.packettypes import PacketTypes
    from paho.mqtt.properties import Properties

    while True:
        try:
            c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id, protocol=mqtt.MQTTv5, transport='websockets')
            c.tls_set(tls_version=ssl.PROTOCOL_TLS_CLIENT)
            c.username_pw_set('token', notify_key)  # the username is not used by the KNMI

            def on_connect(client, userdata, flags, reason_code, props=None):
                log.info('MQTT verbonden (%s), sessie aanwezig: %s', reason_code, getattr(flags, 'session_present', '?'))
                for topic in topics:
                    client.subscribe(topic, qos=1)

            def on_disconnect(client, userdata, flags, reason_code, props=None):
                log.warning('MQTT verbinding weg (%s); opnieuw verbinden', reason_code)

            c.on_connect, c.on_disconnect = on_connect, on_disconnect
            c.on_message = lambda client, userdata, msg: on_message(msg.topic, msg.payload)
            props = Properties(PacketTypes.CONNECT)
            props.SessionExpiryInterval = 24 * 3600  # missed messages are kept for 24 h
            c.reconnect_delay_set(min_delay=5, max_delay=300)
            # connect_async: nothing is raised here; loop_forever keeps trying, also the first connection
            c.connect_async(MQTT_HOST, MQTT_PORT, keepalive=60, clean_start=False, properties=props)
            c.loop_forever(retry_first_connection=True)
            log.warning('MQTT-lus gestopt; opnieuw over %.0f s', restart_after)
        except Exception:  # noqa: BLE001 - the notifications must never stop for good
            log.exception('MQTT; opnieuw over %.0f s', restart_after)
        time.sleep(restart_after)


# ---- watchdog of the API ------------------------------------------------------------------------------------------
WATCHDOG_STALE = dt.timedelta(minutes=45)
WATCHDOG_KINDS = ('nowcast', 'observations')  # every 5 and 10 minutes, both through the notifications


def stale_reason(store, now: dt.datetime, started: dt.datetime, max_age: dt.timedelta = WATCHDOG_STALE,
                 kinds=WATCHDOG_KINDS) -> str | None:
    """Why the process should restart, or None. Only when every watched source is too old (one late dataset is the
    KNMI's business) and the process has run at least max_age (so a restart loop is at most one per max_age)."""
    if now - started < max_age:
        return None
    ages = []
    for kind in kinds:
        e = store.get(kind)
        if e is not None and now - e.data_time <= max_age:
            return None
        ages.append(f'{kind} {"ontbreekt" if e is None else f"{(now - e.data_time).total_seconds() / 60:.0f} min oud"}')
    return 'geen nieuwe gegevens binnen: ' + ', '.join(ages)


def start_watchdog(store, every: float = 60, exit=os._exit) -> threading.Thread:
    started = dt.datetime.now(dt.timezone.utc)

    def loop():
        while True:
            time.sleep(every)
            try:
                why = stale_reason(store, dt.datetime.now(dt.timezone.utc), started)
            except Exception:  # noqa: BLE001
                log.exception('wachthond')
                continue
            if why:
                log.error('wachthond: %s; het proces stopt, systemd start het opnieuw', why)
                logging.shutdown()
                exit(3)
                return  # os._exit never comes back; a stand-in in the tests does, and then the thread must end

    t = threading.Thread(target=loop, name='wachthond', daemon=True)
    t.start()
    return t


# ---- heartbeat ----------------------------------------------------------------------------------------------------
DISK_MIN_FREE = 0.10        # share of the disk
DISK_MIN_FREE_GB = 3.0


def disk_problem(path: str) -> str | None:
    u = shutil.disk_usage(path)
    free, share = u.free / 1e9, u.free / u.total
    if share < DISK_MIN_FREE or free < DISK_MIN_FREE_GB:
        return f'schijf bijna vol: {free:.1f} GB vrij ({share:.0%})'
    return None


def _get(url: str, timeout: float = 20) -> tuple[int, bytes]:
    req = urllib.request.Request(url, headers={'User-Agent': 'regen-hartslag/1'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def backup_problems(data_dir: str, now: dt.datetime | None = None, max_age: dt.timedelta | None = None) -> list[str]:
    """What is wrong with the copies: the newest on the server, and the newest in R2 once there has been one (the
    stamp exists). Nothing when there is no reservekopie/ at all (locally, in the tests)."""
    root = os.path.join(data_dir, 'reservekopie')
    if not os.path.isdir(root):
        return []
    now_ts = (now or dt.datetime.now(dt.timezone.utc)).timestamp()
    limit = (max_age or BACKUP_MAX_AGE).total_seconds()
    problems = []
    copies = [os.path.join(root, d, f) for d in os.listdir(root) if d.isdigit() and len(d) == 8
              and os.path.isdir(os.path.join(root, d)) for f in os.listdir(os.path.join(root, d)) if f.endswith('.gz')]
    newest = max((os.path.getmtime(p) for p in copies), default=None)
    if newest is None:
        problems.append('reservekopie op de server ontbreekt')
    elif now_ts - newest > limit:
        problems.append(f'reservekopie op de server is {(now_ts - newest) / 3600:.0f} uur oud')
    stamp = os.path.join(root, OFFSITE_STAMP)
    if os.path.exists(stamp) and now_ts - os.path.getmtime(stamp) > limit:
        problems.append(f'reservekopie buiten de server is {(now_ts - os.path.getmtime(stamp)) / 3600:.0f} uur oud')
    return problems


def heartbeat(data_dir: str, ping_url: str, health_url: str = 'http://127.0.0.1:8080/health', get=_get,
              now: dt.datetime | None = None) -> str:
    """One beat: 'ok' or the problem; the outside service hears it as `ping_url` or `ping_url/fail`."""
    problems = []
    try:
        status, _ = get(health_url)
        if status != 200:
            problems.append(f'/health gaf {status}')
    except Exception as e:  # noqa: BLE001
        problems.append(f'/health onbereikbaar: {e}')
    try:
        p = disk_problem(data_dir)
        if p:
            problems.append(p)
    except OSError as e:
        problems.append(f'schijf: {e}')
    try:
        problems += backup_problems(data_dir, now)
    except OSError as e:
        problems.append(f'reservekopie: {e}')
    result = '; '.join(problems) or 'ok'
    if ping_url:
        target = ping_url.rstrip('/') + ('' if result == 'ok' else '/fail')
        try:
            req = urllib.request.Request(target, data=result.encode()[:1000], headers={'User-Agent': 'regen-hartslag/1'})
            urllib.request.urlopen(req, timeout=20).read()
        except Exception as e:  # noqa: BLE001 - the outside service notices a missing beat by itself
            log.warning('hartslag niet verstuurd: %s', e)
    return result


# ---- nightly copy of the databases --------------------------------------------------------------------------------
DATABASES = ('metingen.sqlite', 'modelruns.sqlite')
RESERVE_KEEP = 3
BACKUP_MAX_AGE = dt.timedelta(hours=26)  # a night at 03:40 and some slack
OFFSITE_DIR = 'buiten'       # in reservekopie/: the newest night unpacked, the same path every night (restic's parent)
OFFSITE_STAMP = 'buiten.ok'  # in reservekopie/: touched after each good copy in R2, read by the heartbeat
OFFSITE_KEEP = ('--keep-daily', '7', '--keep-weekly', '4', '--keep-monthly', '12')


def backup(data_dir: str, keep: int = RESERVE_KEEP, now: dt.datetime | None = None) -> list[str]:
    """Copy each database with the SQLite backup API, check the copy, gzip it into reservekopie/JJJJMMDD/. Returns
    the files written. Raises when a copy fails its check, so the timer shows the failure."""
    now = now or dt.datetime.now(dt.timezone.utc)
    root = os.path.join(data_dir, 'reservekopie')
    day = os.path.join(root, now.strftime('%Y%m%d'))
    os.makedirs(day, exist_ok=True)
    written = []
    for name in DATABASES:
        src_path = os.path.join(data_dir, name)
        if not os.path.exists(src_path):
            continue
        tmp = os.path.join(day, f'.{name}.tmp')
        src = sqlite3.connect(f'file:{src_path}?mode=ro', uri=True, timeout=60)
        dst = sqlite3.connect(tmp)
        try:
            src.backup(dst)
            ok = dst.execute('PRAGMA quick_check').fetchone()[0]
        finally:
            dst.close()
            src.close()
        if ok != 'ok':
            os.remove(tmp)
            raise RuntimeError(f'reservekopie van {name} klopt niet: {ok}')
        final = os.path.join(day, name + '.gz')
        with open(tmp, 'rb') as f, gzip.open(final + '.part', 'wb', compresslevel=6) as g:
            shutil.copyfileobj(f, g, 1 << 20)
        os.replace(final + '.part', final)
        os.remove(tmp)
        written.append(final)
    days = sorted(d for d in os.listdir(root) if d.isdigit() and len(d) == 8)
    for old in days[:-keep] if keep > 0 else []:
        shutil.rmtree(os.path.join(root, old), ignore_errors=True)
    return written


def restore(gz_path: str, target: str) -> None:
    """The way back (tested in the backend tests): unpack a copy to `target`, which must not be in use."""
    with gzip.open(gz_path, 'rb') as g, open(target + '.part', 'wb') as f:
        shutil.copyfileobj(g, f, 1 << 20)
    os.replace(target + '.part', target)


def offsite(data_dir: str, run=subprocess.run, now: dt.datetime | None = None) -> str:
    """The newest night to R2 with restic (RESTIC_REPOSITORY, RESTIC_PASSWORD_FILE and the AWS_ keys come from
    /etc/regen/kopie.env). Raises on any failure; the stamp is only touched after backup, forget and check all
    succeeded, so the heartbeat notices a copy that stopped."""
    root = os.path.join(data_dir, 'reservekopie')
    days = sorted(d for d in os.listdir(root) if d.isdigit() and len(d) == 8)
    if not days:
        raise RuntimeError('geen reservekopie op de server om over te zetten')
    newest, stage = os.path.join(root, days[-1]), os.path.join(root, OFFSITE_DIR)
    shutil.rmtree(stage, ignore_errors=True)
    os.makedirs(stage)
    try:
        for name in sorted(os.listdir(newest)):
            if name.endswith('.sqlite.gz'):
                restore(os.path.join(newest, name), os.path.join(stage, name[:-3]))
        if not os.listdir(stage):
            raise RuntimeError(f'geen databases in {newest}')

        def restic(*args):
            run(['restic', *args], check=True)
        restic('unlock')  # only locks that are stale, from a run that was stopped
        restic('backup', '--host', 'regen', '--tag', days[-1], stage)
        restic('forget', '--host', 'regen', *OFFSITE_KEEP, '--prune')
        restic('check', '--read-data-subset=5%')  # every night another 5 % really read back
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    stamp = os.path.join(root, OFFSITE_STAMP)
    with open(stamp, 'w', encoding='utf-8') as f:
        f.write((now or dt.datetime.now(dt.timezone.utc)).isoformat() + '\n')
    return f'nacht {days[-1]} staat in R2'


# ---- which code runs ----------------------------------------------------------------------------------------------
def version(path: str | None = None) -> str | None:
    """The commit deploy.sh wrote next to the code (VERSIE), or None locally."""
    path = path or os.environ.get('REGEN_VERSIE', '/opt/regen/app/VERSIE')
    try:
        with open(path, encoding='utf-8') as f:
            return f.read().strip()[:80] or None
    except OSError:
        return None
