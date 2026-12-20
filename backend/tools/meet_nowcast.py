"""Meet de radarverwachting en de mengverwachting van het KNMI tegen de gemeten radar.

Fase 1 van het onderzoek naar een betere regenverwachting voor de komende twee uur (14 december 2026).

    python -I backend/tools/meet_nowcast.py kies                           # de steekproef kiezen (één keer)
    python -I backend/tools/meet_nowcast.py nacht --venster 22:00-07:00    # de steekproef ophalen, zolang het venster duurt
    python -I backend/tools/meet_nowcast.py ophalen --venster altijd       # hetzelfde, zonder eindtijd
    python -I backend/tools/meet_nowcast.py haal 2026-12-10 [meer dagen]   # losse dagen ophalen en uitlezen
    python -I backend/tools/meet_nowcast.py score [--toets] [dagen]        # tellen; zonder dagen: de steekproef

De steekproef (`verificatie/nowcast/steekproef.csv`, in git) is gekozen uit de uurmetingen van de KNMI-stations, dus
zonder naar een verwachting te kijken; zie `kies`. De dagen van de toetsperiode tellen pas mee met --toets, en dat
werkt pas als de lat vastligt in verificatie/nowcast/lat.md.

Sinds 20 december 2026 haalt `ophalen` na de steekproef ook de nieuwe dagen op: elke dag vanaf 12 december 2026, zonder
keuze, naar de map `nieuw`. Die dagen zijn voor de tweede toets van het model en voor de toets van een later model. Geen
script telt ze mee: `score` weigert ze tot er een tweede lat ligt in verificatie/nowcast/lat2.md.

Een radardag loopt van 08:05 UTC tot 08:00 UTC de dag erna, zoals de dagbestanden van het KNMI
(`nl_rdr_data_rtcor_5m_tar`). Per dag 23 uitgiften, elk heel uur van 08:00 tot en met 06:00; elke verwachting wordt
5 tot 120 minuten vooruit vergeleken. Per uitgifte komen twee bestanden van het KNMI: de radarverwachting
(`radar_forecast` 2.0, wat de app toont) en de 20 leden van de mengverwachting van radar en HARMONIE
(`seamless_precipitation_ensemble_forecast_members` 1.0, een proefproduct). Na het uitlezen gaan ze weg; wat blijft
is `backend/data/onderzoek/nowcast/<dag>.npz` (niet in git).

Alles staat op het rooster van de mengverwachting (lengte en breedte, ±1 km) binnen het gebied van de modellen
(50,4-54,0 N, 2,6-7,8 O): de radarbeelden nemen per cel het radarpunt onder het midden. Methoden:
  blijft   de radar van het moment van uitgifte, niet verplaatst
  radar    de radarverwachting van het KNMI
  lid      één lid van de menging (het eerste): ziet eruit als echte regen
  gemidd   het gemiddelde van de 20 leden: vager, maar gemiddeld dichter bij de meting
  (kans)   het aandeel natte leden, alleen voor de Brier-score
Op de stations: de cel van het station, en het hoogste van de 3 x 3 cellen eromheen (regen die er net naast viel).
Op de kaart: per drempel en schaal de sommen voor de Fractions Skill Score, en het natte oppervlak.
De sleutel komt uit backend/.env en is dezelfde als die van de server (1.000 verzoeken per uur samen): het script
wacht tussen de bestanden en langer na een weigering. Zonder internet, of als de verbinding een bundel is (een
telefoon als hotspot; een dag is ±1,8 GB), wacht het tot dat voorbij is; een klep die dicht gaat pauzeert het."""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import http.client
import io
import math
import os
import socket
import sqlite3
import subprocess
import sys
import tarfile
import time

import h5py
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
from regen_backend.config import settings  # noqa: E402
from regen_backend.harmonie import NL_BOX  # noqa: E402
from regen_backend.knmi import KnmiError, OpenDataClient, is_throttle  # noqa: E402
from regen_backend.geo import PolarStereographic, parse_proj4  # noqa: E402
from regen_backend.radar import Nowcast, _calibration, _text, parse_knmi_time, read_grid  # noqa: E402

UTC = dt.timezone.utc
LEADS = list(range(5, 125, 5))                    # minuten vooruit
MAP_LEADS = [15, 30, 60, 90, 120]                 # voor de kaartscores
THRESHOLDS = [0.1, 1.0, 5.0]                      # mm/u
SCALES = [1, 5, 15, 45]                           # breedte van het venster in cellen (±km)
METHODS = ['blijft', 'radar', 'lid', 'gemidd']
PAUSE = 1.5                                       # seconden tussen twee bestanden
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
SAMPLE = os.path.join(REPO, 'verificatie', 'nowcast', 'steekproef.csv')


def out_dir() -> str:
    return os.path.join(settings().data_dir, 'onderzoek', 'nowcast')


def stations() -> list[tuple[str, str, float, float]]:
    db = sqlite3.connect('file:' + os.path.join(settings().data_dir, 'metingen.sqlite').replace('\\', '/') + '?mode=ro', uri=True)
    try:
        rows = db.execute('SELECT id, name, lat, lon FROM station ORDER BY id').fetchall()
    finally:
        db.close()
    lat0, lat1, lon0, lon1 = NL_BOX
    return [r for r in rows if lat0 + 0.02 < r[2] < lat1 - 0.02 and lon0 + 0.03 < r[3] < lon1 - 0.03]


def fetch(client: OpenDataClient, dataset: str, version: str, name: str, folder: str) -> str:
    """Download met wachten: langer na elke weigering (fair use), en opgeven na 5 keer."""
    wait = 30.0
    for attempt in range(5):
        try:
            path = client.download(dataset, version, name, folder)
            time.sleep(PAUSE)
            return path
        except Exception as e:  # noqa: BLE001
            if attempt == 4 or not is_throttle(e):
                raise
            print(f'  {name}: {e}; opnieuw over {wait:.0f} s', flush=True)
            time.sleep(wait)
            wait *= 2
    raise KnmiError(f'{name} niet opgehaald')


# Het rooster in lengte en breedte van de mengverwachting sinds ergens tussen juli 2025 en december 2026 (780 x 780
# cellen); het gemeenschappelijke rooster is het deel daarvan binnen NL_BOX, ook voor de dagen waarop de menging nog op
# het radarrooster stond.
BLEND_LAT = 48.9955 + 0.009 * np.arange(780)
BLEND_LON = -0.00725 + 0.0145 * np.arange(780)


KNMI_HOST = ('api.dataplatform.knmi.nl', 443)
_cost = {'t': float('-inf'), 'metered': False}


def metered() -> bool:
    """Is de verbinding een bundel? Windows noemt de kosten dan 'Fixed' of 'Variable': een telefoon als hotspot, of
    een wifi die als verbinding met datalimiet is ingesteld. Hoogstens eens per minuut gevraagd (klok aan de muur, zodat
    het na een slaap opnieuw gebeurt). Buiten Windows of als het vragen mislukt: nee."""
    if os.name != 'nt':
        return False
    if time.time() - _cost['t'] < 60:
        return _cost['metered']
    ps = ('[void][Windows.Networking.Connectivity.NetworkInformation,Windows.Networking.Connectivity,ContentType=WindowsRuntime];'
          '$p=[Windows.Networking.Connectivity.NetworkInformation]::GetInternetConnectionProfile();'
          'if ($p) { $p.GetConnectionCost().NetworkCostType } else { "None" }')
    try:
        out = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', ps], capture_output=True,
                             text=True, timeout=60, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout.strip()
    except Exception:  # noqa: BLE001
        out = ''
    _cost.update(t=time.time(), metered=out in ('Fixed', 'Variable'))
    return _cost['metered']


def reachable() -> bool:
    """Is de API van het KNMI te bereiken (een verbinding openen, zonder verzoek)?"""
    try:
        socket.create_connection(KNMI_HOST, timeout=15).close()
        return True
    except OSError:
        return False


def wait_online() -> bool:
    """Wacht tot er internet is dat geen bundel is; kijkt elke minuut. Schrijft in het logboek wanneer het wachten
    begint en eindigt, niet elke minuut. True als er gewacht is."""
    why, since = None, dt.datetime.now()
    while True:
        now_why = 'de verbinding is een bundel' if metered() else (None if reachable() else 'geen internet')
        if now_why is None:
            break
        if now_why != why:
            print(f'{dt.datetime.now():%Y-%m-%d %H:%M} wacht: {now_why}', flush=True)
            why = now_why
        time.sleep(60)
    if why:
        print(f'{dt.datetime.now():%Y-%m-%d %H:%M} weer verbinding, na {(dt.datetime.now() - since).total_seconds() / 60:.0f} min', flush=True)
    return why is not None


class PacedClient(OpenDataClient):
    """Hoogstens één verzoek aan de API per `gap` seconden: de sleutel is dezelfde als die van de server (1.000 per
    uur samen), en de server heeft er ±50 per uur nodig. De downloads zelf gaan naar een ander adres en tellen niet.

    Voor elk verzoek wordt gewacht op internet zonder bundel. Valt de verbinding weg tijdens een verzoek (wifi weg,
    klep dicht, time-out), dan wordt het opnieuw gedaan: na het wachten op internet zonder te tellen, anders tot 5 keer.
    Een antwoord van het KNMI zelf (404, 429) gaat door naar `fetch` en `haal`."""

    def __init__(self, api_key: str, gap: float = 8.0, **kw):
        super().__init__(api_key, **kw)
        self.gap, self._last = gap, 0.0

    def _get(self, url: str, auth: bool = True) -> bytes:
        tries = 0
        while True:
            wait_online()
            if auth:
                wait = self._last + self.gap - time.monotonic()
                if wait > 0:
                    time.sleep(wait)
                self._last = time.monotonic()
            try:
                return super()._get(url, auth)
            except KnmiError:
                raise
            except (OSError, http.client.HTTPException) as e:   # URLError, time-out, verbinding verbroken
                if wait_online():
                    continue
                tries += 1
                if tries >= 5:
                    raise
                print(f'  verbinding: {e!r}; opnieuw over {30 * tries} s', flush=True)
                time.sleep(30 * tries)


class Common:
    """Het gemeenschappelijke rooster: de cellen van de mengverwachting binnen NL_BOX, en per cel het radarpunt."""

    def __init__(self, lat: np.ndarray, lon: np.ndarray, radar_grid):
        la0, la1, lo0, lo1 = NL_BOX
        self.j = np.flatnonzero((lat >= la0) & (lat <= la1))
        self.i = np.flatnonzero((lon >= lo0) & (lon <= lo1))
        self.js, self.isl = slice(self.j[0], self.j[-1] + 1), slice(self.i[0], self.i[-1] + 1)
        self.lat, self.lon = lat[self.js], lon[self.isl]
        p = radar_grid.proj
        rho = np.array([p.a * p.mc * p._t(math.radians(float(v))) / p.tc for v in self.lat])
        dl = np.radians(self.lon - p.lon_0)
        x, y = np.outer(rho, np.sin(dl)), -np.outer(rho, np.cos(dl))
        self.cols = np.floor(x / radar_grid.px - radar_grid.col_offset).astype(np.int64)
        self.rows = np.floor(y / radar_grid.py - radar_grid.row_offset).astype(np.int64)
        self.inside = (self.rows >= 0) & (self.rows < radar_grid.nrows) & (self.cols >= 0) & (self.cols < radar_grid.ncols)
        self.rows, self.cols = np.where(self.inside, self.rows, 0), np.where(self.inside, self.cols, 0)
        self.shape = self.rows.shape

    def from_radar(self, field: np.ndarray) -> np.ndarray:
        """Een veld op het radarrooster (NaN = geen meting) naar het gemeenschappelijke rooster; ook een stapel
        velden (..., rij, kolom)."""
        return np.where(self.inside, field[..., self.rows, self.cols], np.nan).astype(np.float32)

    def cell(self, lat: float, lon: float) -> tuple[int, int]:
        return int(np.abs(self.lat - lat).argmin()), int(np.abs(self.lon - lon).argmin())


def box_mean(a: np.ndarray, n: int) -> np.ndarray:
    """Gemiddelde over een venster van n x n cellen (n oneven), buiten het veld nul."""
    if n == 1:
        return a
    p = n // 2
    c = np.pad(a, ((p + 1, p), (p + 1, p))).cumsum(0).cumsum(1)
    return (c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]) / (n * n)


def fss_sums(fc: np.ndarray, ob: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """(drempel, schaal, 3): som (Pf - Po)^2, som Pf^2, som Po^2 over de geldige cellen. FSS = 1 - a / (b + c)."""
    out = np.zeros((len(THRESHOLDS), len(SCALES), 3))
    for t, thr in enumerate(THRESHOLDS):
        bf, bo = ((fc >= thr) & valid).astype(np.float64), ((ob >= thr) & valid).astype(np.float64)
        for s, n in enumerate(SCALES):
            pf, po = box_mean(bf, n), box_mean(bo, n)
            out[t, s] = ((pf - po) ** 2).sum(), (pf ** 2).sum(), (po ** 2).sum()
    return out


# De grootheid heette tot ergens in 2025-2026 ACCUMULATION_[MM] en daarna PRECIP_[MM]: dezelfde som over 5 minuten in mm,
# hetzelfde rooster en dezelfde ijking (nagekeken op 8 april en 15 juli 2025). radar.py van de server kent alleen de
# nieuwe naam; de oude bestanden komen alleen hier voor.
UNITS = {'PRECIP_[MM]', 'ACCUMULATION_[MM]'}


def grid_of(f):
    """radar.read_grid, ook voor de bestanden van 2025: daar staan +a en +b van de projectie in km (+a=6378.14) en niet
    in meter met +units=km, zodat read_grid ze nog eens door 1000 deelt en elk punt buiten het rooster valt."""
    g = read_grid(f)
    if g.proj.a < 100:
        p = parse_proj4(_text(f['geographic']['map_projection'].attrs['projection_proj4_params']))
        g.proj = PolarStereographic(float(p['a']), float(p['b']), float(p['lat_ts']), float(p.get('lon_0', 0)))
    return g


def image_mm(img) -> np.ndarray:
    """Een beeld als mm per 5 minuten, NaN waar geen meting is."""
    unit = _text(img.attrs['image_geo_parameter'])
    if unit not in UNITS:
        raise ValueError(f'onverwachte grootheid {unit}')
    gain, offset, bad = _calibration(img)
    raw = img['image_data'][:]
    mm = raw.astype(np.float32) * gain + offset
    mm[np.isin(raw, list(bad))] = np.nan
    return mm


def read_forecast(path: str) -> Nowcast:
    """radar_forecast 2.0, met beide namen van de grootheid (zoals radar.read_nowcast)."""
    with h5py.File(path, 'r') as f:
        grid = grid_of(f)
        n = int(np.asarray(f['overview'].attrs['number_image_groups']).ravel()[0])
        imgs = [(parse_knmi_time(_text(f[f'image{k}'].attrs['image_datetime_valid'])), image_mm(f[f'image{k}'])) for k in range(1, n + 1)]
    imgs.sort(key=lambda x: x[0])
    return Nowcast(imgs[0][0], [t for t, _ in imgs], np.stack([m for _, m in imgs]), grid, os.path.basename(path))


def read_day_radar(tar_path: str):
    """{einde: veld in mm/u op het radarrooster (NaN = geen meting)} uit een dagbestand, en het radarrooster."""
    fields, grid = {}, None
    with tarfile.open(tar_path) as tf:
        for ti in tf:
            if not ti.isfile() or not ti.name.endswith('.h5'):
                continue
            with h5py.File(io.BytesIO(tf.extractfile(ti).read()), 'r') as f:
                grid = grid_of(f)
                end = parse_knmi_time(_text(f['overview'].attrs['product_datetime_end']))
                mmh = image_mm(f['image1']) * 12
            # zoals radar.read_rtcor: meer dan 50 mm in 5 minuten is geen regen maar een storing
            fields[end] = np.where(mmh > 600, 600, mmh).astype(np.float32)
    return fields, grid


def day_tar(client: OpenDataClient, day: dt.date) -> str | None:
    """De naam van het dagbestand van de radar: de naam begint met de dag (oude namen zonder T, nieuwe met). None als
    het KNMI het (nog) niet heeft."""
    names = client.after('nl_rdr_data_rtcor_5m_tar', '1.0', f'RAD25_OPER_R___TARRRT__L2__{day:%Y%m%d}', 1)
    return names[0] if names and f'{day:%Y%m%d}' in names[0].split('__')[-1][:9] else None


def day_file(day: dt.date) -> str:
    """Waar de uitkomst van een dag staat: de steekproef in de map zelf, de nieuwe dagen (vanaf NEW_FROM) in de map
    nieuw, zodat geen enkel script ze per ongeluk meetelt."""
    return os.path.join(out_dir(), *(['nieuw'] if day >= NEW_FROM else []), f'{day:%Y-%m-%d}.npz')


def haal(day: dt.date, client: OpenDataClient, keep_raw: bool = False, hours: list[int] | None = None) -> str | None:
    # met --uren (een proef met een paar uitgiften) gaat de uitkomst naar de map proef, buiten de telling
    target = os.path.join(out_dir(), 'proef', f'{day:%Y-%m-%d}.npz') if hours else day_file(day)
    if os.path.exists(target):
        print(f'{day}: is er al')
        return target
    raw = os.path.join(settings().data_dir, 'onderzoek', 'kdp')
    os.makedirs(os.path.dirname(target), exist_ok=True)
    start = dt.datetime(day.year, day.month, day.day, 8, tzinfo=UTC)
    name = day_tar(client, day)
    if name is None:
        print(f'{day}: geen dagbestand van de radar')
        return None
    t0 = time.time()
    tar_path = fetch(client, 'nl_rdr_data_rtcor_5m_tar', '1.0', name, raw)
    truth, rgrid = read_day_radar(tar_path)
    print(f'{day}: {len(truth)} gemeten beelden uit {name} ({os.path.getsize(tar_path) / 1e6:.0f} MB)', flush=True)
    sts = stations()
    issues = [start + dt.timedelta(hours=h) for h in range(23)]
    n_i, n_l, n_s = len(issues), len(LEADS), len(sts)
    nan = lambda *shape: np.full(shape, np.nan, np.float32)  # noqa: E731
    o_pt, o_box, f_pt, f_box, l_box = nan(n_i, n_l, n_s), nan(n_i, n_l, n_s), nan(n_i, n_l, n_s), nan(n_i, n_l, n_s), nan(n_i, n_l, n_s)
    p_pt, p_box, b_pt = nan(n_i, n_s), nan(n_i, n_s), nan(n_i, 20, n_l, n_s)
    fss = np.full((n_i, len(METHODS), len(MAP_LEADS), len(THRESHOLDS), len(SCALES), 3), np.nan)
    area = np.full((n_i, len(METHODS) + 1, len(MAP_LEADS), len(THRESHOLDS)), np.nan)   # laatste: gemeten
    ok = np.zeros(n_i, bool)
    common = Common(BLEND_LAT, BLEND_LON, rgrid)
    cells = [common.cell(s[2], s[3]) for s in sts]
    r0, r1, c0, c1 = common.rows.min(), common.rows.max() + 1, common.cols.min(), common.cols.max() + 1

    def at(field):   # (cel, hoogste van 3 x 3) op elk station
        return (np.array([field[j, i] for j, i in cells], np.float32),
                np.array([np.nanmax(field[j - 1:j + 2, i - 1:i + 2]) if np.isfinite(field[j - 1:j + 2, i - 1:i + 2]).any() else np.nan
                          for j, i in cells], np.float32))

    for k, issue in enumerate(issues):
        if hours and issue.hour not in hours:
            continue
        stamp = f'{issue:%Y%m%d%H%M}'
        try:
            fm_path = fetch(client, 'radar_forecast', '2.0', f'RAD_NL25_RAC_FM_{stamp}.h5', raw)
            ens_path = fetch(client, 'seamless_precipitation_ensemble_forecast_members', '1.0', f'KNMI_PYSTEPS_BLEND_ENS_{stamp}.nc', raw)
        except KnmiError as e:
            # Alleen een bestand dat het KNMI niet heeft, slaan we over. Elke andere fout laat de dag mislukken, zodat
            # die later opnieuw wordt gedaan in plaats van met een gat bewaard.
            if e.code != 404:
                raise
            print(f'  {stamp}: overgeslagen ({e})', flush=True)
            continue
        fm = read_forecast(fm_path)
        with h5py.File(ens_path, 'r') as f:
            # Het proefproduct had drie vormen. In 2025 (gezien 8 april en 15 juli): `precip_intensity` in mm/u op het
            # radarrooster (x en y, 765 x 700). Op 1 december 2026: `precip_intensity` in mm/u op het rooster in lengte en
            # breedte (`lat`, `lon`). Op 10 december 2026: `precip_accum` in mm per 5 minuten op dat rooster
            # (`latitude`, `longitude`).
            acc, per_hour = (f['precip_accum'], 12.0) if 'precip_accum' in f else (f['precip_intensity'], 1.0)
            fill = int(np.asarray(acc.attrs['_FillValue']).ravel()[0])
            scale = float(np.asarray(acc.attrs['scale_factor']).ravel()[0]) * per_hour
            if 'x' in f and acc.shape[-2:] == (rgrid.nrows, rgrid.ncols):
                x, y = f['x'][:2] / 1000, f['y'][:2] / 1000   # km, middens van de cellen
                if abs(x[0] / rgrid.px - rgrid.col_offset - 0.5) > 0.05 or abs(y[0] / rgrid.py - rgrid.row_offset - 0.5) > 0.05:
                    raise ValueError(f'{ens_path}: radarrooster van de menging wijkt af ({x}, {y})')
                part = acc[:, :n_l, r0:r1, c0:c1]
                rawm = np.where(common.inside, part[..., common.rows - r0, common.cols - c0], fill)
            else:
                lat, lon = f['latitude' if 'latitude' in f else 'lat'][:], f['longitude' if 'longitude' in f else 'lon'][:]
                if lat.shape != BLEND_LAT.shape or np.abs(lat - BLEND_LAT).max() > 1e-4 or np.abs(lon - BLEND_LON).max() > 1e-4:
                    raise ValueError(f'{ens_path}: rooster in lengte en breedte wijkt af')
                rawm = acc[:, :n_l, common.js, common.isl]
            members = np.where(rawm == fill, np.nan, rawm.astype(np.float32) * scale)   # mm/u
            tsec = f['time'][:n_l]
        if fm.issued != issue or list(tsec) != [m * 60 for m in LEADS] or fm.valid[1] != issue + dt.timedelta(minutes=5):
            print(f'  {stamp}: tijden kloppen niet (radarverwachting {fm.issued}, menging {tsec[:2]})', flush=True)
            continue
        now_field = common.from_radar(fm.mm[0] * 12)
        p_pt[k], p_box[k] = at(now_field)
        mean = np.nanmean(members, axis=0)
        for li, lead in enumerate(LEADS):
            valid_t = issue + dt.timedelta(minutes=lead)
            if valid_t not in truth:
                continue
            ob = common.from_radar(truth[valid_t])
            fc = common.from_radar(fm.mm[li + 1] * 12)
            o_pt[k, li], o_box[k, li] = at(ob)
            f_pt[k, li], f_box[k, li] = at(fc)
            b_pt[k, :, li] = np.array([[members[m, li, j, i] for j, i in cells] for m in range(members.shape[0])], np.float32)
            l_box[k, li] = at(members[0, li])[1]
            if lead in MAP_LEADS:
                mi = MAP_LEADS.index(lead)
                valid = np.isfinite(ob)
                for m, field in enumerate((now_field, fc, members[0, li], mean[li])):
                    fss[k, m, mi] = fss_sums(np.nan_to_num(field, nan=0.0), np.nan_to_num(ob, nan=0.0), valid)
                    area[k, m, mi] = [int(((field >= thr) & valid).sum()) for thr in THRESHOLDS]
                area[k, -1, mi] = [int(((ob >= thr) & valid).sum()) for thr in THRESHOLDS]
        ok[k] = True
        if not keep_raw:
            os.remove(fm_path)
            os.remove(ens_path)
        print(f'  {stamp}: klaar', flush=True)
    if not keep_raw:
        os.remove(tar_path)
    if not ok.any():
        print(f'{day}: geen enkele uitgifte gelukt')
        return None
    np.savez_compressed(target + '.part.npz', issues=np.array([int(t.timestamp()) for t in issues]), ok=ok, leads=np.array(LEADS),
                        station_id=np.array([s[0] for s in sts]), station_name=np.array([s[1] for s in sts]),
                        station_lat=np.array([s[2] for s in sts]), station_lon=np.array([s[3] for s in sts]),
                        o_pt=o_pt, o_box=o_box, p_pt=p_pt, p_box=p_box, f_pt=f_pt, f_box=f_box, b_pt=b_pt, l_box=l_box,
                        fss=fss, area=area, map_leads=np.array(MAP_LEADS), thresholds=np.array(THRESHOLDS),
                        scales=np.array(SCALES), methods=np.array(METHODS))
    os.replace(target + '.part.npz', target)
    print(f'{day}: {int(ok.sum())} uitgiften op {n_s} stations in {time.time() - t0:.0f} s -> {target}')
    return target


# ---------------------------------------------------------------- tellen
BUCKETS = [(5, 30), (35, 60), (65, 90), (95, 120)]


def table(counts: dict) -> str:
    """hits, missers, vals alarm -> CSI, trefkans, vals-alarmdeel, verhouding verwacht/gemeten."""
    h, m, f = counts['h'], counts['m'], counts['f']
    csi = h / (h + m + f) if h + m + f else float('nan')
    pod = h / (h + m) if h + m else float('nan')
    far = f / (h + f) if h + f else float('nan')
    bias = (h + f) / (h + m) if h + m else float('nan')
    return f'{csi:5.2f} {pod:5.2f} {far:5.2f} {bias:5.2f}'


def score(paths: list[str]) -> None:
    days = [np.load(p) for p in paths]
    days = [d for d in days if d['ok'].any()]
    if not days:
        sys.exit('geen uitgiften om te tellen')
    cat = lambda key, axis=0: np.concatenate([d[key][d['ok']] for d in days], axis)  # noqa: E731
    o_pt, o_box, f_pt, f_box, l_box, b_pt = (cat(k) for k in ('o_pt', 'o_box', 'f_pt', 'f_box', 'l_box', 'b_pt'))
    p_pt, p_box = cat('p_pt'), cat('p_box')
    n_i, n_l, n_s = o_pt.shape
    leads = days[0]['leads']
    print(f'{len(days)} dag(en), {n_i} uitgiften, {n_s} stations; gemeten nat (>= 0,1 mm/u) in {np.nanmean(o_pt >= 0.1) * 100:.1f} % van de vakjes')
    fc = {'blijft': (np.repeat(p_pt[:, None], n_l, 1), np.repeat(p_box[:, None], n_l, 1)), 'radar': (f_pt, f_box),
          'lid': (b_pt[:, 0], l_box), 'gemidd': (np.nanmean(b_pt, 1), None)}
    prob = np.nanmean(b_pt >= 0.1, 1)
    for thr in (0.1, 1.0):
        print(f'\nOp de stations, drempel {thr} mm/u. Per methode: CSI, trefkans, vals-alarmdeel, verwacht/gemeten')
        print('  minuten    n nat  ' + ''.join(f'{m:<26}' for m in METHODS))
        for lo, hi in BUCKETS:
            sel = (leads >= lo) & (leads <= hi)
            ob = o_pt[:, sel]
            good = np.isfinite(ob)
            line = f'  {lo:3d}-{hi:3d} {int((ob >= thr).sum()):7d}  '
            for m in METHODS:
                f = fc[m][0][:, sel]
                g = good & np.isfinite(f)
                c = {'h': int(((f >= thr) & (ob >= thr) & g).sum()), 'm': int(((f < thr) & (ob >= thr) & g).sum()),
                     'f': int(((f >= thr) & (ob < thr) & g).sum())}
                line += table(c) + '   '
            print(line)
        print('  met 3 x 3 cellen speling (regen die er net naast viel telt als raak):')
        for lo, hi in BUCKETS:
            sel = (leads >= lo) & (leads <= hi)
            ob, obx = o_pt[:, sel], o_box[:, sel]
            line = f'  {lo:3d}-{hi:3d}          '
            for m in METHODS:
                f, fx = fc[m][0][:, sel], fc[m][1]
                if fx is None:
                    line += f'{"":26}'
                    continue
                fx = fx[:, sel]
                g = np.isfinite(ob) & np.isfinite(f)
                hit = (((f >= thr) & (obx >= thr)) | ((ob >= thr) & (fx >= thr))) & g
                c = {'h': int(hit.sum()), 'm': int(((ob >= thr) & ~(fx >= thr) & g).sum()), 'f': int(((f >= thr) & ~(obx >= thr) & g).sum())}
                line += table(c) + '   '
            print(line)
    print('\nBrier-score voor "nat" (lager is beter): een stellige verwachting telt als 0 of 100 %')
    print('  minuten   blijft   radar     lid    kans uit 20 leden')
    for lo, hi in BUCKETS:
        sel = (leads >= lo) & (leads <= hi)
        ob = (o_pt[:, sel] >= 0.1).astype(float)
        g = np.isfinite(o_pt[:, sel])
        bs = lambda p: float((((p - ob) ** 2)[g & np.isfinite(p)]).mean())  # noqa: E731
        print(f'  {lo:3d}-{hi:3d}  {bs((fc["blijft"][0][:, sel] >= 0.1).astype(float)):7.4f} {bs((f_pt[:, sel] >= 0.1).astype(float)):7.4f} '
              f'{bs((b_pt[:, 0][:, sel] >= 0.1).astype(float)):7.4f} {bs(prob[:, sel]):7.4f}')
    fss, area = cat('fss'), cat('area')
    ml, thrs, scales = days[0]['map_leads'], days[0]['thresholds'], days[0]['scales']
    tot = np.nansum(fss, 0)   # (methode, minuten, drempel, schaal, 3)
    val = 1 - tot[..., 0] / (tot[..., 1] + tot[..., 2])
    for t in (0, 1):
        print(f'\nOp de kaart, drempel {thrs[t]} mm/u: Fractions Skill Score (1 = gelijk aan de meting) per schaal in km')
        print('  minuten  ' + ''.join(f'{m + " " + "/".join(str(int(s)) for s in scales):<28}' for m in METHODS))
        for li, lead in enumerate(ml):
            print(f'  {int(lead):6d}   ' + ''.join(' '.join(f'{val[m, li, t, s]:5.2f}' for s in range(len(scales))) + '     ' for m in range(len(METHODS))))
    uncertainty(days)
    a = np.nansum(area, 0)   # (methode + gemeten, minuten, drempel)
    print('\nNat oppervlak op de kaart: verwacht gedeeld door gemeten (1 = evenveel; lager = de kaart loopt leeg)')
    print('  minuten  drempel  ' + ''.join(f'{m:>8}' for m in METHODS) + '   gemeten km2 per beeld')
    for li, lead in enumerate(ml):
        for t, thr in enumerate(thrs):
            n_img = np.isfinite(area[:, -1, li, t]).sum()
            print(f'  {int(lead):6d}  {thr:6.1f}   ' + ''.join(f'{a[m, li, t] / a[-1, li, t] if a[-1, li, t] else float("nan"):8.2f}' for m in range(len(METHODS)))
                  + f'   {a[-1, li, t] / max(n_img, 1):10.0f}')


# ---------------------------------------------------------------- de steekproef kiezen
FIRST_DAY = dt.date(2025, 4, 8)          # de eerste dag van de mengverwachting
SEEN = {dt.date(2026, 12, 1), dt.date(2026, 12, 10)}   # bekeken bij het beproeven van dit script: niet in de steekproef
LEARN_END, CHOOSE_END = dt.date(2025, 12, 31), dt.date(2026, 5, 31)   # daarna de toetsperiode
NEW_FROM = dt.date(2026, 12, 12)         # de nieuwe dagen: na de laatste dag waaruit de steekproef gekozen is
NEW_LAST = dt.date(2027, 4, 10)          # de laatste dag van de tweede toets (verificatie/nowcast/lat2.md)
NEW_OPEN = dt.date(2027, 4, 12)          # pas vanaf deze dag gaan de nieuwe dagen open: dan is 10 april er ook
PER_SEASON, DRY_PER_SEASON = 100, 10
WET_SHARE, SHORT_SHARE, THUNDER_HOURS = 0.02, 0.5, 3
SEED = 20261214
UURGEGEVENS = 'https://www.daggegevens.knmi.nl/klimatologie/uurgegevens'


def part_of(day: dt.date) -> str:
    if day >= NEW_FROM:
        return 'nieuw'
    return 'leer' if day <= LEARN_END else 'keuze' if day <= CHOOSE_END else 'toets'


def new_days(today: dt.date | None = None) -> list[dt.date]:
    """De nieuwe dagen: elke radardag vanaf NEW_FROM tot en met eergisteren (het dagbestand van de radar komt de dag
    erna rond 10 UTC). Alle dagen, zonder keuze: zo kan niemand achteraf de dagen uitzoeken waarop een methode wint."""
    last = (today or dt.date.today()) - dt.timedelta(days=2)
    return [NEW_FROM + dt.timedelta(days=i) for i in range((last - NEW_FROM).days + 1)]


def hourly_obs(last_day: dt.date) -> dict:
    """{einde van het uur (UTC, naief): {station: (RH, DR, O)}} uit de uurgegevens van het KNMI, per maand bewaard in
    backend/data/onderzoek/uurgegevens. RH in 0,1 mm (-1 = minder dan 0,05 mm), DR in 0,1 uur, O = onweer (0/1)."""
    import json
    import urllib.parse
    import urllib.request
    folder = os.path.join(settings().data_dir, 'onderzoek', 'uurgegevens')
    os.makedirs(folder, exist_ok=True)
    out = {}
    m = FIRST_DAY.replace(day=1)
    while m <= last_day:
        nxt = (m.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
        path = os.path.join(folder, f'{m:%Y%m}.json')
        if not os.path.exists(path):
            body = urllib.parse.urlencode({'stns': 'ALL', 'start': f'{m:%Y%m%d}01', 'end': f'{nxt - dt.timedelta(days=1):%Y%m%d}24',
                                           'vars': 'RH:DR:O:R', 'fmt': 'json'}).encode()
            req = urllib.request.Request(UURGEGEVENS, data=body, headers={'User-Agent': 'regen-onderzoek/0.1'})
            with urllib.request.urlopen(req, timeout=300) as r, open(path + '.part', 'wb') as f:
                f.write(r.read())
            os.replace(path + '.part', path)
            time.sleep(2)
        with open(path, encoding='utf-8') as f:
            for r in json.load(f):
                if r.get('RH') is not None:
                    end = dt.datetime.fromisoformat(r['date'][:10]) + dt.timedelta(hours=r['hour'])
                    out.setdefault(end, {})[r['station_code']] = (r['RH'], r.get('DR'), r.get('O'))
        m = nxt
    return out


def day_features(obs: dict, day: dt.date) -> dict | None:
    """Kenmerken van een radardag (uren die eindigen op 09 UTC van de dag tot en met 08 UTC de dag erna); None als er
    een uur is met minder dan 25 stations.
    nat     aandeel natte stationsuren (minstens 0,1 mm)
    kort    van de natte stationsuren het aandeel met hoogstens een half uur regen: hoog bij buien, laag bij
            aaneengesloten regen (1 december 2026, een front: 0,21; 10 december 2026, buien: 0,59)
    onweer  aantal stationsuren met onweer
    begin   droog in de eerste 4 uur (minder dan 0,5 % nat) en daarna minstens 3 % nat: regen die opkomt"""
    hours = [dt.datetime(day.year, day.month, day.day, 8) + dt.timedelta(hours=h) for h in range(1, 25)]
    if any(len(obs.get(h, {})) < 25 for h in hours):
        return None
    vals = [v for h in hours for v in obs[h].values()]
    wet = [v for v in vals if v[0] >= 1]
    per_hour = [np.mean([v[0] >= 1 for v in obs[h].values()]) for h in hours]
    return {'nat': len(wet) / len(vals), 'kort': float(np.mean([v[1] is not None and v[1] <= 5 for v in wet])) if wet else 0.0,
            'onweer': sum(1 for v in vals if v[2] == 1),
            'begin': bool(np.mean(per_hour[:4]) < 0.005 and np.mean(per_hour[4:]) >= 0.03)}


def kind_of(f: dict) -> str:
    if f['nat'] < WET_SHARE:
        return 'droog'
    return 'buiig' if f['kort'] >= SHORT_SHARE or f['onweer'] >= THUNDER_HOURS else 'aaneengesloten'


def kies(again: bool = False) -> None:
    """Kies de steekproef, gelaagd naar halfjaar (zomer april-september) en soort dag, met een vast zaadje, en schrijf
    hem naar verificatie/nowcast/steekproef.csv. Per halfjaar 100 dagen: 10 droge en 90 natte, gelijk verdeeld over
    buiig en aaneengesloten; heeft een soort te weinig dagen, dan krijgt de andere de rest. De dagen van de leer- en
    keuzeperiode komen eerst (in willekeurige volgorde), dan die van de toetsperiode."""
    if os.path.exists(SAMPLE) and not again:
        sys.exit(f'{SAMPLE} bestaat al; de steekproef ligt vast (opnieuw kiezen met --opnieuw)')
    last = dt.date.today() - dt.timedelta(days=1)
    obs = hourly_obs(last)
    days = {}
    d = FIRST_DAY
    while d < last:
        f = day_features(obs, d)
        if f and d not in SEEN:
            days[d] = {**f, 'soort': kind_of(f), 'seizoen': 'zomer' if 4 <= d.month <= 9 else 'winter', 'deel': part_of(d)}
        d += dt.timedelta(days=1)
    rng = np.random.default_rng(SEED)
    chosen = []
    for season in ('zomer', 'winter'):
        pool = {k: sorted(x for x, f in days.items() if f['seizoen'] == season and f['soort'] == k) for k in ('droog', 'buiig', 'aaneengesloten')}
        n_dry = min(DRY_PER_SEASON, len(pool['droog']))
        wet = PER_SEASON - n_dry
        n_a = min(len(pool['aaneengesloten']), wet // 2)
        n_b = min(len(pool['buiig']), wet - n_a)
        n_a = min(len(pool['aaneengesloten']), wet - n_b)
        for k, n in (('droog', n_dry), ('buiig', n_b), ('aaneengesloten', n_a)):
            idx = rng.choice(len(pool[k]), size=n, replace=False)
            chosen += [pool[k][i] for i in sorted(idx)]
        print(f'{season}: {len(pool["droog"])} droog, {len(pool["buiig"])} buiig, {len(pool["aaneengesloten"])} aaneengesloten beschikbaar;'
              f' gekozen {n_dry}, {n_b}, {n_a}')
    first = [x for x in chosen if days[x]['deel'] != 'toets']
    last_ = [x for x in chosen if days[x]['deel'] == 'toets']
    order = [first[i] for i in rng.permutation(len(first))] + [last_[i] for i in rng.permutation(len(last_))]
    os.makedirs(os.path.dirname(SAMPLE), exist_ok=True)
    with open(SAMPLE, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('volgorde,dag,deel,seizoen,soort,nat,kort,onweer,begin\n')
        for i, x in enumerate(order, 1):
            f = days[x]
            fh.write(f"{i},{x},{f['deel']},{f['seizoen']},{f['soort']},{f['nat']:.3f},{f['kort']:.2f},{f['onweer']},{int(f['begin'])}\n")
    parts = {p: sum(days[x]['deel'] == p for x in order) for p in ('leer', 'keuze', 'toets')}
    print(f'{len(order)} dagen uit {len(days)} ({min(days)} tot en met {max(days)}): {parts}; regen die opkomt: '
          f'{sum(days[x]["begin"] for x in order)}. Geschreven: {SAMPLE}')


def read_sample() -> list[dict]:
    with open(SAMPLE, encoding='utf-8') as fh:
        head = fh.readline().strip().split(',')
        rows = [dict(zip(head, line.strip().split(','))) for line in fh if line.strip()]
    return sorted(rows, key=lambda r: int(r['volgorde']))


# ---------------------------------------------------------------- 's nachts ophalen
FOREVER = dt.datetime(9999, 1, 1)


def in_window(window: str, now: dt.datetime) -> dt.datetime | None:
    """Het einde van het venster (lokale tijd) als `now` erin valt, anders None. '22:00-07:00' loopt over middernacht;
    'altijd' heeft geen einde."""
    if window == 'altijd':
        return FOREVER
    a, b = (dt.time.fromisoformat(x) for x in window.split('-'))
    today = now.date()
    for start_day in (today - dt.timedelta(days=1), today):
        start = dt.datetime.combine(start_day, a)
        end = dt.datetime.combine(start_day + dt.timedelta(days=1) if b <= a else start_day, b)
        if start <= now < end:
            return end
    return None


def nacht(window: str, max_days: int | None = None) -> None:
    """Haal de dagen van de steekproef op die er nog niet zijn, in de volgorde van de steekproef, en daarna de nieuwe
    dagen (elke dag vanaf NEW_FROM, naar de map nieuw), zolang het venster duurt. Begint geen dag meer als er minder dan
    15 minuten over zijn. Na 3 mislukte pogingen slaat het een dag over; na 2 mislukte dagen op rij stopt het voor nu.
    Is alles er, dan stopt het zonder iets te schrijven (de geplande taak start elk half uur). Zolang het loopt mag
    Windows niet uit zichzelf gaan slapen; de klep dicht doen kan wel, dan pauzeert het. Logboek:
    backend/data/onderzoek/nowcast/ophalen.log."""
    import json
    os.makedirs(out_dir(), exist_ok=True)
    log = open(os.path.join(out_dir(), 'ophalen.log'), 'a', encoding='utf-8', buffering=1)
    sys.stdout = sys.stderr = log
    stamp = lambda: dt.datetime.now().strftime('%Y-%m-%d %H:%M')  # noqa: E731
    lock = open(os.path.join(out_dir(), 'ophalen.lock'), 'w')
    try:
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print(f'{stamp()} er loopt al een ophaalrun; deze stopt')
        return
    end = in_window(window, dt.datetime.now())
    if end is None:
        print(f'{stamp()} buiten het venster {window}; niets gedaan')
        return
    fails_path = os.path.join(out_dir(), 'mislukt.json')
    fails = json.load(open(fails_path, encoding='utf-8')) if os.path.exists(fails_path) else {}
    raw = os.path.join(settings().data_dir, 'onderzoek', 'kdp')

    def clean():   # ook de halve downloads (.part-...), die glob zonder include_hidden overslaat
        for leftover in glob.glob(os.path.join(raw, '*'), include_hidden=True):
            os.remove(leftover)

    sample = read_sample()
    todo = [r for r in sample if not os.path.exists(os.path.join(out_dir(), r['dag'] + '.npz')) and fails.get(r['dag'], 0) < 3]
    # daarna de nieuwe dagen (zie new_days): een dag waarvan het dagbestand er nog niet was, wacht zes uur ('wacht <dag>')
    fresh = [d for d in new_days() if not os.path.exists(day_file(d)) and fails.get(d.isoformat(), 0) < 3
             and fails.get('wacht ' + d.isoformat(), 0) < time.time()]
    if not todo and not fresh:
        return
    clean()   # van een run die halverwege stopte
    until = 'zonder eindtijd' if end == FOREVER else f'venster tot {end:%H:%M}'
    print(f'{stamp()} start: {len(sample) - len(todo)} van {len(sample)} dagen van de steekproef zijn er, {len(todo)} te gaan; '
          f'{len(fresh)} nieuwe dagen te gaan; {until}', flush=True)
    if os.name == 'nt':   # niet uit zichzelf gaan slapen zolang dit proces loopt (ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
    client = PacedClient(settings().api_key, timeout=300)
    jobs = [(dt.date.fromisoformat(r['dag']), f'{r["deel"]}, {r["seizoen"]}, {r["soort"]}') for r in todo] + [(d, 'nieuw') for d in fresh]
    done = failed_in_row = 0
    for day, label in jobs:
        if dt.datetime.now() > end - dt.timedelta(minutes=15) or (max_days and done >= max_days):
            break
        key = day.isoformat()
        print(f'{stamp()} {day} ({label})', flush=True)
        try:
            if label == 'nieuw' and (dt.date.today() - day).days <= 7 and day_tar(client, day) is None:
                # het KNMI is laat met het dagbestand: geen mislukking, later opnieuw
                print(f'{stamp()} {day}: het dagbestand van de radar is er nog niet; over zes uur opnieuw', flush=True)
                fails['wacht ' + key] = int(time.time()) + 6 * 3600
                with open(fails_path, 'w', encoding='utf-8') as fh:
                    json.dump(fails, fh)
                continue
            ok = haal(day, client) is not None
        except Exception as e:  # noqa: BLE001 - een dag mag de nacht niet stoppen
            print(f'{stamp()} {day} mislukt: {e!r}', flush=True)
            ok = False
        if ok:
            done += 1
            failed_in_row = 0
            fails.pop(key, None)
            fails.pop('wacht ' + key, None)
        else:
            failed_in_row += 1
            fails[key] = fails.get(key, 0) + 1
        clean()
        with open(fails_path, 'w', encoding='utf-8') as fh:
            json.dump(fails, fh)
        if failed_in_row >= 2:
            print(f'{stamp()} twee dagen op rij mislukt; stop voor nu', flush=True)
            break
    left = sum(1 for r in sample if not os.path.exists(os.path.join(out_dir(), r['dag'] + '.npz')))
    left_new = sum(1 for d in new_days() if not os.path.exists(day_file(d)))
    print(f'{stamp()} klaar voor nu: {done} dagen opgehaald, nog {left} van {len(sample)} van de steekproef en {left_new} nieuwe dagen te gaan',
          flush=True)


def day_counts(d, thr: float) -> np.ndarray:
    """(methode, vak van minuten, 3): raak, gemist en vals alarm op de stations voor één dag."""
    ok = d['ok']
    o = d['o_pt'][ok]
    n_l = o.shape[1]
    fc = [np.repeat(d['p_pt'][ok][:, None], n_l, 1), d['f_pt'][ok], d['b_pt'][ok][:, 0], np.nanmean(d['b_pt'][ok], 1)]
    out = np.zeros((len(METHODS), len(BUCKETS), 3))
    for b, (lo, hi) in enumerate(BUCKETS):
        sel = (d['leads'] >= lo) & (d['leads'] <= hi)
        ob = o[:, sel]
        for m, f in enumerate(fc):
            f = f[:, sel]
            g = np.isfinite(ob) & np.isfinite(f)
            out[m, b] = [((f >= thr) & (ob >= thr) & g).sum(), ((f < thr) & (ob >= thr) & g).sum(), ((f >= thr) & (ob < thr) & g).sum()]
    return out


def uncertainty(days: list, n_boot: int = 2000) -> None:
    """Hoe zeker zijn de verschillen met de radarverwachting? De dagen worden met teruglegging opnieuw getrokken
    (bootstrap over dagen: uitgiften en stations van één dag hangen samen, dagen nauwelijks), en per trekking wordt de
    score over alle getrokken dagen samen berekend. Daarnaast: op hoeveel dagen was een methode beter."""
    rng = np.random.default_rng(1)
    csi = lambda c: c[..., 0] / np.maximum(c.sum(-1), 1)  # noqa: E731
    n = len(days)
    for thr in (0.1, 1.0):
        per = np.stack([day_counts(d, thr) for d in days])            # (dag, methode, vak, 3)
        wet = per[:, 1, :, :2].sum(-1)                                 # gemeten nat per dag en vak
        idx = rng.integers(0, n, (n_boot, n))
        boot = csi(per[idx].sum(1))                                    # (trekking, methode, vak)
        base = csi(per.sum(0))
        print(f'\nOnzekerheid, CSI op de stations bij {thr} mm/u: verschil met de radarverwachting, met 90 %-interval '
              f'(bootstrap over {n} dagen); en op hoeveel natte dagen de methode hoger scoorde dan de radarverwachting')
        print('  minuten   radar   ' + ''.join(f'{m:<30}' for m in METHODS if m != 'radar'))
        for b, (lo, hi) in enumerate(BUCKETS):
            line = f'  {lo:3d}-{hi:3d}   {base[1, b]:5.2f}   '
            days_wet = wet[:, b] >= 10
            for m, name in enumerate(METHODS):
                if name == 'radar':
                    continue
                diff = boot[:, m, b] - boot[:, 1, b]
                lo_, hi_ = np.percentile(diff, [5, 95])
                daily = csi(per[days_wet, m, b]) - csi(per[days_wet, 1, b])
                line += f'{base[m, b] - base[1, b]:+5.2f} [{lo_:+.2f} {hi_:+.2f}] {int((daily > 0).sum()):2d}/{int(days_wet.sum()):<2d}   '
            print(line)
    fss = np.stack([np.nansum(d['fss'][d['ok']], 0) for d in days])   # (dag, methode, minuten, drempel, schaal, 3)
    idx = rng.integers(0, n, (n_boot, n))
    tot = fss[idx].sum(1)
    val = 1 - tot[..., 0] / (tot[..., 1] + tot[..., 2])
    base_t = fss.sum(0)
    base = 1 - base_t[..., 0] / (base_t[..., 1] + base_t[..., 2])
    ml = days[0]['map_leads']
    print('\nOnzekerheid, FSS op de kaart bij 0,1 mm/u en 5 km: verschil met de radarverwachting, met 90 %-interval')
    print('  minuten   radar   ' + ''.join(f'{m:<22}' for m in METHODS if m != 'radar'))
    for li, lead in enumerate(ml):
        line = f'  {int(lead):6d}    {base[1, li, 0, 1]:5.2f}   '
        for m, name in enumerate(METHODS):
            if name == 'radar':
                continue
            diff = val[:, m, li, 0, 1] - val[:, 1, li, 0, 1]
            lo_, hi_ = np.nanpercentile(diff, [5, 95])
            line += f'{base[m, li, 0, 1] - base[1, li, 0, 1]:+5.2f} [{lo_:+.2f} {hi_:+.2f}]    '
        print(line)


LAT = os.path.join(REPO, 'verificatie', 'nowcast', 'lat.md')
LAT2 = os.path.join(REPO, 'verificatie', 'nowcast', 'lat2.md')


def open_test_period() -> None:
    """De toetsperiode gaat pas open als vastligt wanneer een methode wint. Zonder dat bestand kiezen we de lat
    achteraf op wat haalbaar lijkt (kritische beoordeling van 15 december 2026, punt K8)."""
    if not os.path.exists(LAT):
        sys.exit('De toetsperiode blijft dicht. Leg eerst vast wanneer een methode wint, in verificatie/nowcast/lat.md '
                 '(een besluit van Ima). Daarna telt --toets de toetsdagen mee.')


def open_new_days() -> None:
    """De nieuwe dagen (vanaf 12 december 2026) zijn voor de tweede toets van het model en voor de toets van een later
    model, zoals een neuraal netwerk. Ze blijven dicht tot daarvoor een eigen lat vastligt (de eerste lat opent ze niet),
    en volgens die lat (bevestigd op 20 december 2026) tot de laatste dag van de toets er is: niemand kijkt ernaar, ook
    niet naar de KNMI-nowcast op die dagen."""
    if not os.path.exists(LAT2):
        sys.exit('De nieuwe dagen blijven dicht. Leg eerst de lat van de tweede toets vast in verificatie/nowcast/lat2.md '
                 '(een besluit van Ima).')
    if dt.date.today() < NEW_OPEN:
        sys.exit(f'De nieuwe dagen blijven dicht tot {NEW_OPEN} (verificatie/nowcast/lat2.md): de tweede toets loopt tot en '
                 f'met {NEW_LAST}, en tot dan kijkt niemand naar die dagen.')


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('wat', choices=['kies', 'nacht', 'ophalen', 'haal', 'score'])
    ap.add_argument('dagen', nargs='*')
    ap.add_argument('--bewaar', action='store_true', help='de opgehaalde bestanden niet weggooien')
    ap.add_argument('--uren', help='alleen deze uitgifte-uren (UTC), bijvoorbeeld 18,19: een proef, naar de map proef')
    ap.add_argument('--venster', default='22:00-07:00', help="nacht/ophalen: alleen binnen deze lokale tijden ophalen, of 'altijd'")
    ap.add_argument('--max-dagen', type=int, help='nacht: hoogstens zoveel dagen')
    ap.add_argument('--opnieuw', action='store_true', help='kies: een bestaande steekproef vervangen')
    ap.add_argument('--toets', action='store_true', help='score: ook de dagen van de toetsperiode')
    ap.add_argument('--soort', help='score: alleen deze soort dag (buiig, aaneengesloten, droog)')
    ap.add_argument('--seizoen', help='score: alleen dit halfjaar (zomer, winter)')
    a = ap.parse_args()
    if a.wat == 'kies':
        kies(a.opnieuw)
    elif a.wat in ('nacht', 'ophalen'):
        nacht(a.venster, a.max_dagen)
    elif a.wat == 'haal':
        client = PacedClient(settings().api_key, timeout=300)
        for d in a.dagen:
            haal(dt.date.fromisoformat(d), client, a.bewaar, [int(h) for h in a.uren.split(',')] if a.uren else None)
    else:
        if a.toets:
            open_test_period()
        if a.dagen:
            paths = [d if d.endswith('.npz') else day_file(dt.date.fromisoformat(d)) for d in a.dagen]
            for q in paths:      # ook een toetsdag bij naam vraagt om --toets en een vastgelegde lat
                try:
                    part = part_of(dt.date.fromisoformat(os.path.basename(q)[:10]))
                except ValueError:
                    part = 'nieuw' if os.path.basename(os.path.dirname(os.path.abspath(q))) == 'nieuw' else ''
                if part == 'nieuw':
                    open_new_days()
                if part == 'toets' and not a.toets:
                    sys.exit(f'{os.path.basename(q)[:10]} ligt in de toetsperiode: die telt alleen mee met --toets.')
        else:
            rows = [r for r in read_sample() if (a.toets or r['deel'] != 'toets') and (not a.soort or r['soort'] == a.soort)
                    and (not a.seizoen or r['seizoen'] == a.seizoen)]
            paths = [os.path.join(out_dir(), r['dag'] + '.npz') for r in rows]
            paths = [p for p in paths if os.path.exists(p)]
            print(f'steekproef: {len(paths)} van {len(rows)} dagen opgehaald' + ('' if a.toets else ' (zonder de toetsperiode)')
                  + (f', soort {a.soort}' if a.soort else '') + (f', {a.seizoen}' if a.seizoen else ''))
        if not paths:
            sys.exit('nog geen dagen opgehaald')
        score(paths)


if __name__ == '__main__':
    main()
