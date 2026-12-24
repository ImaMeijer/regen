"""Beslisbomen en netwerk samen op de server, zonder dat de app het toont (24 december 2026). Stap L2 en L3 van het
bouwplan "live zetten", met de vastgezette menging van verificatie/nowcast/menging.md.

    op de server (dienst regen-nowcast, neergezet door deploy/nowcast-uitrollen.sh):
    python tools/nowcast_server.py draai [--extra 148]       # na elk radarbeeld rekenen en de uitkomst bewaren
    op de laptop, vanuit backend:
    python -I tools/nowcast_server.py invoer                 # maakt data/onderzoek/server: alles wat de server nodig heeft
    python -I tools/nowcast_server.py vergelijk [--aantal 3] # rekent uitgiften van de server na op de laptop

De dienst staat los van de app: hij leest de bestanden die regen-backend al ophaalt (radar, 10-minutenmetingen,
KNMI-nowcast) en haalt zelf alleen de hoogte van de buien en de HARMONIE-velden op. Valt hij om, dan merkt de app niets.
Hij rekent voor de 52 stations van de toets en voor een aantal vaste, willekeurige plekken in Nederland. Die extra
plekken zijn er alleen om de belasting te meten; ze worden niet bewaard en er komt geen plek van een gebruiker aan te pas.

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
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nowcast_live as lv  # noqa: E402  (zet ook de versie van de kenmerken goed)

import numpy as np  # noqa: E402

BACKEND = os.environ.get('REGEN_BACKEND_DATA', '/var/lib/regen')      # de datamap van regen-backend, alleen lezen
FM = ('radar_forecast', '2.0', 'RAD_NL25_RAC_FM_{:%Y%m%d%H%M}.h5')
GRACE = 420                     # zo lang laten we een bestand aan regen-backend over voordat we het zelf vragen
WAIT_FM = 330                   # zo lang na de tijd van het radarbeeld wachten we op de KNMI-nowcast
STUCK = 600                     # duurt een ronde langer dan dit, dan stopt de dienst en start systemd hem opnieuw
MODELS = ('bomen', 'netwerk', 'samen')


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
        for j in np.random.default_rng(24).permutation(len(rows))[:extra]:
            self.fixed.append((int(rows[j]), int(cols[j])))
        self.n_stations, self.plek = len(s['cellen']), list(zip(s['lat'], s['lon']))
        self.counts = {'gerekend': 0, 'mislukt': 0, 'zonder_hoogte': 0, 'niet_bruikbaar': 0}
        self.started, self.busy = lv.iso(int(time.time())), None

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

    def keep(self, t: int) -> None:
        res = [self.results[c] for c in self.fixed[:self.n_stations]]
        ok = [r['ok'] for r in res]
        self.counts['niet_bruikbaar'] += not any(ok)
        self.counts['zonder_hoogte'] += self.status['bronnen']['hoogte'] is None
        line = {'t': lv.iso(t), 'gerekend': self.status['gerekend'], 'bronnen': self.status['bronnen'], 'plekken': len(self.fixed),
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
                time.sleep(2)
                continue
            self.t = t
            self.busy = time.time()
            try:
                self.results = {}
                for k in range(3):                             # meteen lezen: regen-backend bewaart maar drie metingen
                    o = t - t % 600 - k * 600
                    if os.path.exists(os.path.join(BACKEND, lv.OBS[0], lv.OBS[2].format(lv.utc(o)))):
                        self.files.get(lv.OBS, o, lv.parse_obs)
                self.compute(t, self.fixed)
                if self.results:
                    self.keep(t)
                    self.counts['gerekend'] += 1
                else:
                    self.counts['mislukt'] += 1
            except Exception as e:  # noqa: BLE001 - een beeld mag de dienst niet stoppen
                self.counts['mislukt'] += 1
                self.status = {'fase': f'rekenen mislukt: {e!r}'}
                lv.say(self.status['fase'])
            self.busy = None
            self.tidy()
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
def vergelijk(count: int, day: str | None) -> None:
    """Rekent `count` uitgiften van de server na met de bestanden van het KNMI, met dezelfde HARMONIE-run. Zonder gemeten
    regen, dus dat mag ook op de nieuwe dagen (lat2.md, aanvulling van 21 december)."""
    host = open(lv.na.SERVER_FILE, encoding='utf-8').read().strip()
    day = day or f'{dt.datetime.now(lv.UTC):%Y%m%d}'
    raw = subprocess.run(['ssh', '-i', lv.na.SSH_KEY, '-o', 'BatchMode=yes', host, f'cat /var/lib/regen/nowcast/uitkomst/{day}.jsonl.gz'],
                         capture_output=True, check=True).stdout
    lines = [json.loads(x) for x in gzip.decompress(raw).splitlines()]
    lines = [x for x in lines if any(x['ok'])]
    pick = [lines[i] for i in np.unique(np.linspace(0, len(lines) - 1, count).astype(int))]
    print(f'{day}: {len(lines)} bruikbare uitgiften op de server, {len(pick)} nagerekend')
    with open(data('onderzoek', 'server', 'stations52.json'), encoding='utf-8') as fh:
        cells = [tuple(c) for c in json.load(fh)['cellen']]
    files, model = lv.Files(keep=200), lv.Model()
    rad, eth, st, har = lv.LiveRadar(files), lv.LiveHoogte(files), lv.LiveStations(files), lv.LiveHarmonie()
    stamp = lambda x: int(dt.datetime.fromisoformat(x.replace('Z', '+00:00')).timestamp())  # noqa: E731
    for x in pick:
        t, run = stamp(x['t']), stamp(x['bronnen']['harmonie'])
        if not os.path.exists(har.path(run)):
            har.fetch(run)
        har.run_time = lambda _, run=run: run
        with lv.cf.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda k: files.get(lv.RADAR, t - k * 300, lv.parse_radar), range(25)))
        rad.limit = t
        pts = np.array([c[0] for c in cells]), np.array([c[1] for c in cells])
        f, cols, _, _ = lv.kk.issue_rows(t, rad, har, None, 0, 0, points=pts, eth=eth, st=st)
        p, text = model.predict(t, f, cols, rad, eth), []
        for k in ('bomen', 'samen'):
            mine, his = model.classes(p, k).T, np.array(x['klasse'][k])
            d = max(np.abs(p[k][thr].T - np.array(x['kans'][k][str(thr)]) / 1000).max() for thr in (0.1, 1.0))
            text.append(f'{k}: zelfde klasse {100 * (mine == his).mean():.1f} %, kans hoogstens {d:.3f} anders')
        same_st = lv.iso(st.used) == x['bronnen']['stations']
        print(f"  {x['t']}  {'; '.join(text)}; {100 * (np.array(x['klasse']['samen']) > 0).mean():.0f} % nat"
              f"{'' if same_st else '; ander stationsuur (' + x['bronnen']['stations'] + ')'}{'' if x['bronnen']['hoogte'] else '; server zonder hoogte'}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='wat', required=True)
    d = sub.add_parser('draai')
    d.add_argument('--extra', type=int, default=148)
    sub.add_parser('invoer')
    v = sub.add_parser('vergelijk')
    v.add_argument('--aantal', type=int, default=3)
    v.add_argument('--dag', help='JJJJMMDD (UTC), standaard vandaag')
    a = ap.parse_args()
    if a.wat == 'draai':
        Server(a.extra).draai()
    elif a.wat == 'invoer':
        invoer()
    else:
        vergelijk(a.aantal, a.dag)


if __name__ == '__main__':
    main()
