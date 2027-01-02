"""Meerdere fijnmazige weermodellen naast elkaar: wat voegen verse runs en andere modellen toe aan de regenverwachting
van een tot twee uur vooruit?

Idee van Ima (27 december 2026): HARMONIE gaf winst naast de radar; er zijn meer modellen met vakken van ±2 km die
Nederland dekken. Kijk wanneer elk model slecht scoort en laat ze elkaars zwakke plekken aanvullen. Twee stappen, allebei
alleen op de open dagen van 2026 (steekproef, 8 januari tot en met 11 december; de nieuwe dagen vanaf 12 december
blijven dicht, zie verificatie/nowcast/lat2.md). Het vastgelegde model en de rekenscripts van de toets blijven ongemoeid:
dit bestand leest alleen.

Stap 1, met wat er al ligt (`runs`): in het archief staan van elke uur-run van HARMONIE op de steekproefdagen de uren
2 tot en met 6, en van de runs van 00, 06, 12 en 18 UTC de uren 1 tot en met 11. Daarmee meten we op de 52 stations
hoe goed HARMONIE alleen is naargelang de run ouder is, en of meerdere runs samen iets toevoegen aan het model.

Stap 2, andere modellen (`ophalen`, `stand`, `meet`): Open-Meteo bewaart sinds 2 april 2026 van elk model één run per
drie uur, op te vragen per punt (single-runs-api.open-meteo.com). We halen voor de 80 open dagen sinds 2 april de runs
van 00, 03, ... 21 UTC en de eerste twee van de dag erna, van drie modellen: HARMONIE (KNMI, ter controle en om eerlijk
te vergelijken), ICON-D2 (Duitse weerdienst) en AROME (Météo-France, rooster van 0,01 graad). Per run de neerslag per
uur en per kwartier en de onstabiliteit (CAPE) per uur, 12 uur vooruit, op het roosterpunt bij elk station.

De gratis dienst staat hoogstens 600 verzoeken per minuut, 5.000 per uur en 10.000 per dag toe, en een verzoek voor n
plekken telt als n. Daarom in vijf groepen stations (10 of 11, elk verspreid van zuid naar noord): de eerste groep past
in één dag, zodat er dan voor álle dagen een uitkomst is; de andere vier vullen aan. Het script houdt zelf een teller
bij en blijft onder 9.000 per dag en 4.500 per uur. Het hervat waar het was. Sinds 27 december 2026 (akkoord van Ima)
doet de geplande taak "Regen - archief ophalen" elk half uur een stukje (nowcast_archief.py roept `ophalen(minutes=20)`
aan), zodat het een herstart van de laptop overleeft; een slot zorgt dat er nooit twee tegelijk ophalen. Als alles
binnen is, draait dezelfde taak één keer de meting op alle stations (`finish`).

    python -I nowcast_modellen.py ophalen            # met de hand: loopt tot alles er is (dagen)
    python -I nowcast_modellen.py ophalen --minuten 20   # een stukje, zoals de taak het doet
    python -I nowcast_modellen.py stand
    python -I nowcast_modellen.py runs [--workers 4]  # stap 1
    python -I nowcast_modellen.py meet                # stap 2, op wat er is opgehaald

Uitkomsten: <data>/onderzoek/modellen/ (niet in git); de verslagen komen in verificatie/nowcast/modellen-*.txt."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import json
import os
import sys
import time
import urllib.error
import urllib.request

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))

UTC = dt.timezone.utc
OPEN_FIRST, OPEN_LAST = '2026-01-08', '2026-12-11'      # de open dagen van de steekproef (lat2.md: daarna dicht)
API_FIRST = '2026-04-02'                                  # eerste dag met runs bij Open-Meteo (nagegaan 27 dec 2026)
API = 'https://single-runs-api.open-meteo.com/v1/forecast'
MODELS = ['knmi_harmonie_arome_netherlands', 'icon_d2', 'meteofrance_arome_france_hd']
SHORT = {'knmi_harmonie_arome_netherlands': 'harmonie', 'icon_d2': 'icon', 'meteofrance_arome_france_hd': 'arome'}
HOURS = 13                                                # het uur van de run zelf en 12 uur vooruit
GROUPS = 5
DAY_BUDGET, HOUR_BUDGET, MINUTE_BUDGET = 9000.0, 4500.0, 450.0


OUT = None                                                # waar `say` schrijft als er geen scherm is (de geplande taak)


def say(*a) -> None:
    print(dt.datetime.now().strftime('%d-%m %H:%M:%S'), *a, flush=True, file=OUT or sys.stdout)


def data_root() -> str:
    import nowcast_harmonie as nh
    return os.path.join(nh.settings().data_dir, 'onderzoek', 'modellen')


def sample_days(first: str = OPEN_FIRST) -> list[dict]:
    """De open dagen van 2026 in de volgorde van de steekproef (een willekeurige volgorde: een deel is ook een steekproef)."""
    import meet_nowcast as mn
    with open(mn.SAMPLE, encoding='utf-8') as fh:
        rows = [r for r in csv.DictReader(fh) if first <= r['dag'] <= OPEN_LAST]
    rows = [r for r in rows if os.path.exists(mn.day_file(dt.date.fromisoformat(r['dag'])))]
    return sorted(rows, key=lambda r: int(r['volgorde']))


def stations() -> dict:
    """De 52 stations van de meting (uit een dagbestand), met de groep waarin ze worden opgehaald."""
    import meet_nowcast as mn
    s = np.load(mn.day_file(dt.date.fromisoformat(sample_days()[0]['dag'])))
    lat, lon = s['station_lat'].astype(float), s['station_lon'].astype(float)
    group = np.empty(len(lat), int)
    group[np.argsort(lat, kind='stable')] = np.arange(len(lat)) % GROUPS
    return {'id': [str(x) for x in s['station_id']], 'lat': lat, 'lon': lon, 'group': group}


def day_runs(day: str) -> list[dt.datetime]:
    """De runs die bij een radardag horen (uitgiften van 08 UTC tot 06 UTC de dag erna): 00, 03 ... 21 en 00, 03 erna."""
    d0 = dt.datetime.fromisoformat(day).replace(tzinfo=UTC)
    return [d0 + dt.timedelta(hours=3 * k) for k in range(10)]


# ---------------------------------------------------------------- stap 2: ophalen bij Open-Meteo
def om_path(group: int, run: dt.datetime) -> str:
    return os.path.join(data_root(), 'openmeteo', f'groep{group}', f'{run:%Y%m%d%H}.json.gz')


class Meter:
    """Onze eigen teller van wat de verzoeken kostten, zodat we onder de grenzen van de dienst blijven."""

    def __init__(self):
        self.path = os.path.join(data_root(), 'openmeteo', 'teller.json')
        self.log: list[list[float]] = []
        if os.path.exists(self.path):
            with open(self.path, encoding='utf-8') as fh:
                self.log = json.load(fh)

    def used(self, seconds: float) -> float:
        now = time.time()
        return sum(c for t, c in self.log if now - t < seconds)

    def wait_for(self, cost: float, deadline: float | None = None, quiet: bool = False) -> bool:
        """Wacht tot een verzoek van `cost` binnen de grenzen past. Met `deadline` (time.monotonic): False als het wachten
        langer duurt dan tot dan, zodat een stukje van de geplande taak op tijd stopt."""
        while True:
            now = time.time()
            self.log = [e for e in self.log if now - e[0] < 86400]
            for span, budget in ((86400, DAY_BUDGET), (3600, HOUR_BUDGET), (60, MINUTE_BUDGET)):
                if self.used(span) + cost > budget:
                    oldest = min(t for t, _ in self.log if now - t < span)
                    pause = max(5.0, min(oldest + span - now + 2, 1800))
                    which = 'een dag' if span == 86400 else 'een uur' if span == 3600 else 'een minuut'
                    if deadline is not None and time.monotonic() + pause > deadline:
                        if not quiet:
                            say(f'grens van {which} bereikt ({self.used(span):.0f}): verder bij de volgende keer')
                        return False
                    if span > 60 and deadline is None:
                        say(f'grens van {which} bereikt ({self.used(span):.0f}): wacht {pause / 60:.0f} min')
                    time.sleep(pause)
                    break
            else:
                return True

    def add(self, cost: float) -> None:
        self.log.append([time.time(), cost])
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path + '.part', 'w', encoding='utf-8') as fh:
            json.dump(self.log, fh)
        os.replace(self.path + '.part', self.path)


def fetch(run: dt.datetime, lat, lon) -> tuple[str, object, float]:
    """('ok', antwoord, kosten) | ('ontbreekt', reden, kosten) | ('wacht', reden, 0) bij te veel verzoeken."""
    q = (f'?latitude={",".join(f"{v:.4f}" for v in lat)}&longitude={",".join(f"{v:.4f}" for v in lon)}'
         f'&hourly=precipitation,cape&minutely_15=precipitation&models={",".join(MODELS)}'
         f'&run={run:%Y-%m-%dT%H:%M}&forecast_hours={HOURS}&forecast_minutely_15={4 * HOURS}')
    req = urllib.request.Request(API + q, headers={'User-Agent': 'python-urllib'})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            cost = float(r.headers.get('X-RateLimit-Cost') or len(lat))
            return 'ok', json.loads(r.read()), cost
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8', 'replace')[:300]
        if e.code == 429:
            return 'wacht', body, 0.0
        if e.code == 400 and 'not available' in body:
            return 'ontbreekt', body, float(e.headers.get('X-RateLimit-Cost') or 1)
        raise RuntimeError(f'HTTP {e.code}: {body}') from e


def todo() -> list[tuple[int, dt.datetime]]:
    days = sample_days(API_FIRST)
    out, seen = [], set()
    for g in range(GROUPS):
        for r in days:
            for run in day_runs(r['dag']):
                if (g, run) not in seen:
                    seen.add((g, run))
                    out.append((g, run))
    return out


def take_lock():
    """Een slot dat vanzelf vrijkomt als het proces stopt. None als een ander proces al aan het ophalen is."""
    folder = os.path.join(data_root(), 'openmeteo')
    os.makedirs(folder, exist_ok=True)
    lock = open(os.path.join(folder, 'ophalen.lock'), 'w')
    try:
        try:
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except ImportError:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock.close()
        return None
    return lock


def ophalen(minutes: float | None = None, to_log: bool = False) -> None:
    """Zonder `minutes`: doorgaan tot alles er is, en wachten als een grens bereikt is. Met `minutes`: een stukje, en
    stoppen zodra de tijd om is, een grens bereikt is of de dienst niet antwoordt. Zo roept de geplande taak "Regen -
    archief ophalen" het sinds 27 december 2026 elk half uur aan (nowcast_archief.py), zodat het ophalen een herstart
    van de laptop overleeft. Met `to_log` gaan de regels naar ophalen.log in de datamap."""
    global OUT
    lock = take_lock()
    if lock is None:
        if not to_log:
            say('er loopt al een ophaalproces')
        return
    try:
        jobs = [(g, run) for g, run in todo() if not os.path.exists(om_path(g, run)) and not os.path.exists(om_path(g, run) + '.ontbreekt')]
        log_path = os.path.join(data_root(), 'ophalen.log')
        if not jobs:
            if to_log:
                OUT = open(log_path, 'a', encoding='utf-8')
                finish()
            else:
                say('alles is al opgehaald')
            return
        st, meter, start, patient = stations(), Meter(), time.monotonic(), minutes is None
        deadline = None if patient else start + minutes * 60
        if not meter.wait_for(11, deadline, quiet=True):
            return                                      # een grens komt in dit stukje niet vrij: stil tot de volgende keer
        if to_log:
            OUT = open(log_path, 'a', encoding='utf-8')
        say(f'{len(jobs)} verzoeken te gaan; laatste 24 uur al {meter.used(86400):.0f} van {DAY_BUDGET:.0f} gebruikt'
            + ('' if patient else f' (een stukje van hoogstens {minutes:.0f} minuten)'))
        trouble = 0
        for n, (g, run) in enumerate(jobs):
            left = f'{n} opgehaald, nog {len(jobs) - n} te gaan'
            if not patient and time.monotonic() - start > minutes * 60:
                say(f'tijd om: {left}')
                return
            pick = np.flatnonzero(st['group'] == g)
            path = om_path(g, run)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            while True:
                if not meter.wait_for(len(pick), deadline):
                    say(left)
                    return
                try:
                    kind, got, cost = fetch(run, st['lat'][pick], st['lon'][pick])
                except (urllib.error.URLError, TimeoutError, RuntimeError, OSError, ValueError) as e:
                    trouble += 1
                    pause = min(300 * trouble, 3600)
                    if not patient:
                        say(f'{run:%Y-%m-%d %H} groep {g}: {str(e)[:160]}; verder bij de volgende keer ({left})')
                        return
                    say(f'{run:%Y-%m-%d %H} groep {g}: {str(e)[:160]}; over {pause // 60} min opnieuw')
                    time.sleep(pause)
                    continue
                if kind == 'wacht':
                    trouble += 1
                    pause = 600 if trouble < 3 else 3600
                    meter.add(float(len(pick)))
                    if not patient:
                        say(f'de dienst zegt: te veel verzoeken ({str(got)[:120]}); verder bij de volgende keer ({left})')
                        return
                    say(f'de dienst zegt: te veel verzoeken ({str(got)[:120]}); wacht {pause // 60} min')
                    time.sleep(pause)
                    continue
                break
            trouble = 0
            meter.add(cost)
            if kind == 'ontbreekt':
                with open(path + '.ontbreekt', 'w', encoding='utf-8') as fh:
                    fh.write(str(got))
                say(f'{run:%Y-%m-%d %H} groep {g}: ontbreekt ({str(got)[:100]})')
                continue
            got = got if isinstance(got, list) else [got]
            body = {'run': run.isoformat(), 'groep': g, 'stations': [st['id'][i] for i in pick], 'modellen': MODELS,
                    'opgehaald': dt.datetime.now(UTC).isoformat(timespec='seconds'), 'antwoord': got}
            with gzip.open(path + '.part', 'wt', encoding='utf-8') as fh:
                json.dump(body, fh, separators=(',', ':'))
            os.replace(path + '.part', path)
            if n % 50 == 0:
                say(f'{n + 1} van {len(jobs)}: {run:%Y-%m-%d %H} groep {g} (kosten {cost:.0f}; laatste uur {meter.used(3600):.0f}, dag {meter.used(86400):.0f})')
        say('alles opgehaald')
        if to_log:
            finish()
    finally:
        if OUT is not None:
            OUT.close()
            OUT = None
        lock.close()


def finish() -> None:
    """Als alles binnen is, één keer de meting op alle stations (akkoord van Ima, 27 december 2026: "Ja vanzelf"). Draait
    in de geplande taak, op lagere voorrang, ongeveer een uur. Wordt het afgebroken (laptop van de stroom), dan begint
    het de volgende keer opnieuw; wat al gerekend is blijft bewaard. Na drie mislukte pogingen niet meer."""
    marker, tries = os.path.join(data_root(), 'meting-alle-stations.klaar'), os.path.join(data_root(), 'meting-alle-stations.pogingen')
    if os.path.exists(marker):
        return
    n = int(open(tries).read() or 0) if os.path.exists(tries) else 0
    if n >= 3:
        return
    with open(tries, 'w') as fh:
        fh.write(str(n + 1))
    say(f'alles is binnen: de meting op alle stations start (poging {n + 1}, ongeveer een uur)')
    if os.name == 'nt':
        import ctypes
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        k.SetPriorityClass(k.GetCurrentProcess(), 0x00004000)       # lagere voorrang: de laptop blijft bruikbaar
    meet(show=False)
    with open(marker, 'w') as fh:
        fh.write(dt.datetime.now().isoformat(timespec='seconds'))
    say('meting klaar: verificatie/nowcast/modellen-andere.txt')


def stand() -> None:
    days, meter = sample_days(API_FIRST), Meter()
    print(f'{len(days)} open dagen sinds {API_FIRST}; laatste uur {meter.used(3600):.0f} en laatste dag {meter.used(86400):.0f} verzoeken geteld')
    for g in range(GROUPS):
        full = sum(all(os.path.exists(om_path(g, run)) for run in day_runs(r['dag'])) for r in days)
        runs = {run for r in days for run in day_runs(r['dag'])}
        have = sum(os.path.exists(om_path(g, run)) for run in runs)
        miss = sum(os.path.exists(om_path(g, run) + '.ontbreekt') for run in runs)
        print(f'  groep {g}: {have} van {len(runs)} runs ({miss} ontbreken bij de dienst), {full} van {len(days)} dagen compleet')
    marker = os.path.join(data_root(), 'meting-alle-stations.klaar')
    print('  meting op alle stations: ' + (f'gedaan op {open(marker).read()}' if os.path.exists(marker) else 'start vanzelf als alles binnen is'))


# ---------------------------------------------------------------- stap 1: de runs van HARMONIE uit ons eigen archief
LEADS = [60, 75, 90, 105, 120]         # minuten vooruit: het tweede uur, waar een weermodel het meest kan toevoegen
AGES = [1, 2, 3, 4, 5]                 # uur-runs: zoveel uur oud op het moment van de verwachting (live is 3 de nieuwste)
FEATS = ['punt', 'gem10', 'gem30', 'nat30', 'max30']
SYN = len(AGES)                        # plaats van de run "zoals bij het leren": de nieuwste van 00, 06, 12 of 18 UTC
X_H = ['h_leeftijd_uur', 'h_regen', 'h_regen_30', 'h_nat_30']
THRESHOLDS = (0.1, 1.0)


def rain_only(path: str) -> tuple[dict, dict]:
    """Alleen de neerslagsom en het vaste deel van een run (nowcast_harmonie.lees pakt alle 43 velden uit)."""
    import nowcast_harmonie as nh
    with np.load(path) as z:
        meta = json.loads(str(z['meta']))
        table = {f[0]: f for f in meta['velden']}
        d = {'neerslag_som': nh.decode(nh.undelta(z['neerslag_som']), table['neerslag_som'][2], table['neerslag_som'][3])}
        d.update({f[0]: nh.decode(z[f[0]], f[2], f[3]) for f in meta.get('vast', []) if f[0] in z})
    return meta, d


class RunRain:
    """De regen van een run in een uur, op de stations: het punt zelf, het gemiddelde binnen 10 en 30 km, het natte
    deel binnen 30 km en het maximum binnen 30 km. Dezelfde vensters als de kenmerken van het model (h_regen...)."""

    def __init__(self, pr: np.ndarray, pc: np.ndarray):
        import nowcast_kenmerken as kk
        self.kk, self.har, self.pr, self.pc = kk, kk.Harmonie('p1'), pr, pc
        self.runs: dict = {}
        self.vals: dict = {}

    def member(self, run_t: int, hour: int):
        from scipy import ndimage
        import nowcast_harmonie as nh
        key = (run_t, hour)
        if key not in self.vals:
            if run_t not in self.runs:
                path = nh.run_path('p1', dt.datetime.fromtimestamp(run_t, UTC))
                self.runs[run_t] = rain_only(path) if os.path.exists(path) else None
                if self.runs[run_t] is not None and self.har.geo is None:
                    self.har._geo(*self.runs[run_t])
            got = self.runs[run_t]
            rain = None if got is None else self.kk.hour_fields(got[0], got[1], {}, 'som', 'neerslag_som', hour)
            if rain is None:
                self.vals[key] = None
            else:
                at = lambda f: self.har.at(self.pr, self.pc, f)  # noqa: E731
                wet = (rain >= 0.1).astype(np.float32)
                self.vals[key] = np.stack([at(rain), at(ndimage.uniform_filter(rain, 11, mode='nearest')),
                                           at(ndimage.uniform_filter(rain, 31, mode='nearest')),
                                           at(ndimage.uniform_filter(wet, 31, mode='nearest')),
                                           at(ndimage.maximum_filter(rain, 31, mode='nearest'))])
        return self.vals[key]


def runs_file(day_iso: str) -> str:
    return os.path.join(data_root(), 'runs', day_iso + '.npz')


def station_cells(s) -> tuple[np.ndarray, np.ndarray]:
    import meet_nowcast as mn
    import nowcast_kern as nk
    common = mn.Common(mn.BLEND_LAT, mn.BLEND_LON, nk.radar_grid())
    cells = [common.cell(float(a), float(b)) for a, b in zip(s['station_lat'], s['station_lon'])]
    return np.array([common.rows[j, i] for j, i in cells]), np.array([common.cols[j, i] for j, i in cells])


def runs_day(day_iso: str) -> str | None:
    """Per (uitgifte, minuten, station): gemeten regen, KNMI-nowcast, de kansen van het model (uit de verliesanalyse van
    21 december: dezelfde als in de toets) en de regen van HARMONIE uit runs van 1 tot 5 uur oud en uit de run "zoals
    bij het leren"."""
    import meet_nowcast as mn
    import nowcast_harmonie as nh
    target = runs_file(day_iso)
    if os.path.exists(target):
        return target
    kfile = os.path.join(nh.settings().data_dir, 'onderzoek', 'verlies', 'kenmerken2026', day_iso + '.npz')
    if not os.path.exists(kfile):
        return None
    s, z = np.load(mn.day_file(dt.date.fromisoformat(day_iso))), np.load(kfile)
    pr, pc = station_cells(s)
    n_st, rr = len(pr), RunRain(pr, pc)
    names = [str(n) for n in z['namen']]
    key = {(int(t), int(L), int(st)): i for i, (t, L, st) in enumerate(zip(z['t'], z['L'], z['station']))}
    out = {k: [] for k in ('t', 'L', 'station', 'obs', 'knmi', 'p01', 'p10', 'syn_age', 'mem', 'x_h')}
    for k, t in enumerate(s['issues']):
        t = int(t)
        if not s['ok'][k] or (t, 60, 0) not in key:
            continue
        syn = ((t - 9000) // 21600) * 21600
        for L in LEADS:
            li, ahead = list(s['leads']).index(L), -(-L // 60)
            mem = np.full((len(AGES) + 1, len(FEATS), n_st), np.nan, np.float32)
            for a_i, age in enumerate(AGES):
                v = rr.member(t - age * 3600, age + ahead)
                if v is not None:
                    mem[a_i] = v
            v = rr.member(syn, (t - syn) // 3600 + ahead)
            if v is not None:
                mem[SYN] = v
            idx = np.array([key[(t, L, st)] for st in range(n_st)])
            out['t'].append(np.full(n_st, t, np.int64))
            out['L'].append(np.full(n_st, L, np.int16))
            out['station'].append(np.arange(n_st, dtype=np.int16))
            out['obs'].append(s['o_pt'][k][li].astype(np.float32))
            out['knmi'].append(s['f_pt'][k][li].astype(np.float32))
            out['p01'].append(z['p0_1'][idx])
            out['p10'].append(z['p1_0'][idx])
            out['syn_age'].append(np.full(n_st, (t - syn) // 3600, np.int16))
            out['mem'].append(mem.transpose(2, 0, 1))
            out['x_h'].append(z['X'][idx][:, [names.index(n) for n in X_H]])
    if not out['t']:
        return None
    os.makedirs(os.path.dirname(target), exist_ok=True)
    np.savez_compressed(target + '.part.npz', **{k: np.concatenate(v) for k, v in out.items()})
    os.replace(target + '.part.npz', target)
    return target


def load_runs() -> dict:
    kinds = {r['dag']: r['soort'] for r in sample_days()}
    parts, day, kind = {}, [], []
    for d in sorted(kinds):
        if not os.path.exists(runs_file(d)):
            continue
        with np.load(runs_file(d)) as z:
            for k in z.files:
                parts.setdefault(k, []).append(z[k])
            day += [d] * len(z['t'])
            kind += [kinds[d]] * len(z['t'])
    a = {k: np.concatenate(v) for k, v in parts.items()}
    a['dag'], a['soort'] = np.array(day), np.array(kind)
    return a


def bias1(score: np.ndarray, ob: np.ndarray) -> np.ndarray:
    """Ja/nee uit een getal, met de grens zo dat er evenveel ja's zijn als gemeten (als dat kan: bij veel nullen niet)."""
    n = int(ob.sum())
    if n == 0 or n >= len(score):
        return score > 0
    cut = np.partition(score, len(score) - n)[len(score) - n]
    return score >= cut if cut > score.min() else score > cut      # veel gelijke laagste waarden (droog): die tellen niet als nat


def day_counts(a: dict, m: np.ndarray, fc: np.ndarray, ob: np.ndarray) -> np.ndarray:
    import nowcast_netwerk as nn
    days = np.unique(a['dag'])
    return nn.per_day(days, a['dag'][m], fc, ob, np.ones(len(fc)))


def line(name: str, c: np.ndarray, ref: np.ndarray | None = None) -> str:
    import nowcast_netwerk as nn
    h, mi, fa = c.sum(0)
    text = f'    {name:44s} CSI {h / max(h + mi + fa, 1e-9):.3f}  verwacht/gemeten {(h + fa) / max(h + mi, 1e-9):.2f}'
    if ref is not None:
        text += '   verschil {:+.3f} [{:+.3f} {:+.3f}]'.format(*nn.boot(c, ref))
    return text


def stack(a: dict, m: np.ndarray, thr: float, sets: dict[str, np.ndarray], cache: str, seeds: int = 3) -> dict[str, np.ndarray]:
    """Een klein model bovenop de kans van ons model: leert op 9 tienden van de dagen, voorspelt het andere tiende.
    Per variant de uitkomst buiten de eigen leerdagen, gemiddeld over `seeds` indelingen. Wat al is uitgerekend voor
    dezelfde rijen en kolommen komt uit `cache` (een bestand in de datamap)."""
    import hashlib
    import lightgbm as lgb
    import nowcast_netwerk as nn
    y = (a['obs'][m] >= thr).astype(int)
    days = np.unique(a['dag'][m])
    d_ix = np.searchsorted(days, a['dag'][m])
    path = os.path.join(data_root(), 'stapel', cache + '.npz')
    done = dict(np.load(path)) if os.path.exists(path) else {}
    out = {}
    for name, X in sets.items():
        key = hashlib.sha256(np.ascontiguousarray(X).tobytes() + y.tobytes() + str(seeds).encode()).hexdigest()[:24]
        if key not in done:
            p = np.zeros(len(y), np.float32)
            for seed in range(seeds):
                fold = np.random.default_rng(100 + seed).permutation(len(days)) % 10
                for k in range(10):
                    te = fold[d_ix] == k
                    model = lgb.LGBMClassifier(n_estimators=200, learning_rate=0.07, num_leaves=15, min_child_samples=200, subsample=0.8,
                                               subsample_freq=1, colsample_bytree=0.8, reg_lambda=5.0, random_state=seed, n_jobs=4, verbose=-1)
                    model.fit(X[~te], y[~te])
                    p[te] += nn.logit(model.predict_proba(X[te])[:, 1]) / seeds
            done[key] = p
            os.makedirs(os.path.dirname(path), exist_ok=True)
            np.savez_compressed(path + '.part.npz', **done)
            os.replace(path + '.part.npz', path)
        out[name] = done[key]
    return out


def member_cols(a: dict, m: np.ndarray, members: list[int]) -> np.ndarray:
    """De kenmerken van een rij runs, en hoe ze samen uitvallen (gemiddelde, hoogste, laagste, hoeveel er nat zijn)."""
    mem = a['mem'][m][:, members]                          # (rij, run, kenmerk)
    cols = [mem.reshape(len(mem), -1)]
    if len(members) > 1:
        with np.errstate(invalid='ignore'), __import__('warnings').catch_warnings():
            __import__('warnings').simplefilter('ignore')
            for f in ('gem10', 'nat30'):
                v = mem[:, :, FEATS.index(f)]
                cols.append(np.stack([np.nanmean(v, 1), np.nanmax(v, 1), np.nanmin(v, 1)], 1))
            cols.append(np.nansum(mem[:, :, 0] >= 0.1, 1, keepdims=True).astype(np.float32))
    return np.concatenate(cols, 1)


def runs_report() -> None:
    import nowcast_netwerk as nn
    a = load_runs()
    ok = np.isfinite(a['obs']) & np.isfinite(a['knmi']) & np.isfinite(a['p01']) & np.isfinite(a['x_h'][:, 0])
    n_days = len(np.unique(a['dag'][ok]))
    out = [f'HARMONIE-runs van verschillende leeftijd op de open dagen van 2026: {n_days} dagen, '
           f'{len(np.unique(a["t"][ok]))} uitgiften, 52 stations, 60 tot 120 minuten vooruit ({int(ok.sum())} rijen).',
           'CSI = raak / (raak + gemist + vals alarm). Bij HARMONIE alleen en bij de stapelmodellen is de grens zo gekozen dat er',
           'evenveel "nat" wordt verwacht als gemeten (verwacht/gemeten 1,00), anders is vergelijken oneerlijk. Interval 90 %,',
           'bootstrap over dagen. Leeftijd = uren tussen het begin van de run en het moment van de verwachting.', '']
    # controle: de run van 3 uur oud is de run waarmee het model rekende
    d = np.abs(a['mem'][ok][:, 2, 0] - a['x_h'][ok][:, 1])
    out += [f'Controle: het punt uit de run van 3 uur oud is gelijk aan het kenmerk h_regen van het model in '
            f'{100 * float(np.nanmean(d < 1e-3)):.1f} % van de rijen (grootste verschil {float(np.nanmax(d)):.3f} mm).', '']
    for thr in THRESHOLDS:
        ob_all = a['obs'] >= thr
        p = a['p01'] if thr == 0.1 else a['p10']
        out.append(f'=== regen vanaf {thr} mm/u ===')
        # A. HARMONIE alleen, naar leeftijd van de run
        for title, leads, ages in (('A1. alle minuten (60-120), runs van 2, 3 en 4 uur oud', LEADS, [2, 3, 4]),
                                   ('A2. 75-120 minuten, runs van 1 tot 4 uur oud', LEADS[1:], [1, 2, 3, 4]),
                                   ('A3. 60 minuten, runs van 2 tot 5 uur oud', LEADS[:1], [2, 3, 4, 5])):
            m = ok & np.isin(a['L'], leads) & np.isfinite(a['mem'][:, [g - 1 for g in ages], 0]).all(1)
            ob = ob_all[m]
            out.append(f'  {title}: {int(m.sum())} rijen, {100 * ob.mean():.1f} % nat')
            out.append(line('ons model (beslisbomen)', day_counts(a, m, bias1(p[m], ob), ob)))
            out.append(line('KNMI-nowcast (eigen grens)', day_counts(a, m, a['knmi'][m] >= thr, ob)))
            for f in FEATS:
                cs = {g: day_counts(a, m, bias1(a['mem'][m][:, g - 1, FEATS.index(f)], ob), ob) for g in ages}
                for g in ages:
                    out.append(line(f'HARMONIE {f}, run {g} uur oud', cs[g], cs[3] if g != 3 else None))
        # A4. zoals bij het leren: de nieuwste run van 00/06/12/18, 3 tot 8 uur oud
        out.append('  A4. de run zoals bij het leren (00/06/12/18 UTC, 3 tot 8 uur oud) tegen de run van 3 uur oud, zelfde rijen')
        for label, lo, hi in (('leerrun 4-5 uur oud', 4, 5), ('leerrun 6-8 uur oud', 6, 8), ('leerrun 3-8 uur oud (alle)', 3, 8)):
            m = ok & np.isfinite(a['mem'][:, [2, SYN], 0]).all(1) & (a['syn_age'] >= lo) & (a['syn_age'] <= hi)
            ob = ob_all[m]
            for f in ('gem10', 'nat30'):
                fresh = day_counts(a, m, bias1(a['mem'][m][:, 2, FEATS.index(f)], ob), ob)
                old = day_counts(a, m, bias1(a['mem'][m][:, SYN, FEATS.index(f)], ob), ob)
                out.append(line(f'{label}, {f}: vers', fresh))
                out.append(line(f'{label}, {f}: leerrun', old, fresh))
        # A5. meerdere runs gemiddeld: maken runs verschillende fouten?
        m = ok & np.isfinite(a['mem'][:, [1, 2, 3, SYN], 0]).all(1)
        ob = ob_all[m]
        out.append(f'  A5. het gemiddelde van meerdere runs tegen alleen de run van 3 uur oud ({int(m.sum())} rijen)')
        with np.errstate(invalid='ignore'), __import__('warnings').catch_warnings():
            __import__('warnings').simplefilter('ignore')
            for f in ('gem10', 'gem30', 'nat30'):
                j = FEATS.index(f)
                one = day_counts(a, m, bias1(a['mem'][m][:, 2, j], ob), ob)
                out.append(line(f'{f}: run van 3 uur oud', one))
                for label, members in (('runs van 3 en 4 uur oud', [2, 3]), ('runs van 3 en 4 uur oud en de leerrun', [2, 3, SYN]),
                                       ('runs van 2, 3 en 4 uur oud', [1, 2, 3]), ('alle runs van 1 tot 5 uur oud die er zijn', [0, 1, 2, 3, 4])):
                    out.append(line(f'{f}: {label}', day_counts(a, m, bias1(np.nanmean(a['mem'][m][:, members, j], 1), ob), ob), one))
        # C. stapelen: wat voegen runs toe bovenop de kans van het model?
        base = np.stack([nn.logit(a['p01'][m]), nn.logit(a['p10'][m]), a['L'][m].astype(np.float32)], 1)
        sets = {'S0 alleen ons model': base,
                'S1 + de run van 3 uur oud (die het model al heeft)': np.concatenate([base, member_cols(a, m, [2])], 1),
                'S2 + runs van 3 en 4 uur oud en de leerrun': np.concatenate([base, member_cols(a, m, [2, 3, SYN])], 1),
                'S3 + ook de run van 2 uur oud (als die er was)': np.concatenate([base, member_cols(a, m, [1, 2, 3, SYN])], 1),
                'S4 alleen de run van 2 uur oud erbij': np.concatenate([base, member_cols(a, m, [1])], 1)}
        got = stack(a, m, thr, sets, f'runs_{thr}')
        out.append(f'  C. een klein model bovenop de kans van ons model ({int(m.sum())} rijen, {100 * ob.mean():.1f} % nat; leren op 9/10 van de dagen)')
        out.append(line('ons model zoals het is', day_counts(a, m, bias1(p[m], ob), ob)))
        cs = {n: day_counts(a, m, bias1(v, ob), ob) for n, v in got.items()}
        for n in sets:
            out.append(line(n, cs[n], cs['S0 alleen ons model'] if not n.startswith('S0') else None))
        for kind in ('buiig', 'aaneengesloten'):
            sel = a['soort'][m] == kind
            out.append(f'     dagen "{kind}" ({int(sel.sum())} rijen), zelfde grens als hierboven:')
            fcs = {n: bias1(v, ob) for n, v in got.items()}
            sub = {n: nn.per_day(np.unique(a['dag']), a['dag'][m][sel], fcs[n][sel], ob[sel], np.ones(int(sel.sum()))) for n in sets}
            for n in sets:
                out.append('  ' + line(n, sub[n], sub['S0 alleen ons model'] if not n.startswith('S0') else None))
        out.append('')
    text = '\n'.join(out)
    print(text, flush=True)
    path = os.path.join(HERE, '..', '..', 'verificatie', 'nowcast', 'modellen-runs.txt')
    with open(path, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(text + '\n')


def runs(workers: int) -> None:
    import concurrent.futures as cf
    days = [r['dag'] for r in sample_days()]
    todo_days = [d for d in days if not os.path.exists(runs_file(d))]
    say(f'{len(days)} open dagen, {len(todo_days)} nog uit te rekenen')
    if todo_days:
        with cf.ProcessPoolExecutor(workers) as ex:
            for i, got in enumerate(ex.map(runs_day, todo_days)):
                if i % 20 == 19:
                    say(f'{i + 1} van {len(todo_days)} dagen')
    runs_report()


# ---------------------------------------------------------------- stap 2: de andere modellen (Open-Meteo)
def load_openmeteo() -> dict:
    """{tijd van de run: {'uur', 'cape': (model, station, uur), 'kw': (model, station, kwartier)}}; NaN waar niets is."""
    st = stations()
    pos = {sid: i for i, sid in enumerate(st['id'])}
    num = lambda v: [np.nan if q is None else q for q in v]  # noqa: E731
    out: dict = {}
    for g in range(GROUPS):
        folder = os.path.join(data_root(), 'openmeteo', f'groep{g}')
        for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            if not name.endswith('.json.gz'):
                continue
            with gzip.open(os.path.join(folder, name), 'rt', encoding='utf-8') as fh:
                b = json.load(fh)
            run_t = int(dt.datetime.fromisoformat(b['run']).timestamp())
            e = out.setdefault(run_t, {'uur': np.full((len(MODELS), len(pos), HOURS), np.nan, np.float32),
                                       'cape': np.full((len(MODELS), len(pos), HOURS), np.nan, np.float32),
                                       'kw': np.full((len(MODELS), len(pos), 4 * HOURS), np.nan, np.float32)})
            for sid, x in zip(b['stations'], b['antwoord']):
                for mi, model in enumerate(MODELS):
                    e['uur'][mi, pos[sid]] = num(x['hourly']['precipitation_' + model])
                    e['cape'][mi, pos[sid]] = num(x['hourly']['cape_' + model])
                    e['kw'][mi, pos[sid]] = num(x['minutely_15']['precipitation_' + model])
    return out


def om_features(a: dict, om: dict, min_age: tuple[int, ...]) -> dict:
    """Per rij en per model wat de runs van Open-Meteo zeggen, uit de nieuwste run die minstens `min_age` uur oud is (per
    model een eigen getal; slot 0) en de run daarvoor (slot 1, drie uur ouder): de regen in het doeluur (mm), en uit
    slot 0 ook de regen in het kwartier van het doel, het natste kwartier binnen een half uur ervoor of erna (mm/u) en
    de CAPE."""
    n, nm = len(a['t']), len(MODELS)
    f = {'uur': np.full((n, nm, 2), np.nan, np.float32), 'kw': np.full((n, nm), np.nan, np.float32),
         'kwmax': np.full((n, nm), np.nan, np.float32), 'cape': np.full((n, nm), np.nan, np.float32), 'leeftijd': np.full((n, nm), np.nan, np.float32)}
    keys = a['t'] * 1000 + a['L']
    idx = np.argsort(keys, kind='stable')
    for rows in np.split(idx, np.flatnonzero(np.diff(keys[idx])) + 1):
        t, L, st = int(a['t'][rows[0]]), int(a['L'][rows[0]]), a['station'][rows]
        target, hour_end = t + L * 60, t + (-(-L // 60)) * 3600
        for mi in range(nm):
            newest = ((t - min_age[mi] * 3600) // 10800) * 10800
            f['leeftijd'][rows, mi] = (t - newest) / 3600
            for slot in range(2):
                e = om.get(newest - slot * 10800)
                h = (hour_end - (newest - slot * 10800)) // 3600
                if e is None or h >= HOURS:
                    continue
                f['uur'][rows, mi, slot] = e['uur'][mi, st, h]
                if slot == 0:
                    q = (target - newest) // 900
                    f['kw'][rows, mi] = e['kw'][mi, st, q] * 4
                    with np.errstate(invalid='ignore'), __import__('warnings').catch_warnings():
                        __import__('warnings').simplefilter('ignore')
                        f['kwmax'][rows, mi] = np.nanmax(e['kw'][mi, st, max(q - 2, 1):q + 3], axis=1) * 4
                    f['cape'][rows, mi] = e['cape'][mi, st, h]
    return f


def meet(show: bool = True) -> None:
    import nowcast_netwerk as nn
    a = load_runs()
    recent = a['dag'] >= API_FIRST
    a = {k: v[recent] for k, v in a.items()}
    om = load_openmeteo()
    names = [SHORT[m] for m in MODELS]
    out = ['HARMONIE, ICON-D2 en AROME naast elkaar op de open dagen sinds 2 april 2026, 60 tot 120 minuten vooruit. De runs komen van',
           'Open-Meteo: een run per drie uur, alleen de waarde op het roosterpunt bij het station (geen omgeving). CSI met de grens zo dat',
           'er evenveel "nat" wordt verwacht als gemeten, behalve bij de KNMI-nowcast. Interval 90 %, bootstrap over dagen.', '']
    # hoe oud de nieuwste run van elk model minstens is (HARMONIE, ICON-D2, AROME). Een run per drie uur, dus de nieuwste
    # is die leeftijd tot twee uur ouder. Live: HARMONIE is er na 2,5 uur (gemeten); ICON-D2 naar het schijnt na ruim een
    # uur en AROME na ongeveer vier uur (alleen uit tweede hand, niet nagemeten).
    for title, min_age in (('elk model minstens 3 uur oud (gelijke kansen)', (3, 3, 3)),
                           ('zoals het live zou zijn: HARMONIE 3, ICON-D2 2, AROME 4 uur', (3, 2, 4))):
        f = om_features(a, om, min_age)
        ok = (np.isfinite(a['obs']) & np.isfinite(a['knmi']) & np.isfinite(a['p01']) & np.isfinite(a['x_h'][:, 0])
              & np.isfinite(f['uur']).all((1, 2)) & np.isfinite(a['mem'][:, [2, 3, SYN], 0]).all(1))
        if not ok.any():
            continue
        m = ok
        out.append(f'##### {title}: {len(np.unique(a["dag"][m]))} dagen, {len(np.unique(a["station"][m]))} stations, {int(m.sum())} rijen')
        # controle: HARMONIE via Open-Meteo tegen ons eigen archief, waar het dezelfde run is (leeftijd 3 uur)
        same = m & (f['leeftijd'][:, 0] == 3)
        if same.any():
            d = np.abs(f['uur'][same, 0, 0] - a['mem'][same, 2, 0])
            out.append(f'Controle: waar Open-Meteo en ons archief dezelfde HARMONIE-run hebben ({int(same.sum())} rijen) is het verschil op het punt '
                       f'gemiddeld {float(d.mean()):.3f} mm, binnen 0,1 mm in {100 * float((d <= 0.1).mean()):.0f} %.')
        for thr in THRESHOLDS:
            ob = a['obs'][m] >= thr
            p = (a['p01'] if thr == 0.1 else a['p10'])[m]
            out.append(f'=== regen vanaf {thr} mm/u ({100 * ob.mean():.1f} % nat) ===')
            out.append('  B1. elk model alleen')
            ours = bias1(p, ob)
            c_ours = day_counts(a, m, ours, ob)
            out.append(line('ons model (beslisbomen)', c_ours))
            out.append(line('KNMI-nowcast (eigen grens)', day_counts(a, m, a['knmi'][m] >= thr, ob)))
            for label, col in (('HARMONIE eigen archief, punt, run 3 uur oud', a['mem'][m][:, 2, 0]),
                               ('HARMONIE eigen archief, binnen 10 km', a['mem'][m][:, 2, 1]),
                               ('HARMONIE eigen archief, nat deel 30 km', a['mem'][m][:, 2, 3])):
                out.append(line(label, day_counts(a, m, bias1(col, ob), ob)))
            single = {}
            for mi, nm in enumerate(names):
                single[nm] = bias1(f['uur'][m][:, mi, 0], ob)
                out.append(line(f'{nm}: punt, nieuwste run', day_counts(a, m, single[nm], ob)))
                out.append(line(f'{nm}: punt, nieuwste en vorige run samen', day_counts(a, m, bias1(f['uur'][m][:, mi].mean(1), ob), ob)))
                out.append(line(f'{nm}: natste kwartier binnen een half uur', day_counts(a, m, bias1(f['kwmax'][m][:, mi], ob), ob)))
            both = f['uur'][m]
            out.append(line('de drie modellen samen (gemiddelde, 2 runs elk)', day_counts(a, m, bias1(both.mean((1, 2)), ob), ob)))
            out.append('  B2. per soort dag (CSI; grens per soort opnieuw gekozen)')
            for kind in ('buiig', 'aaneengesloten'):
                sel = a['soort'][m] == kind
                if not sel.any():
                    continue
                days = np.unique(a['dag'])
                cnt = lambda fc: nn.per_day(days, a['dag'][m][sel], fc, ob[sel], np.ones(int(sel.sum())))  # noqa: E731
                parts = [f'ons model {nn.csi(cnt(bias1(p[sel], ob[sel])).sum(0)):.3f}']
                parts += [f'{nm} {nn.csi(cnt(bias1(f["uur"][m][sel][:, mi].mean(1), ob[sel])).sum(0)):.3f}' for mi, nm in enumerate(names)]
                parts.append(f'drie samen {nn.csi(cnt(bias1(both[sel].mean((1, 2)), ob[sel])).sum(0)):.3f}')
                out.append(f'    {kind:15s} ({int(sel.sum())} rijen, {100 * ob[sel].mean():.1f} % nat): ' + ', '.join(parts))
            out.append('  B3. wat ons model mist: hoe vaak zegt een ander model dan wel "nat", en wat kost dat aan vals alarm')
            miss, dry = ob & ~ours, ~ob & ~ours
            for nm in names:
                out.append(f'    {nm:9s}: ziet {100 * single[nm][miss].mean():.0f} % van onze {int(miss.sum())} missers, '
                           f'en zegt "nat" op {100 * single[nm][dry].mean():.1f} % van de {int(dry.sum())} droge rijen die wij ook droog hadden')
            two = sum(single[nm].astype(int) for nm in names) >= 2
            out.append(f'    minstens twee van de drie: {100 * two[miss].mean():.0f} % van de missers, {100 * two[dry].mean():.1f} % van de droge rijen')
            # B4. stapelen bovenop ons model
            base = np.stack([nn.logit(a['p01'][m]), nn.logit(a['p10'][m]), a['L'][m].astype(np.float32)], 1)
            block = lambda mi, cape=True: np.concatenate(  # noqa: E731
                [f['uur'][m][:, mi], f['kw'][m][:, [mi]], f['kwmax'][m][:, [mi]]] + ([f['cape'][m][:, [mi]]] if cape else []), 1)
            agree = np.stack([both.mean((1, 2)), both[:, :, 0].max(1), both[:, :, 0].min(1), (both[:, :, 0] >= 0.1).sum(1)], 1)
            own = member_cols(a, m, [2, 3, SYN])
            sets = {'S0 alleen ons model': base,
                    'T1 + HARMONIE (Open-Meteo, punt)': np.concatenate([base, block(0, False)], 1),
                    'T2 + ICON-D2': np.concatenate([base, block(1)], 1),
                    'T3 + AROME': np.concatenate([base, block(2)], 1),
                    'T4 + ICON-D2 en AROME': np.concatenate([base, block(1), block(2)], 1),
                    'T5 + alle drie, met hoe eens ze het zijn': np.concatenate([base, block(0, False), block(1), block(2), agree], 1),
                    'S2 + HARMONIE eigen archief (3 runs, met omgeving)': np.concatenate([base, own], 1),
                    'T6 + S2 + ICON-D2 en AROME': np.concatenate([base, own, block(1), block(2), agree], 1)}
            got = stack(a, m, thr, sets, f'andere_{thr}_{"".join(map(str, min_age))}')
            out.append('  B4. een klein model bovenop de kans van ons model (leren op 9/10 van de dagen)')
            out.append(line('ons model zoals het is', c_ours))
            cs = {n: day_counts(a, m, bias1(v, ob), ob) for n, v in got.items()}
            for n in sets:
                out.append(line(n, cs[n], cs['S0 alleen ons model'] if not n.startswith('S0') else None))
            out.append(line('T6 tegen S2 (wat de andere modellen bovenop HARMONIE doen)', cs['T6 + S2 + ICON-D2 en AROME'],
                            cs['S2 + HARMONIE eigen archief (3 runs, met omgeving)']))
            for kind in ('buiig', 'aaneengesloten'):
                sel = a['soort'][m] == kind
                if not sel.any():
                    continue
                out.append(f'     dagen "{kind}" ({int(sel.sum())} rijen), zelfde grens:')
                sub = {n: nn.per_day(np.unique(a['dag']), a['dag'][m][sel], bias1(got[n], ob)[sel], ob[sel], np.ones(int(sel.sum()))) for n in sets}
                for n in sets:
                    out.append('  ' + line(n, sub[n], sub['S0 alleen ons model'] if not n.startswith('S0') else None))
        out.append('')
    text = '\n'.join(out)
    if show:
        print(text, flush=True)
    path = os.path.join(HERE, '..', '..', 'verificatie', 'nowcast', 'modellen-andere.txt')
    with open(path, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(text + '\n')


def main() -> None:
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='wat', required=True)
    o = sub.add_parser('ophalen')
    o.add_argument('--minuten', type=float, help='een stukje van hoogstens zoveel minuten, zonder te wachten op een grens')
    sub.add_parser('stand')
    sub.add_parser('meet')
    r = sub.add_parser('runs')
    r.add_argument('--workers', type=int, default=4)
    args = ap.parse_args()
    if args.wat == 'runs':
        runs(args.workers)
    elif args.wat == 'ophalen':
        ophalen(args.minuten)
    else:
        {'stand': stand, 'meet': meet}[args.wat]()


if __name__ == '__main__':
    main()
