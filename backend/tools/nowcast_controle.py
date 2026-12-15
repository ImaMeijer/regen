"""Vaste controle van het archief voor het eigen model, voordat er iets mee gerekend wordt (fase B, 15 december 2026).

    python backend/tools/nowcast_controle.py radar 202106 202107      # maanden of jaren (JJJJ, JJJJMM); niets = alles
    python backend/tools/nowcast_controle.py harmonie 202106 202107

Aanleiding: de tijd per radarbeeld bleek in de oude jaren niet te kloppen, en dat is bij toeval gevonden. Elke dag en
elke run krijgt daarom een regel in <data>/onderzoek/archief/controle-radar.csv of controle-harmonie.csv, en wat
afwijkt staat in de kolom `let_op`. De kenmerken (nowcast_kenmerken.py) lezen die lijst en slaan over wat niet deugt.

Radar, per dag:
- versie 2, 288 beelden, tijden oplopend op 5 minuten van 08:05 tot 08:00 de dag erna; gaten worden genoemd;
- de hoogste waarde (meer dan 50 mm in 5 minuten is een storing) en het deel zonder meting;
- beelden die verdacht leeg zijn: bijna droog terwijl de beelden ervoor en erna duidelijk nat zijn. Tot en met januari
  2023 is "geen meting" in de bestanden 0, dus een uitgevallen radar ziet er daar uit als droog weer;
- hoeveel beelden laat afkwamen en welke producten erin zitten.

HARMONIE, per run: de uren, de velden en hun vorm, waarden binnen grenzen, sommen die niet dalen met de tijd (meer dan
de afronding)."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import glob
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))
import nowcast_archief as na  # noqa: E402
import nowcast_harmonie as nh  # noqa: E402

UTC = dt.timezone.utc
STORING = 5000          # honderdsten mm per 5 minuten: 50 mm, zoals radar.read_rtcor
RADAR_COLS = ['dag', 'versie', 'beelden', 'gaten', 'max_mm', 'boven_50mm', 'geen_meting', 'nat', 'verdacht_leeg', 'laat',
              'producten', 'let_op']
# grenzen per veld (laagste, hoogste) waarbuiten een run een aantekening krijgt
LIMITS = {'temperatuur': (220.0, 335.0), 'dauwpunt': (200.0, 310.0), 'druk': (85000.0, 106500.0), 'vocht': (0.0, 1.01),
          'bewolking': (0.0, 1.01), 'wind': (-90.0, 90.0), 'windstoot': (-90.0, 90.0), 'menglaag': (0.0, 6000.0),
          'neerslag': (0.0, 400.0), 'regen': (0.0, 400.0), 'sneeuw': (0.0, 400.0), 'korrelhagel': (0.0, 400.0),
          'zicht': (0.0, 100001.0), 'land': (0.0, 1.0)}
ACCUMULATED = ('neerslag_som', 'regen_som', 'sneeuw_som', 'korrelhagel_som', 'zon_som')
QUANTUM = {f[0]: f[3] for f in nh.FIELDS}


def check_radar_day(path: str) -> dict:
    day = os.path.basename(path)[:8]
    out = {'dag': day, 'let_op': []}
    try:
        with np.load(path) as z:
            meta = json.loads(str(z['meta']))
            out['versie'] = meta.get('versie', 0)
            if out['versie'] < 2:
                out['let_op'].append('oude versie')
                return finish(out)
            r, t, t1, p = z['r'], z['t'], z['t1'], z['p']
    except Exception as e:  # noqa: BLE001
        out['let_op'].append(f'niet te lezen: {e!r}')
        return finish(out)
    d = dt.datetime.strptime(day, '%Y%m%d').replace(tzinfo=UTC)
    first = int((d + dt.timedelta(hours=8, minutes=5)).timestamp())
    expected = first + 300 * np.arange(288)
    out['beelden'] = len(t)
    if (t % 300 != 0).any() or (np.diff(t) <= 0).any() or not np.isin(t, expected).all():
        out['let_op'].append('tijden niet op het rooster van de dag')
    missing = np.setdiff1d(expected, t)
    out['gaten'] = len(missing)
    if len(missing):
        out['let_op'].append(f'{len(missing)} beelden ontbreken')
    valid = r != na.MISSING
    vals = np.where(valid, r, 0)
    out['max_mm'] = round(float(vals.max()) / 100, 2)
    out['boven_50mm'] = int((vals > STORING).sum())
    if out['boven_50mm']:
        out['let_op'].append(f'{out["boven_50mm"]} cellen boven 50 mm per 5 min')
    nodata = 1 - valid.reshape(len(r), -1).mean(1)
    out['geen_meting'] = round(float(nodata.mean()), 4)
    if nodata.max() - nodata.min() > 0.05:
        out['let_op'].append(f'bereik wisselt ({nodata.min():.2f} tot {nodata.max():.2f} zonder meting)')
    wet = ((vals >= 1) & valid).reshape(len(r), -1).sum(1) / np.maximum(valid.reshape(len(r), -1).sum(1), 1)
    out['nat'] = round(float(wet.mean()), 4)
    # verdacht leeg: de buren (beeld ervoor en erna) zijn allebei minstens 2 % nat, dit beeld minder dan een vijfde ervan
    empty = [i for i in range(1, len(t) - 1) if t[i + 1] - t[i - 1] == 600 and min(wet[i - 1], wet[i + 1]) >= 0.02
             and wet[i] < 0.2 * min(wet[i - 1], wet[i + 1])]
    out['verdacht_leeg'] = len(empty)
    if empty:
        out['let_op'].append('verdacht leeg: ' + ' '.join(dt.datetime.fromtimestamp(int(t[i]), UTC).strftime('%H:%M') for i in empty[:6]))
    out['laat'] = int((np.abs(t1 - t) > 60).sum())
    out['producten'] = ' '.join(f'{n}:{c}' for n, c in zip(meta.get('producten', []), np.bincount(p, minlength=len(meta.get('producten', [])))))
    if meta.get('zonder_ijking'):
        out['let_op'].append(f'{len(meta["zonder_ijking"])} zonder ijking overgeslagen')
    if meta.get('afwijkend_rooster'):
        out['let_op'].append(f'{len(meta["afwijkend_rooster"])} met een ander rooster')
    return finish(out)


def finish(out: dict) -> dict:
    out['let_op'] = '; '.join(out['let_op'])
    return out


def check_run(path: str) -> dict:
    out = {'run': os.path.basename(path)[:10], 'reeks': os.path.basename(os.path.dirname(os.path.dirname(path))), 'let_op': []}
    try:
        meta, d = nh.lees(path)
    except Exception as e:  # noqa: BLE001
        out['let_op'].append(f'niet te lezen: {e!r}')
        return finish(out)
    hours = meta['uren']
    out['uren'] = f'{hours[0]}-{hours[-1]}' if hours == list(range(hours[0], hours[-1] + 1)) else ' '.join(map(str, hours))
    synoptic = int(out['run'][8:]) % 6 == 0
    want = list(nh.STEPS_LONG) if (out['reeks'] == 'herberekening' or synoptic) else list(nh.STEPS_SHORT)
    if hours != want:
        out['let_op'].append(f'uren {out["uren"]}, verwacht {want[0]}-{want[-1]}')
    names = [f[0] for f in nh.FIELDS] + [f[0] for f in nh.STATIC]
    absent = [n for n in names if n not in d]
    if absent:
        out['let_op'].append('ontbreekt: ' + ' '.join(absent))
    out['velden'] = len(d)
    full, half = (307, 288), (153, 144)
    for name, a in d.items():
        shape = a.shape[-2:]
        if shape != (full if name in nh.FULL else half):
            out['let_op'].append(f'{name}: vorm {a.shape}')
        if a.ndim == 3 and a.shape[0] != len(hours):
            out['let_op'].append(f'{name}: {a.shape[0]} uren')
        nan = float(np.isnan(a).mean())
        if nan > 0 and name != 'wolkenbasis':
            out['let_op'].append(f'{name}: {nan:.3f} ontbreekt')
        key = name.split('_')[0]
        if key in LIMITS and np.isfinite(a).any():
            lo, hi = LIMITS[key]
            if np.nanmin(a) < lo or np.nanmax(a) > hi:
                out['let_op'].append(f'{name}: {np.nanmin(a):.4g} tot {np.nanmax(a):.4g}')
    for name in ACCUMULATED:
        # een stap van één kwantum is afronding (elk uur is apart ingepakt); meer is een echte sprong. Gezien in 2 van de 604
        # runs van 2021 (18 juni 18 UTC, 23 juni 06 UTC), ook in het bestand van het KNMI zelf: het uur ervoor en erna
        # komen daar kennelijk uit twee doorrekeningen. Wie uurwaarden maakt uit de som, moet negatieve waarden op 0 zetten.
        if name in d and d[name].shape[0] > 1:
            drop = np.diff(d[name], axis=0) < -1.5 * QUANTUM[name]
            if drop.any():
                out['let_op'].append(f'{name} daalt in {int(drop.sum())} cellen')
    out['neerslag_max'] = round(float(np.nanmax(d['neerslag_som'])), 2) if 'neerslag_som' in d else ''
    out['MB'] = round(os.path.getsize(path) / 1e6, 1)
    return finish(out)


def select(paths: list[str], keys: list[str], name_of) -> list[str]:
    return [p for p in paths if not keys or any(name_of(p).startswith(k) for k in keys)]


def run(kind: str, keys: list[str], workers: int) -> None:
    if kind == 'radar':
        paths = select(sorted(glob.glob(os.path.join(na.root(), 'radar', '20*', '*.npz'))), keys, lambda p: os.path.basename(p))
        fn, cols, key, target = check_radar_day, RADAR_COLS, 'dag', 'controle-radar.csv'
    else:
        paths = select(sorted(glob.glob(os.path.join(na.root(), 'harmonie', '*', '*', '*.npz'))), keys, lambda p: os.path.basename(p))
        fn, cols, key, target = check_run, ['run', 'reeks', 'uren', 'velden', 'neerslag_max', 'MB', 'let_op'], 'run', 'controle-harmonie.csv'
    with ProcessPoolExecutor(workers) as ex:
        rows = list(ex.map(fn, paths, chunksize=4))
    target = os.path.join(na.root(), target)
    old = {}
    if os.path.exists(target):
        with open(target, encoding='utf-8', newline='') as fh:
            old = {(r.get('reeks', ''), r[key]): r for r in csv.DictReader(fh)}
    for r in rows:
        old[(r.get('reeks', ''), r[key])] = r
    with open(target + '.part', 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, cols, extrasaction='ignore')
        w.writeheader()
        for k in sorted(old):
            w.writerow(old[k])
    os.replace(target + '.part', target)
    flagged = [r for r in rows if r['let_op']]
    print(f'{kind}: {len(rows)} nagekeken, {len(flagged)} met een aantekening; lijst in {target}')
    if kind == 'radar' and rows:
        ok = [r for r in rows if r.get('beelden')]
        if ok:
            print(f'  beelden per dag {min(r["beelden"] for r in ok)} tot {max(r["beelden"] for r in ok)}; hoogste waarde {max(r["max_mm"] for r in ok)} mm per 5 min; '
                  f'zonder meting {np.mean([r["geen_meting"] for r in ok]):.3f}; nat {np.mean([r["nat"] for r in ok]):.3f}; laat {sum(r["laat"] for r in ok)} van {sum(r["beelden"] for r in ok)} beelden')
    for r in flagged[:40]:
        print(f'  {r.get("reeks", "")} {r[key]}: {r["let_op"]}')
    if len(flagged) > 40:
        print(f'  ... en {len(flagged) - 40} meer')


def flagged_images() -> dict[str, str]:
    """{dag: aantekening} uit controle-radar.csv, voor wie de radar gebruikt."""
    target = os.path.join(na.root(), 'controle-radar.csv')
    if not os.path.exists(target):
        return {}
    with open(target, encoding='utf-8', newline='') as fh:
        return {r['dag']: r['let_op'] for r in csv.DictReader(fh)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('wat', choices=['radar', 'harmonie'])
    ap.add_argument('welke', nargs='*', help='JJJJ, JJJJMM of JJJJMMDD; niets = alles')
    ap.add_argument('--processen', type=int, default=4)
    a = ap.parse_args()
    run(a.wat, a.welke, a.processen)


if __name__ == '__main__':
    main()
