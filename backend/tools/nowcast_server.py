"""Beslisbomen en netwerk samen op de server, zonder dat de app het toont (24 december 2026). Stap L2 en L3 van het
bouwplan "live zetten", met de vastgezette menging van verificatie/nowcast/menging.md.

    op de server (dienst regen-nowcast, neergezet door deploy/nowcast-uitrollen.sh):
    python tools/nowcast_server.py draai [--extra 148]       # na elk radarbeeld rekenen en de uitkomst bewaren
    op de laptop, vanuit backend:
    python -I tools/nowcast_server.py invoer                 # maakt data/onderzoek/server: alles wat de server nodig heeft
    python -I tools/nowcast_server.py vergelijk [--aantal 3] # rekent uitgiften van de server na op de laptop
    python -I tools/nowcast_server.py controle               # de dagelijkse controle: verslag van gisteren en van de server

De dienst staat los van de app: hij leest de bestanden die regen-backend al ophaalt (radar, 10-minutenmetingen,
KNMI-nowcast) en haalt zelf alleen de hoogte van de buien en de HARMONIE-velden op. Valt hij om, dan merkt de app niets.
Hij rekent voor de 52 stations van de toets en voor een aantal vaste, willekeurige plekken in Nederland. Die extra
plekken zijn er alleen om de belasting te meten; ze worden niet bewaard.

Sinds 26 december 2026 rekent hij ook voor de plekken die de app vraagt (stap L4, regen_backend/eigen.py). regen-backend
zet de gevraagde radarvakjes van 1 km in REGEN_PLEKKEN, deze dienst zet de klassen in REGEN_UITKOMST. Beide staan in /run,
dus in het geheugen: geen plek van een gebruiker komt op schijf, in het logboek of in uitkomst/. Een nieuwe plek komt
meteen aan de beurt (een korte tussenronde), en telt daarna twee uur lang elke ronde mee.

Per uitgifte een regel JSON in uitkomst/JJJJMMDD.jsonl.gz (elke regel een eigen gzip-deel, dus gewoon te lezen met
gzip.open): per station de kansen van bomen, netwerk en menging in duizendsten, de klassen en de KNMI-nowcast. Zonder
gemeten regen: die mag tot 12 april 2027 niet naast de menging (lat2.md)."""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import gzip
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nowcast_live as lv  # noqa: E402  (zet ook de versie van de kenmerken goed)

import numpy as np  # noqa: E402

BACKEND = os.environ.get('REGEN_BACKEND_DATA', '/var/lib/regen')      # de datamap van regen-backend, alleen lezen
FM = ('radar_forecast', '2.0', 'RAD_NL25_RAC_FM_{:%Y%m%d%H%M}.h5')
GRACE = 420                     # zo lang laten we een bestand aan regen-backend over voordat we het zelf vragen
WAIT_FM = 330                   # zo lang na de tijd van het radarbeeld wachten we op de KNMI-nowcast
PLEKKEN = os.environ.get('REGEN_PLEKKEN', '')          # de vakjes die de app vraagt (regen-backend schrijft)
UITKOMST = os.environ.get('REGEN_UITKOMST', '')        # de klassen per vakje (regen-backend leest)
MAX_ASKED = 250                 # hoogstens zoveel gevraagde vakjes per ronde, de laatst gevraagde eerst
ASKED_FOR = 7200                # zo lang na de laatste vraag rekent een vakje mee
BUDGET = 240                    # zo lang begint het narekenen op de laptop aan een volgende uitgifte (de taak heeft 10 minuten)
STUCK = 600                     # duurt een ronde langer dan dit, dan stopt de dienst en start systemd hem opnieuw
MODELS = ('bomen', 'netwerk', 'samen')
FIRST = int(dt.datetime(2026, 12, 24, 9, 5, tzinfo=lv.UTC).timestamp())     # de eerste ronde na de herstelde start


def data(*parts: str) -> str:
    return os.path.join(lv.nh.settings().data_dir, *parts)


def stations() -> dict:
    with open(data('stations52.json'), encoding='utf-8') as fh:
        return json.load(fh)


# ---------------------------------------------------------------- op de server
class ServerFiles(lv.Files):
    """Eerst de map van regen-backend (die bewaart de nieuwste drie van elk), dan pas het KNMI."""

    def __init__(self):
        super().__init__(retry=60.0)

    def read(self, source, t: int, name: str) -> bytes:
        try:
            with open(os.path.join(BACKEND, source[0], name), 'rb') as fh:
                return fh.read()
        except FileNotFoundError:
            pass
        if source[0] in (lv.RADAR[0], lv.OBS[0]) and time.time() - t < GRACE:
            raise KeyError(f'{name} staat nog niet in de map van regen-backend')
        return super().read(source, t, name)


class Server(lv.Engine):
    def __init__(self, extra: int):
        super().__init__(ServerFiles())
        s = stations()
        self.fixed = [tuple(c) for c in s['cellen']]
        rows, cols = np.nonzero(self.area)
        self.fill = [(int(rows[j]), int(cols[j])) for j in np.random.default_rng(24).permutation(len(rows))[:extra]]
        self.n_stations, self.plek = len(s['cellen']), list(zip(s['lat'], s['lon']))
        self.counts = {'gerekend': 0, 'mislukt': 0, 'zonder_hoogte': 0, 'niet_bruikbaar': 0}
        self.started, self.busy, self.done = lv.iso(int(time.time())), None, None
        self.fetching, self.tried = False, set()
        self.har.fetch = self.after_round(self.har.fetch)

    def newest(self) -> int:
        """Het nieuwste radarbeeld in de map van regen-backend: geen enkel verzoek aan het KNMI."""
        names = [os.path.basename(p) for p in glob.glob(os.path.join(BACKEND, lv.RADAR[0], 'RAD_NL25_RAC_RT_*.h5'))]
        if not names:
            return 0
        return int(dt.datetime.strptime(max(names)[16:28], '%Y%m%d%H%M').replace(tzinfo=lv.UTC).timestamp())

    def knmi(self, t: int) -> dict | None:
        """De KNMI-nowcast van dezelfde tijd op de stations, zoals de app hem toont."""
        from regen_backend.radar import read_nowcast
        path = os.path.join(BACKEND, FM[0], FM[2].format(lv.utc(t)))
        while not os.path.exists(path):
            if time.time() > t + WAIT_FM:
                return None
            time.sleep(2)
        nc = read_nowcast(path)
        slots = [nc.point(la, lo) for la, lo in self.plek]
        return {'eerste': slots[0][0]['start'].isoformat().replace('+00:00', 'Z'), 'mmh': [[x['mmh'] for x in s] for s in slots]}

    def asked(self) -> list:
        """De vakjes die de app de afgelopen twee uur vroeg, het laatst gevraagde eerst; alleen waar het model geldt."""
        try:
            with open(PLEKKEN, encoding='utf-8') as fh:
                rows = sorted(json.load(fh), key=lambda x: -x[2])
            return [(r, c) for r, c, at in rows if time.time() - at < ASKED_FOR and 0 <= r < self.area.shape[0]
                    and 0 <= c < self.area.shape[1] and self.area[r, c]][:MAX_ASKED]
        except (OSError, ValueError, TypeError, IndexError):   # geen bestand: niemand vroeg iets
            return []

    def cells_now(self) -> list:
        """De stations, de gevraagde vakjes, en opvulling tot de belasting die op 24 december is gemeten."""
        out = list(dict.fromkeys(self.fixed + self.asked()))
        have = set(out)
        return out + [c for c in self.fill if c not in have][:max(0, len(self.fixed) + len(self.fill) - len(out))]

    def publish(self, t: int) -> None:
        """De klassen van de menging voor de gevraagde vakjes. Een vakje zonder bruikbare uitkomst staat er niet in: dan
        toont de app de KNMI-nowcast."""
        if not UITKOMST:
            return
        res = {c: self.results.get(c) for c in self.asked()}
        out = {'t': t, 'gerekend': int(time.time()), 'minuten': lv.kk.LEADS, 'gewoon': self.model.mix['gewone_mmu'],
               'cellen': {f'{r},{c}': x['klasse']['samen'].tolist() for (r, c), x in res.items() if x and x['ok'] and x['t'] == t}}
        try:
            with open(UITKOMST + '.part', 'w', encoding='utf-8') as fh:
                json.dump(out, fh, separators=(',', ':'))
            os.replace(UITKOMST + '.part', UITKOMST)
        except OSError as e:
            lv.say(f'de uitkomst voor de app is niet geschreven: {e!r}')

    def forget(self) -> None:
        """Komt er een kwartier geen nieuw radarbeeld, dan gebruikt de app de uitkomst niet meer. Weg ermee: er staan
        vakjes in die iemand vroeg, en die blijven niet langer dan nodig (website/privacy)."""
        if self.results and time.time() - self.t > lv.MAX_AGE:
            self.results = {}
            if UITKOMST and os.path.exists(UITKOMST):
                os.remove(UITKOMST)

    def between(self) -> None:
        """Een korte ronde voor vakjes die er na de laatste ronde bij kwamen. Niet als er net HARMONIE binnenkomt (geheugen),
        en niet als het volgende radarbeeld er zo is: dan komen ze in de gewone ronde."""
        t = self.t
        if not self.results or self.fetching or time.time() - t > 330:
            return
        new = [c for c in self.asked() if c not in self.results and c not in self.tried]
        if not new:
            return
        self.tried.update(new)
        self.busy = time.time()
        try:
            self.compute(t, new)
            self.publish(t)
            self.counts['tussenrondes'] = self.counts.get('tussenrondes', 0) + 1
        except Exception as e:  # noqa: BLE001 - dan komen ze in de volgende ronde
            lv.say(f'tussenronde mislukt: {e!r}')
        self.tidy()
        self.busy = None

    def keep(self, t: int) -> None:
        res = [self.results[c] for c in self.fixed]
        ok = [r['ok'] for r in res]
        self.counts['niet_bruikbaar'] += not any(ok)
        self.counts['zonder_hoogte'] += self.status['bronnen']['hoogte'] is None
        line = {'t': lv.iso(t), 'gerekend': self.status['gerekend'], 'bronnen': self.status['bronnen'], 'plekken': self.status['plekken'],
                'ophalen_s': self.status['ophalen_s'], 'rekenen_s': self.status['rekenen_s'], 'ok': [int(x) for x in ok],
                'kans': {k: {thr: [[round(1000 * v) for v in r['kans'][k][thr]] for r in res] for thr in ('0.1', '1.0')} for k in MODELS},
                'klasse': {k: [r['klasse'][k].tolist() for r in res] for k in ('bomen', 'samen')}, 'knmi': self.knmi(t)}
        os.makedirs(data('uitkomst'), exist_ok=True)
        with open(data('uitkomst', f'{lv.utc(t):%Y%m%d}.jsonl.gz'), 'ab') as fh:
            fh.write(gzip.compress((json.dumps(line, separators=(',', ':')) + '\n').encode(), 6))

    def write_status(self) -> None:
        import resource
        out = {**self.status, 'nu': lv.iso(int(time.time())), 'gestart': self.started, 'tellingen': self.counts,
               'geheugen_piek_mb': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024}
        with open(data('status.json.part'), 'w', encoding='utf-8') as fh:
            json.dump(out, fh, indent=1)
        os.replace(data('status.json.part'), data('status.json'))

    @staticmethod
    def tidy() -> None:
        """Geeft vrijgekomen geheugen terug aan het systeem: dat scheelt in rust 350 MB (gemeten op 24 december 2026)."""
        import ctypes
        import gc
        gc.collect()
        ctypes.CDLL('libc.so.6').malloc_trim(0)

    def after_round(self, fetch):
        """Haalt een HARMONIE-run pas op als er net een ronde klaar is. Tegelijk met een ronde kwam het geheugen op 1,42 van
        de 1,5 GB (24 december 2026). Voor de eerste ronde, of als er lang geen ronde is, begint het ophalen meteen."""
        def wait(run_t: int) -> bool:
            end = time.time() + 330
            while time.time() < end and self.done and (self.busy or time.time() - self.done > 150):
                time.sleep(1)
            self.fetching = True
            try:
                return fetch(run_t)
            finally:
                self.fetching = False
        return wait

    def guard(self) -> None:
        while True:
            time.sleep(20)
            if self.busy and time.time() - self.busy > STUCK:
                lv.say(f'een ronde duurt al meer dan {STUCK} s: de dienst stopt en begint opnieuw')
                os._exit(1)

    def draai(self) -> None:
        import threading
        threading.Thread(target=self.harmonie_loop, daemon=True).start()
        threading.Thread(target=self.guard, daemon=True).start()
        while True:
            t = self.newest()
            if t <= self.t or time.time() - t > lv.MAX_AGE:
                self.forget()
                self.between()
                time.sleep(2)
                continue
            self.t = t
            self.busy = time.time()
            try:
                self.results, self.tried = {}, set()
                for k in range(3):                             # meteen lezen: regen-backend bewaart maar drie metingen
                    o = t - t % 600 - k * 600
                    if os.path.exists(os.path.join(BACKEND, lv.OBS[0], lv.OBS[2].format(lv.utc(o)))):
                        self.files.get(lv.OBS, o, lv.parse_obs)
                self.compute(t, self.cells_now())
                if self.results:
                    self.publish(t)                            # eerst de app, want keep wacht op de KNMI-nowcast
                    self.keep(t)
                    self.counts['gerekend'] += 1
                else:
                    self.counts['mislukt'] += 1
            except Exception as e:  # noqa: BLE001 - een beeld mag de dienst niet stoppen
                self.counts['mislukt'] += 1
                self.status = {'fase': f'rekenen mislukt: {e!r}'}
                lv.say(self.status['fase'])
            self.tidy()
            self.busy, self.done = None, time.time()
            self.write_status()


# ---------------------------------------------------------------- op de laptop: wat de server nodig heeft
def invoer() -> None:
    """Zet de invoer klaar in data/onderzoek/server: de modelbestanden (gecontroleerd), de stations en welke grootheden ze
    in de uurgegevens hebben. De stationstabel komt van de laptop, zodat de server dezelfde stations kiest."""
    import shutil
    import sqlite3
    out = data('onderzoek', 'server')
    shutil.rmtree(out, ignore_errors=True)
    for sub in ('live', 'fasec', 'netwerk35', os.path.join('archief', 'stations')):
        os.makedirs(os.path.join(out, 'onderzoek', sub))
    with open(data('onderzoek', 'live', 'menging.json'), encoding='utf-8') as fh:
        names = json.load(fh)['bestanden']
    lat2 = open(lv.mn.LAT2, encoding='utf-8').read()
    for name in [*names, 'model_r4_finale_5.0.txt']:          # load_final leest ook 5 mm/u, al wordt het niet gebruikt
        sub = 'fasec' if name.startswith('model_') else 'netwerk35'
        src = data('onderzoek', sub, name)
        if not (lv.mix.sha(src) == names[name] if name in names else lv.mix.sha(src) in lat2):
            raise SystemExit(f'{name} is anders dan vastgelegd.')
        shutil.copy2(src, os.path.join(out, 'onderzoek', sub, name))
    shutil.copy2(data('onderzoek', 'live', 'menging.json'), os.path.join(out, 'onderzoek', 'live'))
    shutil.copy2(os.path.join(lv.na.root(), 'stations', '202611.json.gz'), os.path.join(out, 'onderzoek', 'archief', 'stations'))
    db = sqlite3.connect('file:' + data('metingen.sqlite').replace('\\', '/') + '?mode=ro', uri=True)
    rows = db.execute('SELECT id, name, lat, lon FROM station').fetchall()
    db.close()
    db = sqlite3.connect(os.path.join(out, 'metingen.sqlite'))
    db.execute('CREATE TABLE station (id TEXT PRIMARY KEY, name TEXT NOT NULL, lat REAL NOT NULL, lon REAL NOT NULL)')
    db.executemany('INSERT INTO station VALUES (?, ?, ?, ?)', rows)
    db.commit()
    db.close()
    s = np.load(lv.mn.day_file(dt.date(2026, 12, 11)))        # de stations en hun radarvakjes, zoals in de toets
    common = lv.mn.Common(lv.mn.BLEND_LAT, lv.mn.BLEND_LON, lv.nk.radar_grid())
    lat, lon = [float(x) for x in s['station_lat']], [float(x) for x in s['station_lon']]
    cells = [common.cell(a, b) for a, b in zip(lat, lon)]
    with open(os.path.join(out, 'stations52.json'), 'w', encoding='utf-8') as fh:
        json.dump({'id': [str(x) for x in s['station_id']], 'naam': [str(x) for x in s['station_name']], 'lat': lat, 'lon': lon,
                   'cellen': [[int(common.rows[c]), int(common.cols[c])] for c in cells]}, fh, ensure_ascii=False)
    size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(out) for f in fs)
    print(f'{out}: {len(names) + 1} modelbestanden gecontroleerd, {len(rows)} stations in de tabel, {len(lat)} in de toets, {size / 1e6:.0f} MB')


# ---------------------------------------------------------------- op de laptop: rekent de server hetzelfde?
def ssh(command: str) -> bytes:
    """Een leesopdracht op de server. Het adres komt nooit in de uitvoer: de repo is openbaar. Valt de verbinding weg (de
    laptop komt net uit de slaapstand), dan nog twee keer opnieuw."""
    host = open(lv.na.SERVER_FILE, encoding='utf-8').read().strip()
    for wait in (15, 30, None):
        try:
            r = subprocess.run(['ssh', '-i', lv.na.SSH_KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=20', '-o', 'ServerAliveInterval=10',
                                host, command], capture_output=True, timeout=60)
            code, text = r.returncode, r.stderr.decode(errors='replace').strip()
        except subprocess.TimeoutExpired:                      # de melding van Python zelf noemt het adres
            code, text = 255, 'geen antwoord binnen een minuut'
        if code == 0:
            return r.stdout
        if code != 255 or wait is None:                        # 255: de verbinding, niet de opdracht
            break
        time.sleep(wait)
    text = text.replace(host, 'SERVER').replace(host.split('@')[-1], 'SERVER')
    raise RuntimeError(f'de server gaf een fout ({code}): {text[-300:]}')


def stamp(x: str) -> int:
    return int(dt.datetime.fromisoformat(x.replace('Z', '+00:00')).timestamp())


def day_lines(day: str) -> list[dict]:
    raw = ssh(f'f=/var/lib/regen/nowcast/uitkomst/{day}.jsonl.gz; [ -f $f ] && cat $f || true')
    return [json.loads(x) for x in gzip.decompress(raw).splitlines()] if raw else []


class SameStations(lv.LiveStations):
    """Het stationsuur dat de server had, ook als er intussen een nieuwer uur is."""
    forced = 0

    def features(self, t: int, pr, pc):
        self.used = self.forced
        return lv.kk.Stations.features(self, self.forced, pr, pc)


def nareken(lines: list[dict]) -> list[dict]:
    """Rekent uitgiften van de server na met de bestanden van het KNMI en dezelfde bronnen (HARMONIE-run, stationsuur, wel
    of geen hoogte). Zonder gemeten regen, dus dat mag ook op de nieuwe dagen (lat2.md, aanvulling van 21 december)."""
    with open(data('onderzoek', 'server', 'stations52.json'), encoding='utf-8') as fh:
        cells = [tuple(c) for c in json.load(fh)['cellen']]
    pts = np.array([c[0] for c in cells]), np.array([c[1] for c in cells])
    files, model = lv.Files(keep=200), lv.Model()
    rad, eth, st, har = lv.LiveRadar(files), lv.LiveHoogte(files), SameStations(files), lv.LiveHarmonie()
    out, tmp = [], tempfile.TemporaryDirectory()              # een eigen map: de laptopversie ruimt haar runs zelf op
    har.folder, begin = tmp.name, time.time()
    for x in lines:
        if out and time.time() - begin > BUDGET:               # een drukke laptop: liever minder uitgiften dan geen verslag
            break
        t, run = stamp(x['t']), stamp(x['bronnen']['harmonie'])
        row = {'t': x['t'], 'nat': 100 * float((np.array(x['klasse']['samen']) > 0).mean())}
        out.append(row)
        if not os.path.exists(har.path(run)) and not har.fetch(run):
            row['fout'] = 'de HARMONIE-run is niet meer op te halen'
            continue
        har.run_time = lambda _, run=run: run
        st.forced = stamp(x['bronnen']['stations'])
        with lv.cf.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda k: files.get(lv.RADAR, t - k * 300, lv.parse_radar), range(25)))
        rad.limit = t
        eth.km = (lambda _: None) if x['bronnen']['hoogte'] is None else lv.LiveHoogte.km.__get__(eth)
        res = lv.kk.issue_rows(t, rad, har, None, 0, 0, points=pts, eth=eth, st=st)
        if res is None:
            row['fout'] = 'radarbeelden zijn niet meer op te halen'
            continue
        p = model.predict(t, res[0], res[1], rad, eth)
        for k in ('bomen', 'samen'):
            row[k] = (100 * float((model.classes(p, k).T == np.array(x['klasse'][k])).mean()),
                      max(float(np.abs(p[k][thr].T - np.array(x['kans'][k][str(thr)]) / 1000).max()) for thr in (0.1, 1.0)))
    return out


def pick(lines: list[dict], count: int) -> list[dict]:
    good = [x for x in lines if any(x['ok'])]
    return [good[i] for i in np.unique(np.linspace(0, len(good) - 1, count).astype(int))] if good else []


def table(rows: list[dict]) -> list[str]:
    nl = lambda v, n: f'{v:.{n}f}'.replace('.', ',')  # noqa: E731
    out = ['| Uitgifte (UTC) | Bomen: zelfde uitspraak | grootste verschil in kans | Samen: zelfde uitspraak | grootste verschil in kans | Nat |',
           '|---|---|---|---|---|---|']
    for r in rows:
        name = f"{r['t'][:10]} {r['t'][11:16]}"
        out.append(f"| {name} | {r['fout']} | | | | |" if 'fout' in r else
                   f"| {name} | {nl(r['bomen'][0], 1)} % | {nl(r['bomen'][1], 3)} | {nl(r['samen'][0], 1)} % | {nl(r['samen'][1], 3)} | {nl(r['nat'], 0)} % |")
    return out


def vergelijk(count: int, day: str | None) -> None:
    day = day or f'{dt.datetime.now(lv.UTC):%Y%m%d}'
    lines = day_lines(day)
    print(f'{day}: {len(lines)} uitgiften op de server')
    print('\n'.join(table(nareken(pick(lines, count)))))


# ---------------------------------------------------------------- op de laptop: de dagelijkse controle
STATE = r"""cd /var/lib/regen/nowcast; cat status.json | tr -d '\n'; echo
systemctl show regen-nowcast -p ActiveState -p NRestarts -p MemoryCurrent -p MemoryPeak -p ActiveEnterTimestamp | tr '\n' ';'; echo
tr '\n' ';' < /sys/fs/cgroup/system.slice/regen-nowcast.service/memory.events 2>/dev/null; echo
systemctl show regen-backend -p NRestarts --value; systemctl show regen-modellen -p NRestarts --value
free -m | awk 'NR==2{print $7}'; df -BG --output=avail / | tail -1 | tr -dc 0-9; echo
curl -s -o /dev/null -w '%{http_code} %{time_total}\n' --max-time 10 http://127.0.0.1:8080/health || true
journalctl -u regen-nowcast --since '2 days ago' --no-pager -o short-iso | grep -E 'mislukt|blijft|begint opnieuw|Error|Fout|killed|oom|Failed|Main process exited' | grep -v 'staat nog niet in de map' | cut -c1-220 | tail -12"""


def remember(name: str, new: dict) -> dict:
    """Vult een klein JSON-bestand in de map van de controle aan en geeft alles terug."""
    os.makedirs(data('onderzoek', 'server-controle'), exist_ok=True)
    path, old = data('onderzoek', 'server-controle', name), {}
    if os.path.exists(path):
        with open(path, encoding='utf-8') as fh:
            old = json.load(fh)
    old.update(new)
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(old, fh, indent=0, sort_keys=True)
    return old


def stand(now: dt.datetime, rows: list[dict]) -> list[str]:
    """De stand over alle hele dagen sinds de start. Dagen waarop de laptop uit stond, worden ingehaald."""
    days, d = remember('rondes.json', {}), lv.utc(FIRST).date()
    while d < now.date():
        if d.isoformat() not in days:
            got = {x['t'] for x in day_lines(f'{d:%Y%m%d}') if stamp(x['t']) >= FIRST}
            begin = max(int(dt.datetime(d.year, d.month, d.day, tzinfo=lv.UTC).timestamp()), FIRST)
            days[d.isoformat()] = [len(got), (begin - begin % 86400 + 86400 - begin) // 300]
        d += dt.timedelta(days=1)
    remember('rondes.json', days)
    done = remember('nagerekend.json', {r['t']: None if 'fout' in r else min(r['bomen'][0], r['samen'][0]) for r in rows})
    ok, want = sum(v[0] for v in days.values()), sum(v[1] for v in days.values())
    good = [v for v in done.values() if v is not None]
    out = [f'- Stand sinds 24 december: {len(days)} dagen, {ok} van {want} rondes gelukt' + (f' ({100 * ok / want:.1f} %)'.replace('.', ',') if want else '')
           + f'; {sum(v >= 99.5 for v in good)} van de {len(good)} nagerekende uitgiften gelijk' + (f', {len(done) - len(good)} niet na te rekenen' if len(done) > len(good) else '') + '.']
    low = [f'{k} ({v[0]} van {v[1]})' for k, v in sorted(days.items()) if v[0] < 0.99 * v[1]]
    return out + ([f'- Dagen onder 99 %: {", ".join(low)}.'] if low else [])


def controle(count: int) -> None:
    """Verslag van gisteren (UTC): hoeveel rondes, welke bronnen ontbraken, hoe lang het duurde, hoe de dienst ervoor staat,
    en of de laptop op hetzelfde uitkomt. Gaat naar het scherm en naar data/onderzoek/server-controle/."""
    now = dt.datetime.now(lv.UTC)
    day = now - dt.timedelta(days=1)
    lines, warn, out = day_lines(f'{day:%Y%m%d}'), [], []
    whole = bool(lines)
    if not lines:                                              # de eerste dag: wat er vandaag al is
        day, lines = now, day_lines(f'{now:%Y%m%d}')
    lines = [x for x in {x['t']: x for x in lines}.values() if stamp(x['t']) >= FIRST]
    raw = ssh(STATE).decode(errors='replace').split('\n')
    status = json.loads(raw[0])
    unit = dict(x.split('=', 1) for x in raw[1].split(';') if '=' in x)
    events = dict(x.split() for x in raw[2].split(';') if x.strip())
    out.append(f'**Dag: {day:%Y-%m-%d} (UTC){"" if whole else ", nog niet compleet"}**\n')
    if lines:
        t = [stamp(x['t']) for x in lines]
        start = max(t[0] - t[0] % 86400, FIRST)
        end = t[-1] if not whole else t[0] - t[0] % 86400 + 86100
        want = list(range(start, end + 1, 300))
        gone = sorted(set(want) - set(t))
        late = sorted((stamp(x['gerekend']) - stamp(x['t'])) / 60 for x in lines)
        calc = sorted(x['rekenen_s'] for x in lines)
        age = sorted((stamp(x['t']) - stamp(x['bronnen']['harmonie'])) / 3600 for x in lines if x['bronnen']['harmonie'])
        no = {'hoogte': sum(x['bronnen']['hoogte'] is None for x in lines), 'HARMONIE': sum(x['bronnen']['harmonie'] is None for x in lines),
              'KNMI-nowcast': sum(x['knmi'] is None for x in lines), 'bruikbare uitkomst': sum(not any(x['ok']) for x in lines)}
        out += [f'- Rondes: {len(lines)} van {len(want)}' + (f' vanaf {lv.utc(start):%H:%M}' if start % 86400 else '')
                + (f'; gemist: {", ".join(f"{lv.utc(g):%H:%M}" for g in gone[:12])}{" en meer" if len(gone) > 12 else ""}' if gone else '; geen gemist'),
                f'- Rekentijd: middelste {calc[len(calc) // 2]:.0f} s, langste {calc[-1]:.0f} s. Klaar na het radarbeeld: middelste '
                f'{late[len(late) // 2]:.1f} min, langste {late[-1]:.1f} min.',
                '- Zonder ' + ', '.join(f'{k}: {v}' for k, v in no.items()) + (f'. HARMONIE-run hoogstens {age[-1]:.1f} uur oud.' if age else '.')]
        if len(gone) > 0.02 * len(want):
            warn.append(f'{len(gone)} van de {len(want)} rondes gemist')
        if calc[-1] > 240:
            warn.append(f'een ronde rekende {calc[-1]:.0f} s (elke 5 minuten komt er een nieuw beeld)')
        warn += [f'{v} rondes zonder {k}' for k, v in no.items() if v > 0.02 * len(lines)]
    else:
        warn.append('geen enkele uitkomst van gisteren of vandaag')
    mb = lambda x: int(x) >> 20  # noqa: E731
    out += [f"- De dienst: {unit['ActiveState']}, sinds {unit['ActiveEnterTimestamp']}, {unit['NRestarts']} keer vanzelf herstart; geheugen nu "
            f"{mb(unit['MemoryCurrent'])} MB, piek {mb(unit['MemoryPeak'])} MB van de 1500; tegen de grens gelopen: {events.get('max', '?')} keer, "
            f"gestopt door geheugengebrek: {events.get('oom_kill', '?')} keer.",
            f"- Laatste ronde: {status['nu']} ({status['fase']}). Verzoeken aan het KNMI sinds de start: {status.get('verzoeken_knmi', '?')}.",
            f'- De server: {raw[5]} MB geheugen vrij, {raw[6]} GB schijf vrij; de app antwoordt {raw[7].split()[0]} in {float(raw[7].split()[1]) * 1000:.0f} ms; '
            f'regen-backend {raw[3]} en regen-modellen {raw[4]} keer vanzelf herstart.']
    if unit['ActiveState'] != 'active' or now.timestamp() - stamp(status['nu']) > 1200:
        warn.append(f"de dienst staat stil: {unit['ActiveState']}, laatste ronde {status['nu']}")
    if int(unit['NRestarts']) or int(events.get('oom_kill', 0)):
        warn.append(f"de dienst is {unit['NRestarts']} keer vanzelf herstart")
    if mb(unit['MemoryPeak']) > 1425 or int(raw[5]) < 500:
        warn.append('weinig geheugen over')
    if int(raw[6]) < 10:
        warn.append('weinig schijfruimte over')
    if not raw[7].startswith('200'):
        warn.append(f'/health van de app geeft {raw[7].split()[0]}')
    errors = [x for x in raw[8:] if x.strip()]
    if errors:
        out += ['- Regels uit het logboek van de dienst (2 dagen):', *(f'    - `{x}`' for x in errors)]
    rows = nareken(pick(lines, count))
    if rows:
        out += ['', f'Nagerekend op de laptop, {len(rows)} uitgiften:', '', *table(rows)]
        bad = [r for r in rows if 'fout' in r or min(r['bomen'][0], r['samen'][0]) < 99.5 or max(r['bomen'][1], r['samen'][1]) > 0.02]
        if bad:
            warn.append(f'{len(bad)} van de {len(rows)} nagerekende uitgiften wijken af of zijn niet na te rekenen')
    out[-1:] = [out[-1], '', *stand(now, rows)]
    out.insert(1, '**Oordeel: ' + ('in orde.' if not warn else 'let op: ' + '; '.join(warn) + '.') + '**\n')
    text = '\n'.join(out)
    print(text)
    os.makedirs(data('onderzoek', 'server-controle'), exist_ok=True)
    with open(data('onderzoek', 'server-controle', f'{day:%Y%m%d}.md'), 'w', encoding='utf-8') as fh:
        fh.write(text + '\n')


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='wat', required=True)
    d = sub.add_parser('draai')
    d.add_argument('--extra', type=int, default=148)
    sub.add_parser('invoer')
    v = sub.add_parser('vergelijk')
    v.add_argument('--aantal', type=int, default=3)
    v.add_argument('--dag', help='JJJJMMDD (UTC), standaard vandaag')
    c = sub.add_parser('controle')
    c.add_argument('--aantal', type=int, default=3)
    a = ap.parse_args()
    if a.wat == 'draai':
        Server(a.extra).draai()
    elif a.wat == 'invoer':
        invoer()
    elif a.wat == 'controle':
        controle(a.aantal)
    else:
        vergelijk(a.aantal, a.dag)


if __name__ == '__main__':
    main()
