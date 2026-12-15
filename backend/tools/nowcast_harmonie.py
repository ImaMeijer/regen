"""Haal uit de HARMONIE-archieven van het KNMI alleen de uren die het onderzoek nodig heeft, en bewaar ze compact.

Fase A van het plan voor een eigen model (15 december 2026): trainen op radar en HARMONIE van oktober 2020 tot en met
september 2023, kiezen en toetsen op 2026. Twee reeksen:

- herberekening  `harmonie_arome_cy43_p1_reforecast`: 1 oktober 2020 tot en met 30 september 2023, runs om 00, 06, 12
                 en 18 UTC, een zip van ±650 MB met 61 uren. We nemen uur 1 tot en met 11: een run is er ±2,5 uur na
                 zijn tijd en de volgende komt 6 uur later, dus een verwachting gebruikt een run van 2,5 tot 8,5 uur oud
                 en kijkt 2 uur vooruit.
- p1             `harmonie_arome_cy43_p1`: de runs van elk uur, een tar van ±950 MB, alleen voor de dagen van kiezen en
                 toetsen uit de steekproef. Per radardag de runs van 05 UTC tot en met 03 UTC de dag erna met uur 2 tot
                 en met 6 (zoals het in de app zou gaan: de run van 3 uur terug), en de runs van 00, 06, 12 en 18 UTC met
                 uur 1 tot en met 11 (zoals bij het trainen).

Een uur is één GRIB-bestand van 10 tot 15 MB in de zip of tar. Die halen we er los uit met Range-verzoeken, zodat een
run 50 tot 160 MB kost in plaats van 650 tot 950. Per run blijft één bestand over:
<data>/onderzoek/archief/harmonie/<reeks>/<JJJJMM>/<JJJJMMDDUU>.npz met de 43 velden die beide reeksen gemeen hebben
(zie FIELDS), op de uitsnede rond Nederland met ±150 km marge (BOX), als hele getallen in een vaste stap per veld en
per rij als verschil met de buur (dat perst beter). Neerslag, wolken en de wind, temperatuur en het dauwpunt aan de
grond staan op het rooster van het model (±2 km, FULL); de andere velden als gemiddelde van 2 x 2 punten (±4 km).
Gemeten op een run van juni 2021: alles op 2 km was 20 MB per run, waarvan 95 % die andere velden; het model heeft
op die schaal geen echte details. `lees` geeft alles terug als gewone getallen, elk op zijn eigen rooster.

    python nowcast_harmonie.py alles --dagen steekproef.csv   # eerst de herberekening, dan p1 (voor de server)
    python nowcast_harmonie.py herberekening [--van 202010] [--tot 202309] [--max 4]
    python nowcast_harmonie.py p1 --dagen steekproef.csv [--max 4]
    python nowcast_harmonie.py lees <bestand.npz>

Wat gedaan is staat in gedaan.txt (ook als de bestanden zelf al naar de laptop zijn gehaald); een maand die af is
krijgt <JJJJMM>.klaar met de namen en groottes. De sleutel is die van de server: hoogstens één verzoek aan de API per
8 seconden (de Range-verzoeken gaan naar het downloadadres en tellen niet). Met --max-uit en --min-vrij wacht het als
de map te vol raakt of de schijf te leeg. Met --bewaak <adres> vraagt het voor elke run dat adres op (op de server:
/health van de app) en wacht het vijf minuten als er binnen 5 seconden geen antwoord komt: de app gaat voor."""
from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if os.path.isdir(os.path.join(HERE, '..', 'regen_backend')):
    sys.path.insert(0, os.path.join(HERE, '..'))
from regen_backend.config import settings  # noqa: E402
from regen_backend.grib1 import messages  # noqa: E402
from regen_backend.harmonie import crop_for  # noqa: E402
from regen_backend.knmi import USER_AGENT, KnmiError, OpenDataClient  # noqa: E402

UTC = dt.timezone.utc
VERSION = 1
BOX = (49.4, 54.9, 1.15, 9.45)   # lat min, lat max, lon min, lon max: Nederland met ±150 km eromheen
REFORECAST = ('harmonie_arome_cy43_p1_reforecast', '1.0', 'HA43_P1_{:%Y%m%d%H}.zip')
P1 = ('harmonie_arome_cy43_p1', '1.0', 'HARM43_V1_P1_{:%Y%m%d%H}.tar')
FIRST, LAST = dt.date(2020, 10, 1), dt.date(2023, 9, 30)
SYNOPTIC = (0, 6, 12, 18)
STEPS_LONG, STEPS_SHORT = list(range(1, 12)), list(range(2, 7))


def _levels(name, param, levels, tri, o, q, dtype):
    return [(f'{name}_{lv}m', (param, 105, lv, tri), o, q, dtype) for lv in levels]


# naam, GRIB1-sleutel (parameter, niveausoort, niveau, tijdsoort) in tabel 253, nulpunt, stap, soort getal.
# Sommen (tijdsoort 4) lopen vanaf het begin van de run; "nu" (tijdsoort 0) is de waarde op het uur zelf.
FIELDS = [
    ('neerslag_som', (61, 105, 0, 4), 0, 0.01, 'u2'),            # kg/m2 = mm
    ('regen_som', (181, 105, 0, 4), 0, 0.01, 'u2'),
    ('sneeuw_som', (184, 105, 0, 4), 0, 0.01, 'u2'),
    ('korrelhagel_som', (201, 105, 0, 4), 0, 0.01, 'u2'),
    ('regen_nu', (181, 105, 0, 0), 0, 1e-6, 'u2'),               # kg/m2/s; 1e-6 = 0,0036 mm/u
    ('sneeuw_nu', (184, 105, 0, 0), 0, 1e-6, 'u2'),
    ('korrelhagel_nu', (201, 105, 0, 0), 0, 1e-6, 'u2'),
    ('korrelhagel_kolom', (201, 200, 0, 0), 0, 0.001, 'u2'),     # kg/m2 in de hele luchtkolom
    ('bewolking', (71, 105, 0, 0), 0, 0.005, 'u1'),              # 0..1
    ('bewolking_laag', (73, 105, 0, 0), 0, 0.005, 'u1'),
    ('bewolking_midden', (74, 105, 0, 0), 0, 0.005, 'u1'),
    ('bewolking_hoog', (75, 105, 0, 0), 0, 0.005, 'u1'),
    ('wolkenbasis', (186, 200, 0, 0), 0, 10, 'u2'),              # m
    ('menglaag', (67, 105, 0, 0), 0, 5, 'u2'),                   # m
    *_levels('temperatuur', 11, (0, 2, 50, 100, 200, 300), 0, 273.15, 0.05, 'i2'),   # K
    ('dauwpunt_2m', (17, 105, 2, 0), 273.15, 0.05, 'i2'),
    ('vocht_2m', (52, 105, 2, 0), 0, 0.005, 'u1'),               # 0..1
    *_levels('wind_u', 33, (10, 50, 100, 200, 300), 0, 0, 0.05, 'i2'),               # m/s
    *_levels('wind_v', 34, (10, 50, 100, 200, 300), 0, 0, 0.05, 'i2'),
    ('windstoot_u_10m', (162, 105, 10, 2), 0, 0.05, 'i2'),
    ('windstoot_v_10m', (163, 105, 10, 2), 0, 0.05, 'i2'),
    ('druk_zee', (1, 103, 0, 0), 100000, 10, 'i2'),              # Pa
    ('druk_grond', (1, 105, 0, 0), 100000, 10, 'i2'),
    ('zon_netto_som', (111, 105, 0, 4), 0, 2000, 'i2'),          # J/m2
    ('warmtestraling_netto_som', (112, 105, 0, 4), 0, 2000, 'i2'),
    ('zon_som', (117, 105, 0, 4), 0, 2000, 'i2'),
    ('warmte_som', (122, 105, 0, 4), 0, 2000, 'i2'),
    ('verdamping_som', (132, 105, 0, 4), 0, 2000, 'i2'),
    ('zicht', (20, 105, 0, 0), 0, 10, 'u2'),                     # m
    ('sneeuwdek', (65, 105, 0, 0), 0, 0.1, 'u2'),                # kg/m2
]
# deze velden op het rooster van het model; de rest als gemiddelde van 2 x 2 punten
FULL = {'neerslag_som', 'regen_som', 'sneeuw_som', 'korrelhagel_som', 'regen_nu', 'sneeuw_nu', 'korrelhagel_nu',
        'korrelhagel_kolom', 'bewolking', 'bewolking_laag', 'bewolking_midden', 'bewolking_hoog', 'wolkenbasis',
        'temperatuur_2m', 'dauwpunt_2m', 'wind_u_10m', 'wind_v_10m', 'hoogte', 'land'}
STATIC = [('hoogte', (6, 105, 0, 0), 0, 1, 'i2'),               # geopotentiaal, m2/s2 (gedeeld door 9,81 = m)
          ('land', (81, 105, 0, 0), 0, 0.005, 'u1')]
BY_KEY = {f[1]: f for f in FIELDS + STATIC}


def log(*a) -> None:
    print(dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S'), *a, flush=True)


# ---------------------------------------------------------------- hele getallen in en uit
def encode(values: np.ndarray, o: float, q: float, dtype: str) -> np.ndarray:
    """Getallen -> hele getallen in stappen van q vanaf o; geen waarde wordt het hoogste (zonder teken) of laagste."""
    info = np.iinfo(dtype)
    miss, lo, hi = (info.max, info.min, info.max - 1) if info.min == 0 else (info.min, info.min + 1, info.max)
    with np.errstate(invalid='ignore'):
        n = np.clip(np.rint((values.astype(np.float64) - o) / q), lo, hi)
    return np.where(np.isfinite(values), n, miss).astype(dtype)


def decode(n: np.ndarray, o: float, q: float) -> np.ndarray:
    info = np.iinfo(n.dtype)
    miss = info.max if info.min == 0 else info.min
    return np.where(n == miss, np.nan, n.astype(np.float64) * q + o).astype(np.float32)


def block2(v: np.ndarray) -> np.ndarray:
    """Gemiddelde van 2 x 2 punten; een oneven laatste rij of kolom valt af."""
    ny, nx = v.shape[0] // 2 * 2, v.shape[1] // 2 * 2
    b = v[:ny, :nx].reshape(ny // 2, 2, nx // 2, 2)
    if np.isfinite(b).all():
        return b.mean(axis=(1, 3))
    with np.errstate(invalid='ignore'), __import__('warnings').catch_warnings():
        __import__('warnings').simplefilter('ignore')
        return np.nanmean(b, axis=(1, 3))


def delta(a: np.ndarray) -> np.ndarray:
    """Per rij het verschil met de buur links (hele getallen lopen rond, dus terugrekenen is exact)."""
    d = a.copy()
    d[..., 1:] = a[..., 1:] - a[..., :-1]
    return d


def undelta(d: np.ndarray) -> np.ndarray:
    return np.cumsum(d, axis=-1, dtype=d.dtype)


def lees(path: str) -> tuple[dict, dict]:
    """(meta, {naam: getallen (uur, rij, kolom), NaN waar geen waarde})."""
    with np.load(path) as z:
        meta = json.loads(str(z['meta']))
        table = {f[0]: f for f in meta['velden']}
        out = {name: decode(undelta(z[name]), table[name][2], table[name][3]) for name in table if name in z}
        out.update({f[0]: decode(z[f[0]], f[2], f[3]) for f in meta.get('vast', []) if f[0] in z})   # niet als verschil
        return meta, out


# ---------------------------------------------------------------- het KNMI: sleutel met tussenpozen, delen van bestanden
class Api(OpenDataClient):
    """Hoogstens één verzoek met de sleutel per `gap` seconden: de server en de laptop delen 1.000 per uur."""

    def __init__(self, api_key: str, gap: float = 8.0, **kw):
        super().__init__(api_key, **kw)
        self.gap, self._last = gap, 0.0

    def _get(self, url: str, auth: bool = True) -> bytes:
        if auth:
            wait = self._last + self.gap - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
        return super()._get(url, auth)

    def url_of(self, dataset: str, version: str, name: str) -> str | None:
        """Het tijdelijke downloadadres; None als het KNMI het bestand niet heeft. Na een weigering (429) of een
        storing (5xx, verbinding weg) steeds langer wachten, tot zes keer."""
        wait = 30.0
        for attempt in range(6):
            try:
                meta = json.loads(self._get(f'{self._files_url(dataset, version)}/{urllib.parse.quote(name)}/url'))
                return meta.get('temporaryDownloadUrl')
            except KnmiError as e:
                if e.code == 404:
                    return None
                if attempt == 5 or not (e.code == 429 or (e.code or 0) >= 500):
                    raise
            except (OSError, urllib.error.URLError):
                if attempt == 5:
                    raise
            log(f'  {name}: API antwoordt niet goed, opnieuw over {wait:.0f} s')
            time.sleep(wait)
            wait *= 2
        return None


class Remote:
    """Een bestand bij het KNMI waar we stukken uit lezen (HTTP Range)."""

    def __init__(self, url: str):
        self.url, self.requests, self.bytes = url, 0, 0
        self.size = None
        self.part(0, 0)

    def part(self, a: int, b: int) -> bytes:
        """De bytes a tot en met b; bij een storing tot vijf keer opnieuw."""
        wait = 5.0
        for attempt in range(5):
            try:
                req = urllib.request.Request(self.url, headers={'User-Agent': USER_AGENT, 'Range': f'bytes={a}-{b}'})
                with urllib.request.urlopen(req, timeout=180) as r:
                    data = r.read()
                    if self.size is None:
                        self.size = int(r.headers['Content-Range'].split('/')[1])
                self.requests += 1
                self.bytes += len(data)
                return data
            except urllib.error.HTTPError as e:
                if e.code in (403, 404, 416) or attempt == 4:
                    raise
            except (OSError, urllib.error.URLError, zlib.error):
                if attempt == 4:
                    raise
            time.sleep(wait)
            wait *= 3
        raise OSError('niet gelezen')


class _Seekable(io.RawIOBase):
    """Genoeg bestand voor zipfile om de inhoudsopgave te lezen."""

    def __init__(self, remote: Remote):
        self.r, self.pos = remote, 0

    def seekable(self): return True
    def readable(self): return True
    def tell(self): return self.pos

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.r.size + off
        return self.pos

    def readinto(self, b):
        if self.pos >= self.r.size:
            return 0
        data = self.r.part(self.pos, min(self.r.size, self.pos + len(b)) - 1)
        b[:len(data)] = data
        self.pos += len(data)
        return len(data)


def step_of(name: str) -> int | None:
    """Het uur van HA43_N20_202106300000_00300_GB (3), of None."""
    parts = name.rsplit('_', 2)
    return int(parts[1][:3]) if len(parts) == 3 and parts[2] == 'GB' and parts[1].isdigit() and len(parts[1]) == 5 else None


def zip_steps(remote: Remote, steps: list[int]):
    """(uur, GRIB-bytes) voor elk gevraagd uur uit een zip: de inhoudsopgave, dan per uur één verzoek."""
    z = zipfile.ZipFile(io.BufferedReader(_Seekable(remote), buffer_size=1 << 16))
    infos = {step_of(i.filename): i for i in z.infolist()}
    for s in steps:
        i = infos.get(s)
        if i is None:
            continue
        raw = remote.part(i.header_offset, i.header_offset + 30 + 600 + i.compress_size - 1)
        if raw[:4] != b'PK\x03\x04':
            raise ValueError(f'{i.filename}: geen kop van een zipbestand')
        start = 30 + int.from_bytes(raw[26:28], 'little') + int.from_bytes(raw[28:30], 'little')
        body = raw[start:start + i.compress_size]
        if i.compress_type == zipfile.ZIP_DEFLATED:
            body = zlib.decompressobj(-15).decompress(body)
        elif i.compress_type != zipfile.ZIP_STORED:
            raise ValueError(f'{i.filename}: onbekende persmethode {i.compress_type}')
        if len(body) != i.file_size:
            raise ValueError(f'{i.filename}: {len(body)} bytes, verwacht {i.file_size}')
        yield s, body


def tar_steps(remote: Remote, steps: list[int]):
    """(uur, GRIB-bytes) voor elk gevraagd uur uit een tar: van kop naar kop lopen (met wat vooruit lezen, want voor elke
    kop staat een extra kop van pax) tot alle uren gevonden zijn."""
    want, pos = set(steps), 0
    cache_at, cache = -1, b''

    def head(p: int) -> bytes:
        nonlocal cache_at, cache
        if not (cache_at <= p and p + 512 <= cache_at + len(cache)):
            cache_at, cache = p, remote.part(p, min(remote.size, p + 2048) - 1)
        return cache[p - cache_at:p - cache_at + 512]

    while want and pos + 512 <= remote.size:
        h = head(pos)
        if len(h) < 512 or not h[:100].strip(b'\0'):
            break
        name = h[:100].split(b'\0')[0].decode(errors='replace')
        size = int(h[124:136].split(b'\0')[0].strip() or b'0', 8)
        data_at = pos + 512
        pos = data_at + (size + 511) // 512 * 512
        if h[156:157] not in (b'0', b'\0'):
            continue
        s = step_of(name)
        if s in want:
            want.discard(s)
            yield s, remote.part(data_at, data_at + size - 1)


# ---------------------------------------------------------------- één run
def read_run(parts, run: dt.datetime, steps: list[int]):
    """{naam: hele getallen (uur, rij, kolom)}, de uren die er waren, de uitsnede, en de vaste velden van het eerste uur."""
    out, crop, got, static = {}, None, [], {}
    for s, data in parts:
        fields = {}
        for m in messages(data):
            f = BY_KEY.get(m.key)
            if f is None:
                continue
            if crop is None:
                crop = crop_for(m.grid, BOX)
            v = m.values()[crop.j0:crop.j1, crop.i0:crop.i1]
            if f[0] not in FULL:
                v = block2(v)
            (static if f in STATIC else fields)[f[0]] = encode(v, f[2], f[3], f[4])
        missing = [f[0] for f in FIELDS if f[0] not in fields]
        if missing:
            raise ValueError(f'{run:%Y%m%d%H} uur {s}: velden ontbreken: {missing[:5]}')
        for name, a in fields.items():
            out.setdefault(name, []).append(a)
        got.append(s)
    if not got:
        raise ValueError(f'{run:%Y%m%d%H}: geen enkel gevraagd uur gevonden')
    order = np.argsort(got)
    return {k: np.stack([v[i] for i in order]) for k, v in out.items()}, [got[i] for i in order], crop, static


def out_root() -> str:
    return os.path.join(settings().data_dir, 'onderzoek', 'archief', 'harmonie')


def run_path(series: str, run: dt.datetime) -> str:
    return os.path.join(out_root(), series, f'{run:%Y%m}', f'{run:%Y%m%d%H}.npz')


def fetch_run(api: Api, series: str, run: dt.datetime, steps: list[int]) -> str:
    """'ok', 'ontbreekt' (het KNMI heeft de run niet) of een fout (exception)."""
    dataset, version, pattern = REFORECAST if series == 'herberekening' else P1
    name = pattern.format(run)
    t0 = time.time()
    url = api.url_of(dataset, version, name)
    if not url:
        return 'ontbreekt'
    remote = Remote(url)
    parts = zip_steps(remote, steps) if name.endswith('.zip') else tar_steps(remote, steps)
    arrays, got, crop, static = read_run(parts, run, steps)
    meta = {'versie': VERSION, 'reeks': series, 'run': run.isoformat(), 'uren': got, 'bestand': name,
            'velden': [list(f) for f in FIELDS], 'vast': [list(f) for f in STATIC if f[0] in static],
            'uitsnede': crop.to_json(), 'box': BOX, 'vol': sorted(FULL),
            'uitleg': 'velden in "vol" op de uitsnede (rij j = lat0 + j*dlat, kolom i = lon0 + i*dlon); de andere als '
                      'gemiddelde van 2 x 2 punten: rij j op lat0 + (2j + 0,5)*dlat, kolom i op lon0 + (2i + 0,5)*dlon'}
    path = run_path(series, run)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    np.savez_compressed(path + '.part.npz', meta=json.dumps(meta), **{k: delta(v) for k, v in arrays.items()},
                        **{k: v for k, v in static.items()})
    os.replace(path + '.part.npz', path)
    log(f'  {series} {run:%Y%m%d%H}: {len(got)} uren, {remote.bytes / 1e6:.0f} MB gelezen in {remote.requests} verzoeken, '
        f'{os.path.getsize(path) / 1e6:.1f} MB bewaard, {time.time() - t0:.0f} s')
    return 'ok'


# ---------------------------------------------------------------- welke runs
def reforecast_runs(first: dt.date = FIRST, last: dt.date = LAST) -> list[tuple[dt.datetime, list[int]]]:
    out, d = [], first
    while d <= last:
        out += [(dt.datetime(d.year, d.month, d.day, h, tzinfo=UTC), STEPS_LONG) for h in SYNOPTIC]
        d += dt.timedelta(days=1)
    return out


def p1_runs(days: list[dt.date]) -> list[tuple[dt.datetime, list[int]]]:
    """Per radardag (08 UTC tot 08 UTC): de run van 00 UTC en de runs van 05 UTC tot en met 03 UTC de dag erna."""
    want: dict[dt.datetime, list[int]] = {}
    for d in sorted(days):
        start = dt.datetime(d.year, d.month, d.day, tzinfo=UTC)
        for run in [start] + [start + dt.timedelta(hours=h) for h in range(5, 28)]:
            steps = STEPS_LONG if run.hour in SYNOPTIC else STEPS_SHORT
            if len(steps) > len(want.get(run, [])):
                want[run] = steps
    return sorted(want.items())


def sample_days(csv_path: str) -> list[dt.date]:
    """De dagen van kiezen en toetsen uit de steekproef: daar is HARMONIE van elk uur voor (vanaf 8 januari 2026)."""
    with open(csv_path, encoding='utf-8') as fh:
        head = fh.readline().strip().split(',')
        rows = [dict(zip(head, line.strip().split(','))) for line in fh if line.strip()]
    return [dt.date.fromisoformat(r['dag']) for r in rows if r['deel'] in ('kiezen', 'keuze', 'toets')]


# ---------------------------------------------------------------- de lus
def dir_size(path: str) -> int:
    total = 0
    for root, _, files in os.walk(path):
        total += sum(os.path.getsize(os.path.join(root, f)) for f in files if f.endswith('.npz'))
    return total


def wait_for_room(max_out_gb: float | None, min_free_gb: float | None) -> None:
    """Wacht (kijkt elke 10 minuten) zolang de map te vol is of de schijf te leeg; zo loopt de server nooit vol als de
    laptop een tijd niets komt halen."""
    told = False
    while True:
        out_gb = dir_size(out_root()) / 1e9
        free_gb = shutil.disk_usage(out_root()).free / 1e9
        if (max_out_gb is None or out_gb < max_out_gb) and (min_free_gb is None or free_gb > min_free_gb):
            if told:
                log(f'weer ruimte ({out_gb:.1f} GB in de map, {free_gb:.0f} GB vrij): verder')
            return
        if not told:
            log(f'wacht op ruimte: {out_gb:.1f} GB in de map, {free_gb:.0f} GB vrij op de schijf')
            told = True
        time.sleep(600)


def wait_for_app(url: str | None) -> None:
    """De app gaat voor: zolang `url` niet binnen 5 seconden antwoordt (welk antwoord ook), wachten we."""
    told = False
    while url:
        t = time.monotonic()
        try:
            urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': USER_AGENT}), timeout=5).close()
            ok = True
        except urllib.error.HTTPError:
            ok = True       # een antwoord, ook 503, is een antwoord
        except (OSError, urllib.error.URLError):
            ok = False
        if ok and time.monotonic() - t < 5:
            if told:
                log('de app antwoordt weer vlot: verder')
            return
        if not told:
            log(f'de app antwoordt niet binnen 5 s ({url}): wacht, en kijk elke 5 minuten opnieuw')
            told = True
        time.sleep(300)


def month_done(series: str, month: str, runs, done: dict) -> None:
    """Schrijf <JJJJMM>.klaar (naam en grootte per bestand) als alle runs van die maand gedaan zijn."""
    mine = [r for r, _ in runs if f'{r:%Y%m}' == month]
    if not mine or any(f'{series} {r:%Y%m%d%H}' not in done for r in mine):
        return
    folder = os.path.join(out_root(), series, month)
    marker = os.path.join(out_root(), series, month + '.klaar')
    if os.path.exists(marker) or os.path.exists(marker[:-6] + '.opgehaald') or not os.path.isdir(folder):
        return
    files = sorted(f for f in os.listdir(folder) if f.endswith('.npz') and '.part' not in f)
    with open(marker + '.part', 'w', encoding='utf-8') as fh:
        fh.write(''.join(f'{f} {os.path.getsize(os.path.join(folder, f))}\n' for f in files))
    os.replace(marker + '.part', marker)
    log(f'{series} {month}: af, {len(files)} bestanden, {sum(os.path.getsize(os.path.join(folder, f)) for f in files) / 1e9:.2f} GB')


def work(series: str, runs, api: Api, a) -> int:
    os.makedirs(out_root(), exist_ok=True)
    done_path = os.path.join(out_root(), 'gedaan.txt')
    done: dict[str, str] = {}
    if os.path.exists(done_path):
        with open(done_path, encoding='utf-8') as fh:
            for line in fh:
                p = line.split()
                if len(p) == 3:
                    done[f'{p[0]} {p[1]}'] = p[2]
    fails_path = os.path.join(out_root(), 'mislukt.json')
    fails: dict[str, int] = json.load(open(fails_path, encoding='utf-8')) if os.path.exists(fails_path) else {}
    new_fails = 0
    todo = [(r, s) for r, s in runs if f'{series} {r:%Y%m%d%H}' not in done]
    if a.eerst:   # deze maanden eerst (bijvoorbeeld een zomer, om alvast mee te bouwen)
        first = set(a.eerst.split(','))
        todo.sort(key=lambda x: (f'{x[0]:%Y%m}' not in first, x[0]))
    log(f'{series}: {len(runs) - len(todo)} van {len(runs)} runs gedaan, {len(todo)} te gaan')
    for month in sorted({f'{r:%Y%m}' for r, _ in runs}):
        month_done(series, month, runs, done)
    n = failed_in_row = 0
    for run, steps in todo:
        if a.max and n >= a.max:
            break
        wait_for_room(a.max_uit, a.min_vrij)
        wait_for_app(a.bewaak)
        key = f'{series} {run:%Y%m%d%H}'
        try:
            status = fetch_run(api, series, run, steps)
        except Exception as e:  # noqa: BLE001 - een run mag de rest niet stoppen
            fails[key] = fails.get(key, 0) + 1
            new_fails += 1
            failed_in_row += 1
            log(f'  {key} mislukt ({fails[key]}e keer): {e!r}')
            with open(fails_path, 'w', encoding='utf-8') as fh:
                json.dump(fails, fh)
            if failed_in_row >= 5:
                log('vijf runs op rij mislukt: stop, de volgende start probeert het opnieuw')
                return 1
            if fails[key] < 3:      # na drie keer geven we de run op, zodat de maand af kan
                time.sleep(60)
                continue
            status = 'mislukt'
        else:
            failed_in_row = 0
        if status == 'ontbreekt':
            log(f'  {key}: staat niet bij het KNMI')
        done[key] = status
        with open(done_path, 'a', encoding='utf-8') as fh:
            fh.write(f'{key} {status}\n')
        n += 1
        month_done(series, f'{run:%Y%m}', runs, done)
        time.sleep(a.rem)
    left = sum(1 for r, _ in runs if f'{series} {r:%Y%m%d%H}' not in done)
    log(f'{series}: klaar voor nu, {n} runs gedaan, nog {left} te gaan' + (f' ({new_fails} keer mislukt)' if new_fails else ''))
    return 1 if left and not (a.max and n >= a.max) else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('wat', choices=['alles', 'herberekening', 'p1', 'lees'])
    ap.add_argument('bestand', nargs='?')
    ap.add_argument('--dagen', help='p1: de steekproef (csv met kolommen dag en deel)')
    ap.add_argument('--van', default=f'{FIRST:%Y%m}', help='herberekening: eerste maand (JJJJMM)')
    ap.add_argument('--tot', default=f'{LAST:%Y%m}', help='herberekening: laatste maand (JJJJMM)')
    ap.add_argument('--eerst', help='deze maanden eerst, bijvoorbeeld 202106,202107')
    ap.add_argument('--max', type=int, help='hoogstens zoveel runs (een proef)')
    ap.add_argument('--rem', type=float, default=2.0, help='seconden rust tussen twee runs')
    ap.add_argument('--max-uit', type=float, help='wacht als de map groter is dan zoveel GB')
    ap.add_argument('--min-vrij', type=float, help='wacht als de schijf minder dan zoveel GB vrij heeft')
    ap.add_argument('--bewaak', help='wacht zolang dit adres niet binnen 5 s antwoordt (op de server: /health van de app)')
    a = ap.parse_args()
    if a.wat == 'lees':
        meta, fields = lees(a.bestand)
        print(json.dumps({k: v for k, v in meta.items() if k != 'velden'}, ensure_ascii=False))
        for name, v in fields.items():
            print(f'  {name:26} {v.shape}  min {np.nanmin(v):12.5g}  max {np.nanmax(v):12.5g}  zonder waarde {int(np.isnan(v).sum())}')
        return 0
    api = Api(settings().api_key, timeout=60)
    code = 0
    if a.wat in ('alles', 'herberekening'):
        first = dt.date(int(a.van[:4]), int(a.van[4:]), 1)
        y, m = int(a.tot[:4]), int(a.tot[4:])
        last = min(LAST, dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1))
        code |= work('herberekening', reforecast_runs(max(FIRST, first), last), api, a)
    if a.wat in ('alles', 'p1'):
        if not a.dagen:
            sys.exit('p1 heeft --dagen nodig')
        code |= work('p1', p1_runs(sample_days(a.dagen)), api, a)
    return code


if __name__ == '__main__':
    sys.exit(main())
