"""Meet de radarverwachting en de mengverwachting van het KNMI tegen de gemeten radar.

Fase 1 van het onderzoek naar een betere regenverwachting voor de komende twee uur (14 december 2026).

    python -I backend/tools/meet_nowcast.py haal 2026-12-10 [meer dagen]   # ophalen en uitlezen
    python -I backend/tools/meet_nowcast.py score [dagen]                  # tellen; zonder dagen: alles wat er is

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
wacht tussen de bestanden en langer na een weigering."""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import io
import math
import os
import sqlite3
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
from regen_backend.radar import read_nowcast, read_rtcor  # noqa: E402

UTC = dt.timezone.utc
LEADS = list(range(5, 125, 5))                    # minuten vooruit
MAP_LEADS = [15, 30, 60, 90, 120]                 # voor de kaartscores
THRESHOLDS = [0.1, 1.0, 5.0]                      # mm/u
SCALES = [1, 5, 15, 45]                           # breedte van het venster in cellen (±km)
METHODS = ['blijft', 'radar', 'lid', 'gemidd']
PAUSE = 1.5                                       # seconden tussen twee bestanden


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
        """Een veld op het radarrooster (NaN = geen meting) naar het gemeenschappelijke rooster."""
        return np.where(self.inside, field[self.rows, self.cols], np.nan).astype(np.float32)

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


def read_day_radar(tar_path: str):
    """{einde: veld in mm/u op het radarrooster (NaN = geen meting)} uit een dagbestand, en het radarrooster."""
    fields, grid = {}, None
    with tarfile.open(tar_path) as tf:
        for ti in tf:
            if not ti.isfile() or not ti.name.endswith('.h5'):
                continue
            img = read_rtcor(io.BytesIO(tf.extractfile(ti).read()), os.path.basename(ti.name))
            grid = img.grid
            mmh = img.centi_mm.astype(np.float32) * 0.12
            mmh[img.bad] = np.nan
            fields[img.end] = mmh
    return fields, grid


def haal(day: dt.date, client: OpenDataClient, keep_raw: bool = False, hours: list[int] | None = None) -> str | None:
    # met --uren (een proef met een paar uitgiften) gaat de uitkomst naar de map proef, buiten de telling
    target = os.path.join(out_dir(), *(['proef'] if hours else []), f'{day:%Y-%m-%d}.npz')
    if os.path.exists(target):
        print(f'{day}: is er al')
        return target
    raw = os.path.join(settings().data_dir, 'onderzoek', 'kdp')
    os.makedirs(os.path.dirname(target), exist_ok=True)
    start = dt.datetime(day.year, day.month, day.day, 8, tzinfo=UTC)
    # het dagbestand: de naam begint met de dag (oude namen zonder T, nieuwe met)
    names = client.after('nl_rdr_data_rtcor_5m_tar', '1.0', f'RAD25_OPER_R___TARRRT__L2__{day:%Y%m%d}', 1)
    if not names or f'{day:%Y%m%d}' not in names[0].split('__')[-1][:9]:
        print(f'{day}: geen dagbestand van de radar ({names})')
        return None
    t0 = time.time()
    tar_path = fetch(client, 'nl_rdr_data_rtcor_5m_tar', '1.0', names[0], raw)
    truth, rgrid = read_day_radar(tar_path)
    print(f'{day}: {len(truth)} gemeten beelden uit {names[0]} ({os.path.getsize(tar_path) / 1e6:.0f} MB)', flush=True)
    sts = stations()
    issues = [start + dt.timedelta(hours=h) for h in range(23)]
    n_i, n_l, n_s = len(issues), len(LEADS), len(sts)
    nan = lambda *shape: np.full(shape, np.nan, np.float32)  # noqa: E731
    o_pt, o_box, f_pt, f_box, l_box = nan(n_i, n_l, n_s), nan(n_i, n_l, n_s), nan(n_i, n_l, n_s), nan(n_i, n_l, n_s), nan(n_i, n_l, n_s)
    p_pt, p_box, b_pt = nan(n_i, n_s), nan(n_i, n_s), nan(n_i, 20, n_l, n_s)
    fss = np.full((n_i, len(METHODS), len(MAP_LEADS), len(THRESHOLDS), len(SCALES), 3), np.nan)
    area = np.full((n_i, len(METHODS) + 1, len(MAP_LEADS), len(THRESHOLDS)), np.nan)   # laatste: gemeten
    ok = np.zeros(n_i, bool)
    common, cells = None, None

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
        except Exception as e:  # noqa: BLE001
            print(f'  {stamp}: overgeslagen ({e})', flush=True)
            continue
        fm = read_nowcast(fm_path)
        with h5py.File(ens_path, 'r') as f:
            # Het proefproduct veranderde tussen 1 en 10 december 2026 van vorm: eerst `precip_intensity` in mm/u met
            # `lat` en `lon`, daarna `precip_accum` in mm per 5 minuten met `latitude` en `longitude`. Zelfde rooster.
            if common is None:
                common = Common(f['latitude' if 'latitude' in f else 'lat'][:], f['longitude' if 'longitude' in f else 'lon'][:], rgrid)
                cells = [common.cell(s[2], s[3]) for s in sts]
            acc, per_hour = (f['precip_accum'], 12.0) if 'precip_accum' in f else (f['precip_intensity'], 1.0)
            fill = int(np.asarray(acc.attrs['_FillValue']).ravel()[0])
            scale = float(np.asarray(acc.attrs['scale_factor']).ravel()[0]) * per_hour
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
    a = np.nansum(area, 0)   # (methode + gemeten, minuten, drempel)
    print('\nNat oppervlak op de kaart: verwacht gedeeld door gemeten (1 = evenveel; lager = de kaart loopt leeg)')
    print('  minuten  drempel  ' + ''.join(f'{m:>8}' for m in METHODS) + '   gemeten km2 per beeld')
    for li, lead in enumerate(ml):
        for t, thr in enumerate(thrs):
            n_img = np.isfinite(area[:, -1, li, t]).sum()
            print(f'  {int(lead):6d}  {thr:6.1f}   ' + ''.join(f'{a[m, li, t] / a[-1, li, t] if a[-1, li, t] else float("nan"):8.2f}' for m in range(len(METHODS)))
                  + f'   {a[-1, li, t] / max(n_img, 1):10.0f}')


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('wat', choices=['haal', 'score'])
    ap.add_argument('dagen', nargs='*')
    ap.add_argument('--bewaar', action='store_true', help='de opgehaalde bestanden niet weggooien')
    ap.add_argument('--uren', help='alleen deze uitgifte-uren (UTC), bijvoorbeeld 18,19: een proef, naar de map proef')
    a = ap.parse_args()
    if a.wat == 'haal':
        client = OpenDataClient(settings().api_key, timeout=300)
        for d in a.dagen:
            haal(dt.date.fromisoformat(d), client, a.bewaar, [int(h) for h in a.uren.split(',')] if a.uren else None)
    else:
        paths = [d if d.endswith('.npz') else os.path.join(out_dir(), d + '.npz') for d in a.dagen] or sorted(glob.glob(os.path.join(out_dir(), '*.npz')))
        if not paths:
            sys.exit('nog geen dagen opgehaald')
        score(paths)


if __name__ == '__main__':
    main()
