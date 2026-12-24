"""Beslisbomen en netwerk samen op live gegevens, op de laptop (24 december 2026). Stap L1 van het bouwplan "live zetten".

    vanuit backend:
    python -I tools/nowcast_live.py serve [--port 8790]        # de app op http://localhost:8790/, met het model in de staafjes
    python -I tools/nowcast_live.py nakijken 2026-09-12T19:00  # live-aansluiting naast het archief (alleen dagen t/m 11 dec 2026)
    python -I tools/nowcast_live.py open2026                   # de vastgezette menging op de open dagen van 2026 (±45 minuten)

De rekenscripts van de toets (nowcast_kern, _kenmerken, _extra_a, _extra_b) blijven ongewijzigd. Hier staan alleen
bronnen die zich gedragen als het archief, maar de losse bestanden van het KNMI lezen:
  Radar      nl_rdr_data_rtcor_5m, elke 5 minuten
  Hoogte     radar_echotopheight_5min, steeds het beeld van 5 minuten eerder (besluit van 22 december)
  HARMONIE   harmonie_arome_cy43_p1, de nieuwste run die er is, dezelfde velden als het onderzoek
  Stations   de 10-minutenmetingen; het bestand op het hele uur bevat de uurwaarden

De menging (gewicht, drempels, modelbestanden) staat vast in <data>/onderzoek/live/menging.json (nowcast_menging.py) en
wordt bij elke start gecontroleerd. Dat moet, want lat2.md laat een tweede model alleen toe als het vastlag voordat het
op dagen vanaf 12 december 2026 rekende.

De staafjes (lat2.md, aanvulling van 21 december): de eerste 15 minuten de KNMI-nowcast; daarna per kwartier de klasse
van het model (droog, licht, vanaf 1 mm/u) met de hoeveelheid van het KNMI binnen die klasse, of een gewone waarde.
Buiten Nederland met 30 km rand, zonder HARMONIE of stations, of met een uitkomst ouder dan 15 minuten: de KNMI-nowcast.

De server luistert alleen op 127.0.0.1 en bewaart geen plekken op schijf. Alles wat niet de regen van de komende twee
uur is, komt van api.regenapp.nl."""
from __future__ import annotations

import argparse
import collections
import concurrent.futures as cf
import datetime as dt
import io
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

os.environ.setdefault('REGEN_KENMERKEN_VERSIE', 'v3')
os.environ.setdefault('REGEN_EXTRA', 'nowcast_extra_a,nowcast_extra_b')
import h5py  # noqa: E402
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))
import meet_nowcast as mn  # noqa: E402
import nowcast_archief as na  # noqa: E402
import nowcast_fasec as fc  # noqa: E402
import nowcast_harmonie as nh  # noqa: E402
import nowcast_kenmerken as kk  # noqa: E402
import nowcast_kern as nk  # noqa: E402
import nowcast_menging as mix  # noqa: E402
import nowcast_netwerk as nn  # noqa: E402
from regen_backend.knmi import KnmiError, OpenDataClient  # noqa: E402

UTC = dt.timezone.utc
RADAR = ('nl_rdr_data_rtcor_5m', '1.0', 'RAD_NL25_RAC_RT_{:%Y%m%d%H%M}.h5')
ETH = ('radar_echotopheight_5min', '1.0', 'RAD_NL25_ETH_NA_{:%Y%m%d%H%M}.h5')
OBS = ('10-minute-in-situ-meteorological-observations', '1.0', 'KMDS__OPER_P___10M_OBS_L2_{:%Y%m%d%H%M}.nc')
ETH_SHIFT = 300                       # het hoogtebeeld van 5 minuten eerder
RUN_STEPS = list(range(2, 9))         # genoeg uren voor een run die een uur later komt dan gewoonlijk
OLD_RUNS = 2                          # hoeveel runs ouder dan de verwachte nog mag
MAX_AGE = 900                         # een uitkomst ouder dan 15 minuten telt niet meer
CLOSED_FROM = dt.datetime(2026, 12, 12, tzinfo=UTC)   # vanaf hier geen vergelijking met gemeten regen (lat2.md)
API = 'https://api.regenapp.nl'
WEB = {'index.html': 'text/html; charset=utf-8', 'app.js': 'text/javascript', 'kaart.js': 'text/javascript', 'kaarten.js': 'text/javascript',
       'app.css': 'text/css', 'kaarten.css': 'text/css', 'manifest.json': 'application/json', 'icon.svg': 'image/svg+xml', 'tests.js': 'text/javascript'}


def utc(t: int) -> dt.datetime:
    return dt.datetime.fromtimestamp(t, UTC)


def say(*a) -> None:
    print(f'{dt.datetime.now():%H:%M:%S}', *a, flush=True)


# ---------------------------------------------------------------- de losse bestanden van het KNMI
class Files:
    """Bestanden op naam, in het geheugen. Een bestand dat er niet is, wordt pas na `retry` seconden weer gevraagd."""

    def __init__(self, keep: int = 80, retry: float = 20.0):
        self.client = OpenDataClient(nh.settings().api_key, timeout=20)
        self.keep, self.retry, self.lock = keep, retry, threading.Lock()
        self.got, self.missing, self.asked = collections.OrderedDict(), {}, 0

    def get(self, source, t: int, parse):
        key = (source[0], t)
        with self.lock:
            if key in self.got:
                return self.got[key]
            if time.time() - self.missing.get(key, 0) < self.retry:
                return None
        name, value = source[2].format(utc(t)), None
        try:
            with h5py.File(io.BytesIO(self.read(source, t, name)), 'r') as f:
                value = parse(f, name)
        except KnmiError as e:
            if e.code != 404:
                say(f'{name}: {e}')
        except (OSError, ValueError, KeyError) as e:
            say(f'{name}: {e!r}')
        with self.lock:
            if value is None:
                self.missing[key] = time.time()
            else:
                self.got[key] = value
                while sum(k[0] == source[0] for k in self.got) > self.keep:
                    self.got.pop(min((k for k in self.got if k[0] == source[0]), key=lambda k: k[1]))
        return value

    def read(self, source, t: int, name: str) -> bytes:
        self.asked += 1
        url = f'{self.client._files_url(source[0], source[1])}/{urllib.parse.quote(name)}/url'
        return self.client._get(json.loads(self.client._get(url)).get('temporaryDownloadUrl'), auth=False)


def parse_radar(f, name: str) -> np.ndarray:
    if not na.same_grid(na.grid_dict(mn.grid_of(f))):
        raise ValueError('ander rooster')
    return na.counts(f['image1'])[0]


def parse_eth(f, name: str) -> np.ndarray:
    """Zoals nowcast_archief.read_eth_tar: tienden van een km, 255 = buiten bereik, 0 = geen echo."""
    img = f['image1']
    cal = img['calibration']
    formula = na._text(cal.attrs['calibration_formulas']).replace(' ', '').split('=')[1].replace('*PV', '')
    gain, offset = (float(x) for x in formula.replace('+-', '-').replace('-', '+-').lstrip('+').split('+'))
    if na._text(img.attrs['image_geo_parameter']) != 'HEIGHT_[KM]' or not na.same_grid(na.grid_dict(mn.grid_of(f))):
        raise ValueError('andere grootheid of ander rooster')
    raw = img['image_data'][:]
    out = np.clip(np.rint((raw.astype(np.float64) * gain + offset) * 10), 0, 254).astype(np.uint8)
    out[raw == int(na._num(cal.attrs['calibration_missing_data']))] = 0
    out[raw == int(na._num(cal.attrs['calibration_out_of_image']))] = 255
    return out


OBS_VARS = {'T': ('ta', 1), 'TD': ('td', 1), 'P': ('pp', 1), 'FH': ('Sav1H', 1), 'FX': ('Sx1H', 1), 'DD': ('dd', 1), 'N': ('n', 1),
            'Q': ('Q1H', 1), 'RH': ('R1H', 1), 'DR': ('D1H', 1 / 60), 'U': ('rh', 1), 'zon': ('ss', 1)}


def parse_obs(f, name: str) -> dict:
    """{naam: {stationcode: waarde}} in de eenheden van nowcast_kenmerken.ST_VARS; 'zon' zijn de minuten van 10 minuten."""
    codes = [int(s.decode()[-3:]) if s.decode().startswith('06') else -1 for s in f['station'][:]]
    if not np.isfinite(np.asarray(f['ta'][:], float)).any():
        raise ValueError('leeg bestand')                      # het KNMI zet soms eerst een leeg bestand neer
    return {k: {c: float(v) * scale for c, v in zip(codes, np.asarray(f[var][:], float).ravel()) if c > 0 and np.isfinite(v)}
            for k, (var, scale) in OBS_VARS.items() if var in f}


# ---------------------------------------------------------------- bronnen die zich gedragen als het archief
class LiveRadar(nk.Radar):
    def __init__(self, files: Files):
        self.files, self.limit = files, 0

    def raw(self, t: int):
        return None if t > self.limit else self.files.get(RADAR, t, parse_radar)

    def nodata(self, t: int) -> float:
        return float((self.raw(t) == na.MISSING).mean())

    def usable(self, t: int, slack: float = 0.03) -> bool:
        if self.raw(t) is None:
            return False
        with self.files.lock:
            times = [k[1] for k in self.files.got if k[0] == RADAR[0]]
        return self.nodata(t) <= min(self.nodata(x) for x in times if x <= self.limit) + slack


class LiveHoogte(nk.Hoogte):
    def __init__(self, files: Files, shift: int = ETH_SHIFT):
        self.files, self.shift = files, shift

    def km(self, t: int):
        h = self.files.get(ETH, t - self.shift, parse_eth)
        if h is None:
            return None
        out = np.minimum(h.astype(np.float32) / np.float32(10), nk.TOP_KM)
        out[h == 255] = np.nan
        return out


class LiveStations(kk.Stations):
    def __init__(self, files: Files):
        super().__init__()
        self.files, self.used, self.known = files, None, None

    def reporting(self) -> dict:
        """Welke stations een grootheid in de uurgegevens van het KNMI hebben (daar leerde het model van): het nieuwste
        maandbestand van het archief van voor 12 december. Live melden meer stations wind en regen."""
        if self.known is None:
            import gzip
            with gzip.open(os.path.join(na.root(), 'stations', '202611.json.gz')) as fh:
                rows = json.load(fh)
            self.known = {var: {r['station_code'] for r in rows if r.get(var) is not None} for var in kk.ST_VARS}
        return self.known

    def hour(self, end: int):
        if self.loc is None:
            self._locations()
        o = self.files.get(OBS, end, parse_obs)
        if o is None:
            return None
        codes = self.loc[0]
        row = np.full((len(kk.ST_VARS), len(codes)), np.nan, np.float32)
        ten = [o] + [self.files.get(OBS, end - k * 600, parse_obs) for k in range(1, 6)]
        for k, var in enumerate(kk.ST_VARS):
            for i, c in enumerate(codes):
                if c not in self.reporting()[var]:
                    continue
                if var == 'SQ':                                # zon: de som van de zes keer 10 minuten, in uren
                    v = [x['zon'].get(c) for x in ten if x is not None]
                    if len(v) == 6 and None not in v:
                        row[k, i] = sum(v) / 60
                elif c in o.get(var, {}):
                    row[k, i] = max(o[var][c], 0) if var in ('RH', 'DR') else o[var][c]
        return row

    def features(self, t: int, pr, pc):
        """Het laatste hele uur. Is dat bestand er nog niet (het komt 4 tot 10 minuten na het uur), dan het uur ervoor."""
        end = t - t % 3600
        self.used = end if self.hour(end) is not None else end - 3600
        return super().features(self.used, pr, pc)


class LiveHarmonie(kk.Harmonie):
    """De run die het onderzoek zou nemen (2,5 uur oud of ouder); is die er nog niet, dan een van de twee ervoor."""

    def __init__(self):
        super().__init__('p1')
        self.folder = os.path.join(nh.settings().data_dir, 'onderzoek', 'live', 'harmonie')
        self.api = nh.Api(nh.settings().api_key, gap=1.0, timeout=60)

    def path(self, run_t: int) -> str:
        return os.path.join(self.folder, f'{utc(run_t):%Y%m%d%H}.npz')

    def expected(self, t: int) -> int:
        return super().run_time(t)

    def run_time(self, t: int) -> int:
        for k in range(OLD_RUNS + 1):
            if os.path.exists(self.path(self.expected(t) - k * 3600)):
                return self.expected(t) - k * 3600
        return self.expected(t)

    def load(self, run_t: int):
        if run_t not in self.cache:
            if not os.path.exists(self.path(run_t)):
                return None                                    # niet onthouden: de run kan zo komen
            self.cache[run_t] = nh.lees(self.path(run_t))
            while len(self.cache) > self.keep:
                self.cache.popitem(last=False)
            if self.geo is None:
                self._geo(*self.cache[run_t])
        return self.cache[run_t]

    def fetch(self, run_t: int) -> bool:
        """Haalt een run op in de eigen map (het archief van de toets blijft ongemoeid)."""
        run = utc(run_t)
        os.makedirs(self.folder, exist_ok=True)
        keep, nh.run_path = nh.run_path, lambda series, r: self.path(int(r.timestamp()))
        try:
            ok = nh.fetch_run(self.api, 'p1', run, RUN_STEPS) == 'ok'
        finally:
            nh.run_path = keep
        for name in sorted(n for n in os.listdir(self.folder) if n.endswith('.npz') and '.part' not in n)[:-6]:
            os.remove(os.path.join(self.folder, name))
        return ok


# ---------------------------------------------------------------- het rekenen
class Model:
    """Beslisbomen, netwerk en de menging, precies zoals vastgezet in menging.json."""

    def __init__(self):
        import torch
        self.torch = torch
        torch.set_num_threads(2)
        with open(os.path.join(nh.settings().data_dir, 'onderzoek', 'live', 'menging.json'), encoding='utf-8') as fh:
            self.mix = json.load(fh)
        folder = nn.root('netwerk35')
        for name, want in self.mix['bestanden'].items():
            path = os.path.join(fc.out_dir() if name.startswith('model_') else folder, name)
            if mix.sha(path) != want:
                raise SystemExit(f'{name} is anders dan in menging.json is vastgezet: niet gestart.')
        boosters, self.meta = fc.load_final('r4_finale')
        self.trees = {thr: boosters[thr] for thr in (0.1, 1.0)}
        self.names = json.load(open(os.path.join(folder, 'opzet.json'), encoding='utf-8'))['getallen']
        self.nets = []
        for year in nn.YEARS:
            st = np.load(os.path.join(folder, f'schaal_{year}.npz'))
            net = nn.build_net(len(self.names) + 1)
            net.load_state_dict(torch.load(os.path.join(folder, f'netwerk_zonder_{year}.pt')))
            self.nets.append((net.eval(), st['mu'], st['sd']))

    def patches(self, t: int, f: dict, cols: dict, rad, eth) -> np.ndarray:
        """De zes uitsneden per rij, zoals nowcast_netwerk.day_rows."""
        lead = cols['minuten'].ravel().astype(np.float32)
        ve, vs = f['bew_oost_kmu'].ravel(), f['bew_zuid_kmu'].ravel()
        ok = np.isfinite(ve) & np.isfinite(vs)
        ve, vs = np.where(ok, ve, 0), np.where(ok, vs, 0)
        pr, pc = cols['rij'].ravel().astype(np.float32), cols['kolom'].ravel().astype(np.float32)
        out = np.zeros((len(lead), len(nn.CHANNELS), nn.SIZE, nn.SIZE), np.uint8)
        for k, back in enumerate(nn.BACK):
            big = nn.coarse(rad.mmh(t - back * 60) if rad.usable(t - back * 60) else None, 'gem')
            m = (lead + back) / 60
            out[:, k] = nn.rain_q(nn.crop(big, pr - vs * m, pc - ve * m))
            if back == 0:
                out[:, 4] = nn.rain_q(nn.crop(big, pr, pc))
        high = nn.coarse(eth.km(t), 'max')
        m = lead / 60
        out[:, 5] = np.minimum(255, np.round(np.minimum(nn.crop(high, pr - vs * m, pc - ve * m), nk.TOP_KM) * 14)).astype(np.uint8)
        return out

    def predict(self, t: int, f: dict, cols: dict, rad, eth) -> dict[str, dict[float, np.ndarray]]:
        """{'bomen' | 'netwerk' | 'samen': {drempel: kans (minuten, plek)}}"""
        shape = cols['minuten'].shape
        X = np.stack([f[n].ravel() for n in self.meta['namen']], 1).astype(np.float32)
        tree = {thr: b.predict(X, num_threads=2) for thr, b in self.trees.items()}
        img, sc = self.patches(t, f, cols, rad, eth), np.stack([f[n].ravel() for n in self.names], 1).astype(np.float32)
        logits, h_col = np.zeros((len(sc), 2)), self.names.index('h_regen')
        with self.torch.no_grad():
            for net, mu, sd in self.nets:
                for k in range(0, len(sc), 1024):
                    ix = np.arange(k, min(k + 1024, len(sc)))
                    p = self.torch.sigmoid(net(nn.img_input(img, ix), self.torch.from_numpy(nn.scal_input(sc, ix, mu, sd, h_col)))).numpy()
                    logits[ix] += nn.logit(p) / len(self.nets)
        sig = lambda x: 1 / (1 + np.exp(-x))  # noqa: E731
        out = {'bomen': {}, 'netwerk': {}, 'samen': {}}
        for j, thr in enumerate((0.1, 1.0)):
            a = self.mix['gewicht_netwerk'][str(thr)]
            out['bomen'][thr] = tree[thr].reshape(shape)
            out['netwerk'][thr] = sig(logits[:, j]).reshape(shape)
            out['samen'][thr] = sig(a * logits[:, j] + (1 - a) * nn.logit(tree[thr])).reshape(shape)
        return out

    def cuts(self, kind: str, thr: float) -> np.ndarray:
        d = (self.meta if kind == 'bomen' else self.mix)['drempels'][str(thr)]
        return np.array([d[str(L)] for L in kk.LEADS])

    def classes(self, p: dict, kind: str) -> np.ndarray:
        """0 droog, 1 licht (0,1 tot 1 mm/u), 2 vanaf 1 mm/u; (minuten, plek)."""
        a, b = (p[kind][thr] >= self.cuts(kind, thr)[:, None] for thr in (0.1, 1.0))
        return np.where(b, 2, np.where(a, 1, 0))


def merge(slots: list[dict], t: int, cls, mix_: dict) -> list[dict]:
    """De staafjes van het KNMI met de klassen van het model erin (zie boven)."""
    out = []
    for s in slots:
        end = int(dt.datetime.fromisoformat(s['start'].replace('Z', '+00:00')).timestamp()) + nk.STEP
        lead, v = (end - t) / 60, s['mmh']
        if not 15 < lead <= 120 or v is None:
            out.append(s)
            continue
        c = int(cls[int(np.argmin(np.abs(np.array(kk.LEADS) - lead)))])
        have = 2 if v >= 1 else 1 if v >= 0.1 else 0
        new = v if have == c else 0.0 if c == 0 else mix_['gewone_mmu']['licht' if c == 1 else 'vanaf1']
        out.append({**s, 'mmh': new})
    return out


# ---------------------------------------------------------------- live
class Engine(threading.Thread):
    """Rekent na elk nieuw radarbeeld de plekken die de afgelopen twee uur gevraagd zijn, en een nieuwe plek meteen."""

    def __init__(self, files: Files | None = None):
        super().__init__(daemon=True)
        self.files, self.model = files or Files(), Model()
        self.rad, self.eth = LiveRadar(self.files), LiveHoogte(self.files)
        self.st, self.har = LiveStations(self.files), LiveHarmonie()
        self.area = nk.netherlands(30)
        self.cells, self.results, self.cond = {}, {}, threading.Condition()
        self.t, self.status = 0, {'fase': 'opstarten'}

    def ask(self, cell, wait: float):
        """De uitkomst voor een cel, of None. Wacht hoogstens `wait` seconden op een eerste uitkomst."""
        end = time.time() + wait
        with self.cond:
            self.cells[cell] = time.time()
            self.cond.notify_all()
            while True:
                r = self.results.get(cell)
                if r and time.time() - r['t'] <= MAX_AGE + 300:
                    return r
                if time.time() >= end:
                    return None
                self.cond.wait(max(0.05, end - time.time()))

    def newest(self) -> int:
        """De tijd van het nieuwste radarbeeld dat er is."""
        now = int(time.time())
        for t in range(now - now % 300, now - 1800, -300):
            if t <= self.t:
                return self.t
            if now - t >= 75 and self.files.get(RADAR, t, parse_radar) is not None:
                return t
        return self.t

    def compute(self, t: int, cells: list) -> None:
        t0 = time.time()
        self.rad.limit = t
        with cf.ThreadPoolExecutor(6) as ex:                   # alles tegelijk ophalen, daarna rekenen
            hour = t - t % 3600
            jobs = [ex.submit(self.files.get, RADAR, t - k * 300, parse_radar) for k in range(0, 25)]
            jobs += [ex.submit(self.files.get, ETH, t - k * 300 - ETH_SHIFT, parse_eth) for k in (0, 3, 6, 12, 24)]
            jobs += [ex.submit(self.files.get, OBS, hour - k * 600, parse_obs) for k in (*range(0, 12), 18, 24)]
            cf.wait(jobs)
        t1 = time.time()
        pr, pc = np.array([c[0] for c in cells]), np.array([c[1] for c in cells])
        res = kk.issue_rows(t, self.rad, self.har, None, 0, 0, points=(pr, pc), eth=self.eth, st=self.st)
        run_t = self.har.run_time(t)
        inputs = {'radar': iso(t), 'hoogte': iso(t - ETH_SHIFT) if self.eth.km(t) is not None else None,
                  'harmonie': iso(run_t) if self.har.load(run_t) else None, 'stations': iso(self.st.used)}
        if res is None:
            self.status = {'fase': 'radarbeelden ontbreken', 'bronnen': inputs}
            return
        f, cols, _, _ = res
        ok = np.isfinite(f['h_leeftijd_uur']).all(0) & np.isfinite(f['st_temp']).all(0)
        p = self.model.predict(t, f, cols, self.rad, self.eth)
        cls = {k: self.model.classes(p, k) for k in p if k != 'netwerk'}
        with self.cond:
            for i, c in enumerate(cells):
                self.results[c] = {'t': t, 'ok': bool(ok[i]), 'klasse': {k: v[:, i] for k, v in cls.items()},
                                   'kans': {k: {str(thr): v[thr][:, i].round(3).tolist() for thr in v} for k, v in p.items()}}
            self.status = {'fase': 'loopt', 'bronnen': inputs, 'plekken': len(cells), 'gerekend': iso(int(time.time())),
                           'ophalen_s': round(t1 - t0, 1), 'rekenen_s': round(time.time() - t1, 1), 'verzoeken_knmi': self.files.asked}
            self.cond.notify_all()
        say(f'{utc(t):%H:%M} UTC, {len(cells)} plekken: ophalen {t1 - t0:.1f} s, rekenen {time.time() - t1:.1f} s, HARMONIE {utc(run_t):%H} UTC'
            f'{"" if inputs["harmonie"] else " ONTBREEKT"}, hoogte {"ja" if inputs["hoogte"] else "nee"}, stations {inputs["stations"][11:16]}')

    def harmonie_loop(self) -> None:
        while True:
            now, wait = int(time.time()), 60
            want = self.har.expected(now + 600)                # de run mag er iets eerder zijn dan 2,5 uur
            for k in range(OLD_RUNS + 1):
                run_t = want - k * 3600
                if os.path.exists(self.har.path(run_t)):
                    break
                try:
                    if self.har.fetch(run_t):
                        with self.cond:                        # opnieuw rekenen met de nieuwe run
                            self.cond.notify_all()
                        break
                except Exception as e:  # noqa: BLE001 - een run mag de rest niet stoppen
                    say(f'HARMONIE {utc(run_t):%d-%m %H} UTC: {e!r}')
                    break
                wait = 180
            time.sleep(wait)

    def run(self) -> None:
        threading.Thread(target=self.harmonie_loop, daemon=True).start()
        while not any(os.path.exists(self.har.path(self.har.expected(int(time.time())) - k * 3600)) for k in range(OLD_RUNS + 1)):
            self.status = {'fase': 'wacht op de eerste HARMONIE-run'}
            time.sleep(1)
        while True:
            try:
                t = self.newest()
                with self.cond:
                    self.cells = {c: a for c, a in self.cells.items() if time.time() - a < 7200}
                    cells = list(self.cells)
                todo = cells if t > self.t else [c for c in cells if c not in self.results or self.results[c]['t'] < t]
                if t and todo:
                    self.compute(t, todo)
                self.t = t
            except Exception as e:  # noqa: BLE001 - een beeld mag de server niet stoppen
                say(f'rekenen mislukt: {e!r}')
                self.status = {'fase': f'rekenen mislukt: {e!r}'}
            with self.cond:
                if all(c in self.results for c in self.cells):
                    self.cond.wait(15)


def iso(t: int) -> str:
    return utc(t).isoformat().replace('+00:00', 'Z')


def serve(port: int) -> None:
    import uvicorn
    from starlette.applications import Starlette
    from starlette.requests import Request
    from starlette.responses import FileResponse, JSONResponse, RedirectResponse, Response
    from starlette.routing import Route
    engine = Engine()
    engine.start()
    head = {'Access-Control-Allow-Origin': '*', 'Cache-Control': 'no-store'}
    repo = os.path.abspath(os.path.join(HERE, '..', '..'))

    def upstream(path: str, query: str):
        req = urllib.request.Request(f'{API}/{path}' + (f'?{query}' if query else ''), headers={'User-Agent': 'regen-lokaal/1.0'})
        try:
            with urllib.request.urlopen(req, timeout=12) as r:
                return r.status, r.read(), r.headers.get('Content-Type', 'application/json')
        except urllib.error.HTTPError as e:
            return e.code, e.read(), e.headers.get('Content-Type', 'application/json')
        except OSError as e:
            return 502, json.dumps({'error': f'api.regenapp.nl niet bereikbaar: {e}'}).encode(), 'application/json'

    def place(req: Request, wait: float):
        """(cel of None, uitkomst of None)"""
        try:
            r, c = nk.cell_of(float(req.query_params['lat']), float(req.query_params['lon']))
        except (KeyError, ValueError):
            return None, None
        if not (0 <= r < nk.NROWS and 0 <= c < nk.NCOLS and engine.area[r, c]):
            return None, None
        res = engine.ask((r, c), wait)
        return (r, c), res

    def usable(res) -> bool:
        return bool(res and res['ok'] and time.time() - res['t'] <= MAX_AGE)

    def api(req: Request):  # gewone functie: Starlette draait hem in een eigen draad, dus wachten mag
        kind, path = req.path_params['soort'], req.path_params['pad']
        if kind not in ('samen', 'bomen', 'knmi') or not (path == 'health' or path.startswith('v1/')):
            return JSONResponse({'error': 'onbekend adres'}, status_code=404, headers=head)
        with cf.ThreadPoolExecutor(1) as ex:
            job = ex.submit(upstream, path, req.url.query)
            res = place(req, 13.0)[1] if path == 'v1/point' and kind != 'knmi' else None
            code, body, ctype = job.result()
        if code == 200 and usable(res):
            data = json.loads(body)
            if data.get('nowcast'):
                data['nowcast']['slots'] = merge(data['nowcast']['slots'], res['t'], res['klasse'][kind], engine.model.mix)
                data['nowcast']['model'] = {'soort': kind, 'radar': iso(res['t'])}
                body = json.dumps(data).encode()
        return Response(body, code, headers={**head, 'Content-Type': ctype})

    def check(req: Request):
        cell, res = place(req, 0.0)
        code, body, _ = upstream('v1/point', urllib.parse.urlencode({k: req.query_params.get(k, '') for k in ('lat', 'lon')}))
        nc = json.loads(body).get('nowcast') if code == 200 else None
        out = {'status': engine.status, 'nu': iso(int(time.time())), 'binnen_gebied': cell is not None, 'bruikbaar': usable(res),
               'knmi': nc and {'uitgegeven': nc['issued'], 'slots': nc['slots']}, 'minuten': kk.LEADS}
        if res:
            out['radar'] = iso(res['t'])
            out['kans'] = res['kans']
            out['klasse'] = {k: v.tolist() for k, v in res['klasse'].items()}
            out['drempel'] = {k: {str(thr): engine.model.cuts(k, thr).round(3).tolist() for thr in (0.1, 1.0)} for k in ('bomen', 'samen')}
            if nc and usable(res):
                out['slots'] = {k: merge(nc['slots'], res['t'], res['klasse'][k], engine.model.mix) for k in ('bomen', 'samen')}
        return JSONResponse(out, headers=head)

    def web(req: Request):
        name = req.path_params.get('naam') or 'index.html'
        if name not in WEB:                                    # alleen de app zelf, nooit de rest van de repo
            return Response('niet gevonden', 404)
        return FileResponse(os.path.join(repo, name), headers={**head, 'Content-Type': WEB[name]})

    def home(req: Request):
        if 'api' not in req.query_params:
            return RedirectResponse(f'/?api=http://localhost:{port}/samen')
        return web(req)

    app = Starlette(routes=[Route('/', home), Route('/controle', lambda r: FileResponse(os.path.join(HERE, 'nowcast_live.html'), headers=head)),
                            Route('/controle.json', check), Route('/{soort}/{pad:path}', api), Route('/{naam}', web)])
    say(f'app: http://localhost:{port}/   controle: http://localhost:{port}/controle')
    uvicorn.run(app, host='127.0.0.1', port=port, log_level='warning')


# ---------------------------------------------------------------- narekenen op een open dag
def nakijken(moment: str) -> None:
    """Dezelfde uitgifte uit het archief en uit de losse bestanden: zijn de kenmerken en de kansen gelijk? Daarna met het
    hoogtebeeld van 5 minuten eerder, zoals live."""
    when = dt.datetime.fromisoformat(moment).replace(tzinfo=UTC)
    if when >= CLOSED_FROM - dt.timedelta(hours=3):
        raise SystemExit('Alleen dagen tot en met 11 december 2026 (lat2.md).')
    t = int(when.timestamp())
    model, files = Model(), Files()
    r = np.random.default_rng(5)
    rows, cols_ = np.nonzero(nk.netherlands(30))
    j = r.choice(len(rows), 300, replace=False)
    pts = (rows[j], cols_[j])
    out = {}
    har = kk.Harmonie('p1')
    for name in ('archief', 'live', 'live-5'):
        if name == 'archief':
            rad, eth, st = nk.Radar(keep=2), nk.Hoogte(keep=2), kk.Stations()
        else:
            rad, eth, st = LiveRadar(files), LiveHoogte(files, 0 if name == 'live' else ETH_SHIFT), LiveStations(files)
            rad.limit = t
        f, cols, _, _ = kk.issue_rows(t, rad, har, None, 0, 0, points=pts, eth=eth, st=st)
        p = model.predict(t, f, cols, rad, eth)
        out[name] = (f, p, {k: model.classes(p, k) for k in ('bomen', 'samen')})
    fa, pa, ca = out['archief']
    fl = out['live'][0]
    diff = []
    for n in fa:
        a, b = fa[n], fl[n]
        d = np.nanmax(np.abs(a - b)) if (np.isfinite(a) & np.isfinite(b)).any() else 0
        nan = float((np.isfinite(a) != np.isfinite(b)).mean())
        if d > 1e-4 or nan:
            diff.append(f'{n} (hoogstens {d:.3g}' + (f', {100 * nan:.0f} % wel/niet leeg)' if nan else ')'))
    print(f'{moment} UTC, 300 plekken x 8 tijden: {len(fa) - len(diff)} van {len(fa)} kenmerken gelijk; anders: {", ".join(diff) or "geen"}')
    for name in ('live', 'live-5'):
        for k in ('bomen', 'samen'):
            d = max(float(np.abs(out[name][1][k][thr] - pa[k][thr]).max()) for thr in (0.1, 1.0))
            same = float((out[name][2][k] == ca[k]).mean())
            print(f'  {name:6s} {k:6s}: kans hoogstens {d:.3f} anders, zelfde klasse in {100 * same:.1f} % ({100 * float((ca[k] > 0).mean()):.0f} % nat)')


# ---------------------------------------------------------------- de menging op de open dagen van 2026
class Later(nk.Hoogte):
    """De hoogte uit het archief, zoals live: het beeld van 5 minuten eerder."""
    def km(self, t: int):
        return super().km(t - ETH_SHIFT)


def open_day(args):
    day, per_day = args
    model = open_day.model = getattr(open_day, 'model', None) or Model()       # een keer laden per proces
    s = np.load(mn.day_file(dt.date.fromisoformat(day)))
    common = mn.Common(mn.BLEND_LAT, mn.BLEND_LON, nk.radar_grid())
    cells = [common.cell(float(a), float(b)) for a, b in zip(s['station_lat'], s['station_lon'])]
    pts = np.array([common.rows[c] for c in cells]), np.array([common.cols[c] for c in cells])
    rad, eth, st, har = nk.Radar(keep=2), Later(keep=2), kk.Stations(), kk.Harmonie('p1')
    li = [list(s['leads']).index(L) for L in kk.LEADS]
    good = np.flatnonzero(s['ok'])
    rows = []
    for k in good[np.linspace(0, len(good) - 1, min(per_day, len(good))).astype(int)]:
        t = int(s['issues'][k])
        res = kk.issue_rows(t, rad, har, None, 0, 0, points=pts, eth=eth, st=st)
        if res is None or not np.isfinite(res[0]['h_leeftijd_uur']).all():      # zonder HARMONIE toont de app het KNMI
            continue
        p = model.predict(t, res[0], res[1], rad, eth)
        rows.append(np.stack([s['o_pt'][k][li], s['f_pt'][k][li], model.classes(p, 'bomen'), model.classes(p, 'samen')]))
    return day, np.array(rows, np.float32)                                      # (uitgifte, 4, minuten, station)


def open2026(per_day: int, workers: int) -> None:
    """De vastgezette menging, met de vaste drempels, naast de beslisbomen en de KNMI-nowcast op de 52 stations."""
    import csv
    with open(mn.SAMPLE, encoding='utf-8') as fh:
        days = sorted(r['dag'] for r in csv.DictReader(fh) if '2026-01-08' <= r['dag'] <= '2026-12-11')
    days = [d for d in days if os.path.exists(mn.day_file(dt.date.fromisoformat(d)))]
    say(f'{len(days)} open dagen, {per_day} uitgiften per dag')
    got = {}
    with cf.ProcessPoolExecutor(workers) as ex:
        for i, (day, a) in enumerate(ex.map(open_day, [(d, per_day) for d in days])):
            if len(a):
                got[day] = a
            if i % 10 == 9:
                say(f'{i + 1} van {len(days)} dagen')
    late = np.array(kk.LEADS) >= 60
    lines = [f'De menging op de open dagen van 2026 ({len(got)} dagen, {sum(len(a) for a in got.values())} uitgiften, 52 stations), 60 tot 120 '
             'minuten vooruit, vaste drempels, hoogtebeeld van 5 minuten eerder. Interval 90 %, bootstrap over dagen.']
    for thr, cl in ((0.1, 1), (1.0, 2)):
        tab = {n: [] for n in ('KNMI-nowcast', 'beslisbomen', 'menging')}
        for a in got.values():
            ob, kn = a[:, 0][:, late], a[:, 1][:, late]
            ok = np.isfinite(ob) & np.isfinite(kn)
            for n, f in (('KNMI-nowcast', kn >= thr), ('beslisbomen', a[:, 2][:, late] >= cl), ('menging', a[:, 3][:, late] >= cl)):
                tab[n].append(nn.counts(f[ok], (ob >= thr)[ok], 1.0))
        tab = {n: np.array(v, float) for n, v in tab.items()}
        for n, v in tab.items():
            h, m, f = v.sum(0)
            lines.append(f'  {thr} mm/u  {n:13s} CSI {h / (h + m + f):.3f}  verwacht/gemeten {(h + f) / (h + m):.2f}')
        for a, b in (('menging', 'beslisbomen'), ('menging', 'KNMI-nowcast')):
            lines.append('           {} min {}: {:+.3f} [{:+.3f} {:+.3f}]'.format(a, b, *nn.boot(tab[a], tab[b])))
    text = '\n'.join(lines)
    print(text, flush=True)
    with open(os.path.join(nh.settings().data_dir, 'onderzoek', 'live', 'open2026.txt'), 'w', encoding='utf-8') as fh:
        fh.write(text + '\n')


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='wat', required=True)
    s = sub.add_parser('serve')
    s.add_argument('--port', type=int, default=8790)
    n = sub.add_parser('nakijken')
    n.add_argument('moment')
    o = sub.add_parser('open2026')
    o.add_argument('--per-dag', type=int, default=4)
    o.add_argument('--processen', type=int, default=2)
    a = ap.parse_args()
    kk_ok = kk.VERSION == 'v3' and [m.__name__ for m in kk.EXTRA] == ['nowcast_extra_a', 'nowcast_extra_b']
    if not kk_ok:
        raise SystemExit('REGEN_KENMERKEN_VERSIE en REGEN_EXTRA staan anders dan bij het vastgelegde model.')
    if a.wat == 'serve':
        serve(a.port)
    elif a.wat == 'open2026':
        open2026(a.per_dag, a.processen)
    else:
        nakijken(a.moment)


if __name__ == '__main__':
    main()
