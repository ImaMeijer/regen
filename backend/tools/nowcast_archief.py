"""Het archief voor het eigen model (fase A, 15 december 2026): de radar van elke dag compact op de laptop, en de
HARMONIE-uren die de server ophaalt (tools/nowcast_harmonie.py) hierheen halen.

    python -I backend/tools/nowcast_archief.py ophalen            # de geplande taak: HARMONIE binnenhalen, dan radar
    python -I backend/tools/nowcast_archief.py radar 20210704     # losse radardagen (een proef)
    python -I backend/tools/nowcast_archief.py hoogte 20210601-20210731   # de hoogte van de buien voor die dagen
    python -I backend/tools/nowcast_archief.py stand              # wat er is

Radar. Per radardag (08:05 UTC tot 08:00 UTC de dag erna, het dagbestand `nl_rdr_data_rtcor_5m_tar`: 10 tot 47 MB tot
en met januari 2023, daarna 240 tot 280 MB)
één bestand <data>/onderzoek/archief/radar/<JJJJ>/<JJJJMMDD>.npz:
- r:    uint16 (beeld, rij, kolom): de som per 5 minuten in honderdsten van een mm, precies zoals het KNMI hem geeft
        (geen afronding), 65535 = geen meting. Het hele radarrooster (765 x 700 cellen van 1 km), want de regen die over
        twee uur boven Nederland is, hangt nu nog boven zee, België of Duitsland.
- t:    het einde van elk beeld, seconden sinds 1970 (UTC), oplopend: de tijd uit de bestandsnaam, altijd op 5 minuten.
- t0, t1: begin en einde zoals ze in het bestand zelf staan. In de oude jaren ligt t1 bij ongeveer een derde van de
        beelden tot ruim 5 minuten na t (het beeld kwam later af); sorteren op t1 zet beelden dan soms in de verkeerde
        volgorde. Versie 1 van dit archief deed dat; die dagen worden opnieuw gehaald.
- p:    per beeld het nummer van het product in meta['producten'] (bijvoorbeeld RAD_NL25_COR_H1.5_CM of ..._NA).
- meta: JSON als tekst: versie, dag, bestand, rooster (projectie en plaats), aantal beelden, laat (beelden met t1 meer
        dan een minuut na t), zonder_ijking (overgeslagen beelden zonder ijkgegevens), producten.
Een natte dag is 6 tot 17 MB (gemeten), een droge veel minder. De bestanden van het KNMI veranderden van vorm
(nagekeken op vijf dagen van 2021 tot 2026):
- tot en met 31 januari 2023 staat "geen meting" op 0: droog en geen meting zijn daar niet te onderscheiden, en 0 is
  hier dus altijd droog; alleen 65535 (buiten het bereik van de radars) is "geen meting". Daarna is het 65534 en 65535.
- de ijkformule staat met of zonder spaties ('GEO = 0.010000 * PV + 0.000000'); de grootheid heet PRECIP_[MM] of
  ACCUMULATION_[MM]; de projectie staat in km (+a=6378.14) of in meter met +units=km.
- het rooster is steeds hetzelfde op ±20 m na (rij-offset 3649,98 of 3650,0). Een beeld dat meer afwijkt komt in meta
  (afwijkend_rooster) en in het logboek.

Volgorde: eerst juni en juli 2021 (om mee te beginnen bouwen), dan de trainingsjaren (oktober 2020 tot en met
september 2023), dan 2026, dan oktober 2023 tot en met 2025. Met --alles ook december 2018 tot september 2020. Als de
radar rond is, haalt dezelfde taak de hoogte van de buien op voor de trainingsjaren en 2026 (±9 MB per dag).

HARMONIE. De server zet per afgeronde maand <reeks>/<JJJJMM>.klaar neer (naam en grootte per bestand). `ophalen` haalt
zo'n maand met scp, legt de groottes ernaast, en ruimt hem dan pas op de server op (de server heeft 50 GB vrij). Die
dienst op de server is op 17 december 2026 opgeruimd; sindsdien vraagt de taak de server niets meer (SERVER_PULL).

De nieuwe dagen (sinds 20 december 2026). Voor elke dag vanaf 12 december 2026 (meet_nowcast.new_days: de dagen voor de
tweede toets en voor een later model) haalt de taak, na de radar en de hoogte, ook HARMONIE p1 rechtstreeks bij het KNMI
op: per radardag 24 runs, dezelfde als voor de dagen van de steekproef, ±6 MB per run bewaard. Het KNMI heeft p1 terug
tot 7 januari 2026; of het daar ouder dan een jaar weggooit, is niet bekend. Daarom halen we het op terwijl het er is.
Daarna de uurgegevens van alle stations (daggegevens.knmi.nl, alle grootheden, per maand in stations/<JJJJMM>.json.gz,
zoals de kenmerken ze lezen): een maand die nog niet rond is wordt hoogstens eens per twaalf uur opnieuw gehaald.

De andere weermodellen (sinds 27 december 2026, akkoord van Ima). Na het archief doet dezelfde taak een stukje van
hoogstens 20 minuten van het ophalen bij Open-Meteo (tools/nowcast_modellen.py: ICON-D2 en AROME naast HARMONIE, voor de
open dagen van 2026). Reden: dat ophalen duurt dagen door de daglimiet van de dienst, en als los proces stopte het bij
een herstart van de laptop. Het heeft een eigen slot en een eigen logboek (<data>/onderzoek/modellen/ophalen.log), en
als alles binnen is doet het niets meer.

Loopt als geplande taak "Regen - archief ophalen", elk half uur, alleen aan de stroom. Zonder internet of op een bundel
wacht het (zoals meet_nowcast.py); het logboek is <data>/onderzoek/archief/archief.log."""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time

import h5py
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))
import meet_nowcast as mn  # noqa: E402
import nowcast_harmonie as nh  # noqa: E402
from regen_backend.config import settings  # noqa: E402
from regen_backend.radar import _num, _text, parse_knmi_time  # noqa: E402

UTC = dt.timezone.utc
VERSION = 2          # 2: de tijd van een beeld uit de bestandsnaam (zie read_tar); dagen van versie 1 worden opnieuw gehaald
NAME_TIME = re.compile(r'(\d{12})\.h5$')
TAR = ('nl_rdr_data_rtcor_5m_tar', '1.0', 'RAD25_OPER_R___TARRRT__L2__')
MISSING = 65535
SHAPE = (765, 700)
REMOTE = '/var/lib/regen/onderzoek/archief/harmonie'
SERVER_FILE = os.path.join(HERE, '..', 'deploy', 'server.local')   # gebruiker@adres, niet in git
SSH_KEY = os.path.join(os.path.expanduser('~'), '.ssh', 'regen_server')
SERVER_PULL = False  # de dienst op de server is op 17 december 2026 opgeruimd; weer True als hij terugkomt


def root() -> str:
    return os.path.join(settings().data_dir, 'onderzoek', 'archief')


def stamp() -> str:
    return dt.datetime.now().strftime('%Y-%m-%d %H:%M')


# ---------------------------------------------------------------- welke dagen, in welke volgorde
def ranges(everything: bool, today: dt.date) -> list[tuple[dt.date, dt.date]]:
    out = [(dt.date(2021, 6, 1), dt.date(2021, 7, 31)),
           (dt.date(2020, 10, 1), dt.date(2023, 9, 30)),
           (dt.date(2026, 1, 1), today - dt.timedelta(days=2)),   # het dagbestand komt de dag erna rond 10 UTC
           (dt.date(2023, 10, 1), dt.date(2025, 12, 31))]
    if everything:
        out.append((dt.date(2018, 12, 23), dt.date(2020, 9, 30)))
    return out


def wanted_days(everything: bool, today: dt.date | None = None) -> list[dt.date]:
    seen, out = set(), []
    for a, b in ranges(everything, today or dt.date.today()):
        d = a
        while d <= b:
            if d not in seen:
                seen.add(d)
                out.append(d)
            d += dt.timedelta(days=1)
    return out


def day_path(day: dt.date) -> str:
    return os.path.join(root(), 'radar', f'{day:%Y}', f'{day:%Y%m%d}.npz')


# ---------------------------------------------------------------- een radardag lezen en bewaren
def counts(img) -> tuple[np.ndarray, str]:
    """Een beeld als honderdsten van een mm per 5 minuten (uint16, 65535 = geen meting), en de ijkformule zoals ze er
    stond. De formule is altijd som = 0,01 * getal; staat er iets anders, dan rekenen we om en ronden we af."""
    unit = _text(img.attrs['image_geo_parameter'])
    if unit not in mn.UNITS:
        raise ValueError(f'onverwachte grootheid {unit}')
    cal = img['calibration']
    formula = _text(cal.attrs['calibration_formulas'])
    gain, offset = (float(x) for x in formula.replace(' ', '').split('=')[1].replace('*PV', '').split('+'))
    # tot en met januari 2023 is "geen meting" 0: dat is hier droog (zie boven); alleen de andere codes zijn geen meting
    bad = [b for b in (int(_num(cal.attrs['calibration_missing_data'])), int(_num(cal.attrs['calibration_out_of_image']))) if b != 0]
    raw = img['image_data'][:]
    if abs(gain - 0.01) < 1e-9 and offset == 0:
        out = raw.astype(np.uint16) if raw.max() < MISSING or MISSING in bad else np.minimum(raw, MISSING - 1).astype(np.uint16)
    else:
        out = np.clip(np.rint((raw.astype(np.float64) * gain + offset) * 100), 0, MISSING - 1).astype(np.uint16)
    out[np.isin(raw, bad)] = MISSING
    return out, formula


def grid_dict(g) -> dict:
    # a (km), e, mc en tc leggen de projectie vast (geo.PolarStereographic); de tekst van het KNMI staat ernaast in meta
    return {'a': g.proj.a, 'e': g.proj.e, 'mc': g.proj.mc, 'tc': g.proj.tc, 'lon_0': g.proj.lon_0, 'col_offset': g.col_offset,
            'row_offset': g.row_offset, 'px': g.px, 'py': g.py, 'ncols': g.ncols, 'nrows': g.nrows}


# het rooster waar alles op hoort te staan (het bestand van 13 december 2026), en hoeveel een dag mag afwijken
GRID = {'a': 6378.137, 'e': 0.0818197909921, 'lon_0': 0.0, 'col_offset': 0.0, 'row_offset': 3650.0, 'px': 1.0, 'py': -1.0,
        'ncols': 700, 'nrows': 765}
TOLERANCE = {'a': 0.01, 'e': 2e-5, 'lon_0': 1e-9, 'col_offset': 0.05, 'row_offset': 0.05, 'px': 1e-4, 'py': 1e-4, 'ncols': 0, 'nrows': 0}


def same_grid(g: dict, ref: dict = GRID) -> bool:
    return all(abs(g[k] - ref[k]) <= TOLERANCE[k] for k in TOLERANCE)


def read_tar(tar_path: str) -> tuple[np.ndarray, dict[str, np.ndarray], dict]:
    """(r, tijden en product per beeld, meta-delen) van een dagbestand. De tijd van een beeld is die uit de bestandsnaam
    (het einde van de 5 minuten). De eindtijd in het bestand zelf loopt in de oude jaren bij een derde van de beelden
    tot ruim 5 minuten achter (15 november 2020: het beeld van 12:50 eindigt om 12:55:23, na dat van 12:55); die tijd
    als sleutel geeft scheve tijden en soms de verkeerde volgorde."""
    images, grid, formula, odd, proj4, bare, products = {}, None, None, [], None, [], []
    with tarfile.open(tar_path) as tf:
        for ti in tf:
            if not ti.isfile() or not ti.name.endswith('.h5'):
                continue
            m = NAME_TIME.search(ti.name)
            if not m:
                raise ValueError(f'{ti.name}: geen tijd in de naam')
            nominal = int(dt.datetime.strptime(m.group(1), '%Y%m%d%H%M').replace(tzinfo=UTC).timestamp())
            with h5py.File(io.BytesIO(tf.extractfile(ti).read()), 'r') as f:
                if 'calibration' not in f['image1']:
                    # een noodproduct zonder ijkgegevens (15 november 2020, 14:45: RAD_NL25_PCP_H1.5_NA over 10 minuten);
                    # de eenheid staat er niet bij, dus niet gokken: het beeld ontbreekt in de dag
                    bare.append(ti.name)
                    continue
                g = grid_dict(mn.grid_of(f))
                proj4 = proj4 or _text(f['geographic']['map_projection'].attrs['projection_proj4_params'])
                start = parse_knmi_time(_text(f['overview'].attrs['product_datetime_start']))
                end = parse_knmi_time(_text(f['overview'].attrs['product_datetime_end']))
                product = _text(f['image1'].attrs['image_product_name']) if 'image_product_name' in f['image1'].attrs else ''
                r, formula = counts(f['image1'])
            if r.shape != SHAPE:
                raise ValueError(f'{ti.name}: rooster {r.shape}, verwacht {SHAPE}')
            if nominal in images:
                raise ValueError(f'{ti.name}: twee beelden voor dezelfde tijd')
            grid = grid or g
            if not same_grid(g):
                odd.append(ti.name)
            if product not in products:
                products.append(product)
            images[nominal] = (r, int(start.timestamp()), int(end.timestamp()), products.index(product))
    if not images:
        raise ValueError('geen beelden in het dagbestand')
    times = sorted(images)
    per = {'t': np.array(times, np.int64), 't0': np.array([images[t][1] for t in times], np.int64),
           't1': np.array([images[t][2] for t in times], np.int64), 'p': np.array([images[t][3] for t in times], np.uint8)}
    return np.stack([images[t][0] for t in times]), per, {'rooster': grid, 'projectie_knmi': proj4, 'ijkformule': formula,
                                                          'afwijkend_rooster': odd, 'zonder_ijking': bare, 'producten': products}


def save_day(day: dt.date, tar_path: str, name: str) -> str:
    r, per, extra = read_tar(tar_path)
    t = per['t']
    late = int((np.abs(per['t1'] - t) > 60).sum())
    start = int(dt.datetime(day.year, day.month, day.day, 8, tzinfo=UTC).timestamp())
    inside = int(((t > start) & (t <= start + 86400)).sum())
    meta = {'versie': VERSION, 'dag': day.isoformat(), 'bestand': name, 'beelden': int(len(t)), 'binnen_de_dag': inside, 'laat': late,
            'eenheid': 'honderdsten mm per 5 minuten; 65535 = geen meting', **extra}
    path = day_path(day)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    np.savez_compressed(path + '.part.npz', r=r, meta=json.dumps(meta), **per)
    os.replace(path + '.part.npz', path)
    wet = float((r[r != MISSING] >= 1).mean() * 100) if (r != MISSING).any() else 0.0
    notes = (f', {len(t)} beelden' if len(t) != 288 else '') + (f', {len(extra["afwijkend_rooster"])} met een ander rooster' if extra['afwijkend_rooster'] else '') \
        + (f', {len(extra["zonder_ijking"])} zonder ijking overgeslagen' if extra['zonder_ijking'] else '') + (f', {late} laat' if late else '')
    print(f'{stamp()} radar {day}: {os.path.getsize(tar_path) / 1e6:.0f} MB -> {os.path.getsize(path) / 1e6:.1f} MB, nat {wet:.1f} %{notes}', flush=True)
    return path


def load_day(path: str) -> tuple[np.ndarray, np.ndarray, dict]:
    """(mm per 5 minuten als float32 met NaN, eindtijden, meta) van een bewaarde dag."""
    with np.load(path) as z:
        r, t, meta = z['r'], z['t'], json.loads(str(z['meta']))
    return np.where(r == MISSING, np.nan, r.astype(np.float32) / 100), t, meta


def load_times(path: str) -> dict[str, np.ndarray]:
    """t (uit de naam), t0 en t1 (uit het bestand) en p (product) per beeld van een bewaarde dag."""
    with np.load(path) as z:
        return {k: z[k] for k in ('t', 't0', 't1', 'p')}


def day_done(day: dt.date) -> bool:
    """Is de dag er, in de huidige versie?"""
    path = day_path(day)
    if not os.path.exists(path):
        return False
    try:
        with np.load(path) as z:
            return json.loads(str(z['meta'])).get('versie', 0) >= VERSION
    except Exception:  # noqa: BLE001 - een kapot bestand is er niet
        return False


def names_for(client, days: list[dt.date]) -> dict[dt.date, str]:
    """De naam van het dagbestand per dag. Eén verzoek geeft 500 namen (ze staan op naam, dus op datum); wat gevonden
    is blijft in radar/namen.json staan."""
    cache_path = os.path.join(root(), 'radar', 'namen.json')
    os.makedirs(os.path.dirname(cache_path), exist_ok=True)
    cache = json.load(open(cache_path, encoding='utf-8')) if os.path.exists(cache_path) else {}
    missing = sorted(d for d in days if f'{d:%Y%m%d}' not in cache)
    while missing:
        first = missing[0]
        names = client.after(TAR[0], TAR[1], f'{TAR[2]}{first - dt.timedelta(days=1):%Y%m%d}T2', 500)
        got = {n[len(TAR[2]):len(TAR[2]) + 8]: n for n in names if n.startswith(TAR[2])}
        cache.update(got)
        cache.setdefault(f'{first:%Y%m%d}', '')          # niet in de lijst: het KNMI heeft de dag niet
        last = max(got) if got else f'{first:%Y%m%d}'
        for d in missing:
            if f'{d:%Y%m%d}' <= last:
                cache.setdefault(f'{d:%Y%m%d}', '')
        with open(cache_path, 'w', encoding='utf-8') as fh:
            json.dump(cache, fh)
        missing = [d for d in missing if f'{d:%Y%m%d}' not in cache]
    return {d: cache[f'{d:%Y%m%d}'] for d in days}


def fetch_day(client, day: dt.date, name: str, tmp: str) -> str:
    tar_path = mn.fetch(client, TAR[0], TAR[1], name, tmp)
    try:
        return save_day(day, tar_path, name)
    finally:
        if os.path.exists(tar_path):
            os.remove(tar_path)


# ---------------------------------------------------------------- de hoogte van de buien
# Dataset radar_tar_echotopheight_5min: per kalenderdag (00:00 tot 23:55 UTC) 288 beelden op hetzelfde rooster als de
# regen, met per cel de hoogte tot waar de radar nog neerslag ziet (de top van de 7 dBZ-echo, product ETH_Z7.0). Bewaard in
# tienden van een km (uint8: 0 = geen echo, 255 = buiten bereik), zodat een andere ijkformule in een ander jaar niets
# uitmaakt. De tijd van een beeld is die uit de bestandsnaam: het moment van de meting.
ETH = ('radar_tar_echotopheight_5min', '1.0', 'RAD25_OPER_R___TARETH__L2__')
ETH_VERSION = 1


def eth_path(day: dt.date) -> str:
    return os.path.join(root(), 'hoogte', f'{day:%Y}', f'{day:%Y%m%d}.npz')


def eth_done(day: dt.date) -> bool:
    return os.path.exists(eth_path(day))


def read_eth_tar(tar_path: str) -> tuple[np.ndarray, np.ndarray, dict]:
    images, formulas, odd = {}, set(), []
    with tarfile.open(tar_path) as tf:
        for ti in tf:
            if not ti.isfile() or not ti.name.endswith('.h5'):
                continue
            m = NAME_TIME.search(ti.name)
            if not m:
                raise ValueError(f'{ti.name}: geen tijd in de naam')
            nominal = int(dt.datetime.strptime(m.group(1), '%Y%m%d%H%M').replace(tzinfo=UTC).timestamp())
            with h5py.File(io.BytesIO(tf.extractfile(ti).read()), 'r') as f:
                img = f['image1']
                unit = _text(img.attrs['image_geo_parameter'])
                if unit != 'HEIGHT_[KM]':
                    raise ValueError(f'{ti.name}: onverwachte grootheid {unit}')
                cal = img['calibration']
                formula = _text(cal.attrs['calibration_formulas'])
                gain, offset = (float(x) for x in formula.replace(' ', '').split('=')[1].replace('*PV', '').replace('+-', '-').replace('-', '+-').lstrip('+').split('+'))
                none, outside = int(_num(cal.attrs['calibration_missing_data'])), int(_num(cal.attrs['calibration_out_of_image']))
                raw = img['image_data'][:]
                if not same_grid(grid_dict(mn.grid_of(f))):
                    odd.append(ti.name)
            if raw.shape != SHAPE:
                raise ValueError(f'{ti.name}: rooster {raw.shape}, verwacht {SHAPE}')
            km = raw.astype(np.float64) * gain + offset
            out = np.clip(np.rint(km * 10), 0, 254).astype(np.uint8)
            out[raw == none] = 0
            out[raw == outside] = 255
            images[nominal] = out
            formulas.add(formula)
    if not images:
        raise ValueError('geen beelden in het dagbestand')
    times = sorted(images)
    return np.stack([images[t] for t in times]), np.array(times, np.int64), {'ijkformules': sorted(formulas), 'afwijkend_rooster': odd}


def fetch_eth_day(client, day: dt.date, tmp: str) -> str:
    name = f'{ETH[2]}{day:%Y%m%d}T000000_{day + dt.timedelta(days=1):%Y%m%d}T000000_0001.tar'
    tar_path = mn.fetch(client, ETH[0], ETH[1], name, tmp)
    try:
        h, t, extra = read_eth_tar(tar_path)
        meta = {'versie': ETH_VERSION, 'dag': day.isoformat(), 'bestand': name, 'beelden': int(len(t)),
                'eenheid': 'tienden van een km; 0 = geen echo, 255 = buiten bereik', **extra}
        path = eth_path(day)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        np.savez_compressed(path + '.part.npz', h=h, t=t, meta=json.dumps(meta))
        os.replace(path + '.part.npz', path)
        valid = h != 255
        print(f'{stamp()} hoogte {day}: {os.path.getsize(tar_path) / 1e6:.0f} MB -> {os.path.getsize(path) / 1e6:.1f} MB, {len(t)} beelden, '
              f'echo in {100 * float((h[valid] > 0).mean()):.1f} %, hoogste {h[valid].max() / 10:.1f} km', flush=True)
        return path
    finally:
        if os.path.exists(tar_path):
            os.remove(tar_path)


# ---------------------------------------------------------------- HARMONIE van de server halen
def _run(cmd: list[str], timeout: int) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, encoding='utf-8', errors='replace',
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def server() -> str | None:
    if not os.path.exists(SERVER_FILE) or not os.path.exists(SSH_KEY):
        return None
    return open(SERVER_FILE, encoding='utf-8').read().strip() or None


def ssh(host: str, command: str, timeout: int = 60) -> str | None:
    """De uitvoer van een opdracht op de server, None als de server niet te bereiken is."""
    try:
        r = _run(['ssh', '-i', SSH_KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', host, command], timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def pull_harmonie() -> int:
    """Haal elke afgeronde maand van de server, leg de groottes naast <JJJJMM>.klaar en ruim hem dan daar op. Geeft het
    aantal maanden dat binnenkwam."""
    host = server()
    if not SERVER_PULL or not host or mn.metered() or not mn.reachable():
        return 0
    listing = ssh(host, f'cd {REMOTE} 2>/dev/null && for m in */*.klaar; do [ -f "$m" ] && echo "== $m" && cat "$m"; done; '
                        f'echo "== einde"; echo "stand $(systemctl show regen-onderzoek-harmonie -p ActiveState -p MemoryPeak --value | tr "\\n" " ")'
                        f' gedaan $(wc -l < {REMOTE}/gedaan.txt 2>/dev/null) map $(du -sm {REMOTE} 2>/dev/null | cut -f1) MB vrij $(df -m --output=avail {REMOTE} | tail -1 | tr -d " ") MB"')
    if listing is None:
        return 0
    months, cur = {}, None
    for line in listing.splitlines():
        if line.startswith('== '):
            cur = line[3:].strip()
            cur = None if cur == 'einde' else cur
            if cur:
                months[cur] = {}
        elif line.startswith('stand '):
            print(f'{stamp()} server: {line[6:]}', flush=True)
        elif cur and len(line.split()) == 2:
            months[cur][line.split()[0]] = int(line.split()[1])
    n = 0
    for marker, files in sorted(months.items()):
        series, month = marker.split('/')[0], marker.split('/')[1][:-6]
        target = os.path.join(root(), 'harmonie', series, month)
        tmp = target + '.binnen'
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        t0 = time.time()
        try:
            r = _run(['scp', '-q', '-r', '-i', SSH_KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15',
                      f'{host}:{REMOTE}/{series}/{month}', tmp], 4 * 3600)
        except (OSError, subprocess.TimeoutExpired) as e:
            print(f'{stamp()} harmonie {series} {month}: ophalen afgebroken ({e!r})', flush=True)
            shutil.rmtree(tmp, ignore_errors=True)
            break
        bad = [f for f, size in files.items() if not os.path.exists(os.path.join(tmp, f)) or os.path.getsize(os.path.join(tmp, f)) != size]
        if r.returncode != 0 or bad:
            print(f'{stamp()} harmonie {series} {month}: niet goed binnengekomen ({len(bad)} van {len(files)} bestanden wijken af); '
                  f'blijft op de server staan', flush=True)
            shutil.rmtree(tmp, ignore_errors=True)
            break
        os.makedirs(target, exist_ok=True)
        for f in files:
            os.replace(os.path.join(tmp, f), os.path.join(target, f))
        shutil.rmtree(tmp, ignore_errors=True)
        done = ssh(host, f'cd {REMOTE}/{series} && rm -rf -- "{month}" && mv -- "{month}.klaar" "{month}.opgehaald" && echo weg')
        size = sum(files.values()) / 1e9
        print(f'{stamp()} harmonie {series} {month}: {len(files)} runs, {size:.2f} GB binnen in {time.time() - t0:.0f} s'
              + ('' if done and 'weg' in done else '; OPRUIMEN OP DE SERVER MISLUKT, volgende keer opnieuw'), flush=True)
        n += 1
    return n


# ---------------------------------------------------------------- de geplande taak
def ophalen(everything: bool, max_days: int | None) -> None:
    os.makedirs(root(), exist_ok=True)
    log = open(os.path.join(root(), 'archief.log'), 'a', encoding='utf-8', buffering=1)
    sys.stdout = sys.stderr = log
    lock = open(os.path.join(root(), 'archief.lock'), 'w')
    try:
        import msvcrt
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except ImportError:
        import fcntl
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return                                   # er loopt er al een
    if os.name == 'nt':   # niet uit zichzelf gaan slapen zolang dit loopt; de klep dicht doen kan wel
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
    pull_harmonie()
    fails_path = os.path.join(root(), 'radar-mislukt.json')
    fails = json.load(open(fails_path, encoding='utf-8')) if os.path.exists(fails_path) else {}
    days = wanted_days(everything)
    todo = [d for d in days if not day_done(d) and fails.get(d.isoformat(), 0) < 3]
    if not todo:
        heights(days, fails_path)       # de radar is rond: dan de hoogte van de buien
        harmonie_new(fails_path)        # en HARMONIE voor de nieuwe dagen
        stations_new()                  # en de uurgegevens van de stations
        return
    tmp = os.path.join(settings().data_dir, 'onderzoek', 'kdp-archief')
    for leftover in glob.glob(os.path.join(tmp, '*'), include_hidden=True):
        os.remove(leftover)
    client = mn.PacedClient(settings().api_key, timeout=300)
    names = names_for(client, todo)
    todo = [d for d in todo if names.get(d)]
    print(f'{stamp()} start: {len(days) - len(todo)} van {len(days)} radardagen zijn er of bestaan niet, {len(todo)} te gaan', flush=True)
    done, failed_in_row, last_pull = 0, 0, time.monotonic()
    for day in todo:
        if max_days and done >= max_days:
            break
        try:
            fetch_day(client, day, names[day], tmp)
            done += 1
            failed_in_row = 0
            fails.pop(day.isoformat(), None)
        except Exception as e:  # noqa: BLE001 - een dag mag de rest niet stoppen
            print(f'{stamp()} radar {day} mislukt: {e!r}', flush=True)
            failed_in_row += 1
            fails[day.isoformat()] = fails.get(day.isoformat(), 0) + 1
        with open(fails_path, 'w', encoding='utf-8') as fh:
            json.dump(fails, fh)
        if failed_in_row >= 3:
            print(f'{stamp()} drie dagen op rij mislukt; stop voor nu', flush=True)
            break
        if time.monotonic() - last_pull > 1800:
            pull_harmonie()
            last_pull = time.monotonic()
    left = sum(1 for d in days if not day_done(d))
    print(f'{stamp()} klaar voor nu: {done} radardagen opgehaald, nog {left} te gaan', flush=True)


def heights(radar_days: list[dt.date], fails_path: str) -> None:
    """De hoogte van de buien voor de trainingsjaren en vanaf 2026, in dezelfde volgorde als de radar. Een radardag loopt
    van 08:05 tot 08:00 de dag erna, dus elke radardag vraagt twee kalenderdagen. Het bestand van een kalenderdag (tot
    24 UTC) komt pas in de loop van de dag erna: een dag die nog niet voorbij is vragen we niet, en een bestand dat er
    in de eerste week nog niet is (404) wacht zes uur ('wacht hoogte <dag>') en telt niet als mislukt. Tot 20 december
    2026 telde dat wel, en gaf de taak elke nacht na drie keer vragen de dag van gisteren op."""
    wanted, seen = [], set()
    for d in radar_days:
        if not (dt.date(2020, 10, 1) <= d <= dt.date(2023, 9, 30) or d.year >= 2026):
            continue
        for x in (d, d + dt.timedelta(days=1)):
            if x not in seen:
                seen.add(x)
                wanted.append(x)
    fails = json.load(open(fails_path, encoding='utf-8')) if os.path.exists(fails_path) else {}
    utc_today = dt.datetime.now(UTC).date()
    todo = [d for d in wanted if not eth_done(d) and fails.get('hoogte ' + d.isoformat(), 0) < 3 and d < utc_today
            and fails.get('wacht hoogte ' + d.isoformat(), 0) < time.time()]
    if not todo:
        return
    print(f'{stamp()} hoogte: {len(wanted) - len(todo)} van {len(wanted)} dagen zijn er of wachten, {len(todo)} te gaan', flush=True)
    client = mn.PacedClient(settings().api_key, timeout=300)
    tmp = os.path.join(settings().data_dir, 'onderzoek', 'kdp-hoogte')
    failed_in_row, last_pull = 0, time.monotonic()
    for day in todo:
        try:
            fetch_eth_day(client, day, tmp)
            failed_in_row = 0
            if fails.pop('wacht hoogte ' + day.isoformat(), None) is not None:
                with open(fails_path, 'w', encoding='utf-8') as fh:
                    json.dump(fails, fh)
        except Exception as e:  # noqa: BLE001 - een dag mag de rest niet stoppen
            if getattr(e, 'code', None) == 404 and (utc_today - day).days <= 7:
                print(f'{stamp()} hoogte {day}: het bestand is er nog niet; over zes uur opnieuw', flush=True)
                fails['wacht hoogte ' + day.isoformat()] = int(time.time()) + 6 * 3600
                with open(fails_path, 'w', encoding='utf-8') as fh:
                    json.dump(fails, fh)
                continue
            print(f'{stamp()} hoogte {day} mislukt: {e!r}', flush=True)
            failed_in_row += 1
            fails['hoogte ' + day.isoformat()] = fails.get('hoogte ' + day.isoformat(), 0) + 1
            with open(fails_path, 'w', encoding='utf-8') as fh:
                json.dump(fails, fh)
        if failed_in_row >= 3:
            print(f'{stamp()} drie dagen op rij mislukt; stop voor nu', flush=True)
            break
        if time.monotonic() - last_pull > 1800:
            pull_harmonie()
            last_pull = time.monotonic()


def harmonie_new(fails_path: str) -> None:
    """HARMONIE (p1) voor de nieuwe dagen, rechtstreeks van het KNMI naar harmonie/p1 op de laptop: per radardag de 24
    runs van nowcast_harmonie.p1_runs. Een run leest 50 tot 160 MB en bewaart ±6 MB. Op een bundel begint het niet aan
    een run; wat mislukt terwijl de verbinding weg is, telt niet als mislukt. Na 3 keer mislukken blijft een run weg."""
    fails = json.load(open(fails_path, encoding='utf-8')) if os.path.exists(fails_path) else {}
    runs = [(r, s) for r, s in nh.p1_runs(mn.new_days()) if not os.path.exists(nh.run_path('p1', r))]
    todo = [(r, s) for r, s in runs if fails.get(f'p1 {r:%Y%m%d%H}', 0) < 3]
    if not todo or mn.metered() or not mn.reachable():
        return
    print(f'{stamp()} harmonie p1 voor de nieuwe dagen: {len(todo)} runs te gaan', flush=True)
    api = nh.Api(settings().api_key, timeout=60)
    n = failed_in_row = 0
    for run, steps in todo:
        if mn.metered():
            print(f'{stamp()} harmonie p1: de verbinding is een bundel, later verder', flush=True)
            break
        key = f'p1 {run:%Y%m%d%H}'
        try:
            status = nh.fetch_run(api, 'p1', run, steps)
        except Exception as e:  # noqa: BLE001 - een run mag de rest niet stoppen
            if mn.metered() or not mn.reachable():
                print(f'{stamp()} harmonie {key}: de verbinding viel weg, later verder', flush=True)
                break
            status = repr(e)
        if status == 'ok':
            n += 1
            failed_in_row = 0
            if fails.pop(key, None) is None:
                time.sleep(2)
                continue
        else:
            failed_in_row += 1
            fails[key] = fails.get(key, 0) + 1
            print(f'{stamp()} harmonie {key} mislukt ({fails[key]}e keer): {status}', flush=True)
        with open(fails_path, 'w', encoding='utf-8') as fh:
            json.dump(fails, fh)
        if failed_in_row >= 5:
            print(f'{stamp()} vijf runs op rij mislukt; stop voor nu', flush=True)
            break
        time.sleep(2)
    left = sum(1 for r, _ in nh.p1_runs(mn.new_days()) if not os.path.exists(nh.run_path('p1', r)))
    print(f'{stamp()} harmonie p1 voor de nieuwe dagen: {n} runs opgehaald, nog {left} te gaan', flush=True)


UURGEGEVENS = 'https://www.daggegevens.knmi.nl/klimatologie/uurgegevens'


def station_path(month: dt.date) -> str:
    return os.path.join(root(), 'stations', f'{month:%Y%m}.json.gz')


def station_last(path: str) -> dt.datetime | None:
    """Het einde van het laatste uur in een maandbestand (UTC, naief), None als het er niet is of kapot is."""
    import gzip
    try:
        rows = json.load(gzip.open(path))
    except Exception:  # noqa: BLE001
        return None
    return max((dt.datetime.fromisoformat(r['date'][:10]) + dt.timedelta(hours=r['hour']) for r in rows), default=None)


def stations_new() -> None:
    """De uurgegevens van alle stations voor de maanden met nieuwe dagen (vanaf meet_nowcast.NEW_FROM). Het KNMI zet ze
    er met een paar dagen vertraging neer; een maand die nog niet rond is, halen we hoogstens eens per twaalf uur opnieuw.
    Hetzelfde verzoek als waarmee het archief op 16 december 2026 is gevuld (alle stations, alle grootheden)."""
    import gzip
    import urllib.parse
    import urllib.request
    if mn.metered() or not mn.reachable():
        return
    today = dt.date.today()
    m = mn.NEW_FROM.replace(day=1)
    while m <= today:
        nxt = (m.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
        path = station_path(m)
        last = station_last(path) if os.path.exists(path) else None
        complete = last is not None and last >= dt.datetime(nxt.year, nxt.month, nxt.day)
        fresh = os.path.exists(path) and time.time() - os.path.getmtime(path) < 12 * 3600
        if not complete and not fresh:
            end = min(nxt - dt.timedelta(days=1), today)
            body = urllib.parse.urlencode({'stns': 'ALL', 'start': f'{m:%Y%m%d}01', 'end': f'{end:%Y%m%d}24',
                                           'vars': 'ALL', 'fmt': 'json'}).encode()
            try:
                req = urllib.request.Request(UURGEGEVENS, data=body, headers={'User-Agent': 'regen-onderzoek/0.1'})
                with urllib.request.urlopen(req, timeout=300) as r:
                    rows = json.loads(r.read())
                if not isinstance(rows, list) or not rows:
                    raise ValueError(f'geen uurgegevens in het antwoord ({str(rows)[:120]})')
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with gzip.open(path + '.part', 'wt', encoding='utf-8') as fh:
                    json.dump(rows, fh)
                os.replace(path + '.part', path)
                print(f'{stamp()} stations {m:%Y-%m}: {len(rows)} uurwaarden, tot {station_last(path)}', flush=True)
            except Exception as e:  # noqa: BLE001 - volgende keer opnieuw
                print(f'{stamp()} stations {m:%Y-%m} mislukt: {e!r}', flush=True)
            time.sleep(2)
        m = nxt


def stand() -> None:
    days = wanted_days(True)
    have = [d for d in days if day_done(d)]
    old = sum(1 for d in days if os.path.exists(day_path(d))) - len(have)
    size = sum(os.path.getsize(day_path(d)) for d in have)
    print(f'radar: {len(have)} dagen, {size / 1e9:.1f} GB' + (f' (en {old} dagen van een oudere versie, die opnieuw gehaald worden)' if old else ''))
    for y in sorted({d.year for d in days}):
        n, m = sum(1 for d in have if d.year == y), sum(1 for d in days if d.year == y)
        print(f'   {y}: {n} van {m}')
    for series in ('herberekening', 'p1'):
        files = glob.glob(os.path.join(root(), 'harmonie', series, '*', '*.npz'))
        print(f'harmonie {series}: {len(files)} runs, {sum(os.path.getsize(f) for f in files) / 1e9:.1f} GB')
    files = glob.glob(os.path.join(root(), 'hoogte', '*', '*.npz'))
    print(f'hoogte van de buien: {len(files)} dagen, {sum(os.path.getsize(f) for f in files) / 1e9:.2f} GB')
    new = mn.new_days()
    runs = [r for r, _ in nh.p1_runs(new)]
    print(f'nieuwe dagen (vanaf {mn.NEW_FROM}, tot en met eergisteren): {len(new)}; KNMI-verwachtingen '
          f'{sum(1 for d in new if os.path.exists(mn.day_file(d)))}, radar {sum(1 for d in new if day_done(d))}, hoogte '
          f'{sum(1 for d in new if eth_done(d) and eth_done(d + dt.timedelta(days=1)))}, harmonie p1 '
          f'{sum(1 for r in runs if os.path.exists(nh.run_path("p1", r)))} van {len(runs)} runs')
    if new:
        last = station_last(station_path(new[-1].replace(day=1)))
        print(f'stations: uurgegevens tot {last} UTC (nodig tot {new[-1] + dt.timedelta(days=1)} 09:00)')


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('wat', choices=['ophalen', 'radar', 'hoogte', 'haal-harmonie', 'stand'])
    ap.add_argument('dagen', nargs='*')
    ap.add_argument('--alles', action='store_true', help='ook december 2018 tot september 2020')
    ap.add_argument('--max-dagen', type=int)
    a = ap.parse_args()
    if a.wat == 'ophalen':
        ophalen(a.alles, a.max_dagen)
        try:   # de andere weermodellen bij Open-Meteo: een stukje per keer (zie boven en nowcast_modellen.py)
            import nowcast_modellen
            nowcast_modellen.ophalen(minutes=20, to_log=True)
        except Exception as e:  # noqa: BLE001 - mag het archief niet storen
            print(f'{stamp()} andere weermodellen: {e!r}', flush=True)
    elif a.wat == 'haal-harmonie':
        print(pull_harmonie(), 'maanden binnengehaald')
    elif a.wat == 'stand':
        stand()
    elif a.wat == 'hoogte':      # dagen of een bereik JJJJMMDD-JJJJMMDD
        client = mn.PacedClient(settings().api_key, timeout=300)
        tmp = os.path.join(settings().data_dir, 'onderzoek', 'kdp-hoogte' + os.environ.get('REGEN_HOOGTE_MAP', ''))
        days = []
        for d in a.dagen:
            lo, hi = (d.split('-') + [d])[:2] if '-' in d and len(d) == 17 else (d, d)
            day, last = (dt.datetime.strptime(x.replace('-', ''), '%Y%m%d').date() for x in (lo, hi))
            while day <= last:
                days.append(day)
                day += dt.timedelta(days=1)
        for d in days:
            if eth_done(d):
                continue
            try:
                fetch_eth_day(client, d, tmp)
            except Exception as e:  # noqa: BLE001 - een dag mag de rest niet stoppen
                print(f'{stamp()} hoogte {d} mislukt: {e!r}', flush=True)
    else:
        client = mn.PacedClient(settings().api_key, timeout=300)
        days = [dt.datetime.strptime(d.replace('-', ''), '%Y%m%d').date() for d in a.dagen]
        names = names_for(client, days)
        tmp = os.path.join(settings().data_dir, 'onderzoek', 'kdp-archief')
        for d in days:
            if not names.get(d):
                print(f'{d}: het KNMI heeft geen dagbestand')
            else:
                fetch_day(client, d, names[d], tmp)


if __name__ == '__main__':
    main()
