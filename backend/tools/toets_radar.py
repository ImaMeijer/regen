"""Toets een bewaarde radarverwachting (KNMI en Buienradar) tegen de gemeten radar van het KNMI.

    python -I backend/tools/toets_radar.py verificatie/radar/2026-12-01_2150_amsterdam.json [--schrijf]

De meting is `nl_rdr_data_rtcor_5m` 1.0: per 5 minuten de neerslagsom in mm, met regenmeters bijgesteld, op hetzelfde
rooster van 1 km als de verwachting. Per vakje: de pixel van de plek, en het hoogste van de 3 x 3 pixels eromheen
(regen die er net naast viel). De KNMI-verwachting wordt opnieuw uit het KNMI-bestand gelezen, ook met 3 x 3.
Nat = minstens 0,1 mm/u. KNMI-waarden (meting en verwachting) gaan in stappen van 0,12 mm/u. De sleutel komt uit
backend/.env; de bestanden komen in backend/data/toets/ (niet in git). --schrijf zet de uitkomst onder in
verificatie/radar.md."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys

import h5py
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
from regen_backend.config import settings  # noqa: E402
from regen_backend.knmi import OpenDataClient  # noqa: E402
from regen_backend.radar import read_grid, read_nowcast  # noqa: E402

WET = 0.1
UTC = dt.timezone.utc
NL = dt.timezone(dt.timedelta(hours=1))  # december: wintertijd


def utc(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')).astimezone(UTC)


def measured(path: str, lat: float, lon: float) -> tuple[float | None, float | None]:
    """(mm/u op de pixel, hoogste mm/u in 3 x 3) uit een RTCOR-bestand (image1 = neerslag in mm per 5 minuten)."""
    with h5py.File(path, 'r') as f:
        grid = read_grid(f)
        img = f['image1']
        cal = img['calibration']
        gain, offset = (float(x) for x in cal.attrs['calibration_formulas'].decode().split('=')[1].replace('*PV', '').split('+'))
        bad = {int(np.asarray(cal.attrs['calibration_missing_data']).ravel()[0]), int(np.asarray(cal.attrs['calibration_out_of_image']).ravel()[0])}
        raw = img['image_data'][:]
    mm = raw.astype(np.float32) * gain + offset
    mm[np.isin(raw, list(bad))] = np.nan
    r, c = grid.cell(lat, lon)
    p, box = float(mm[r, c]), mm[r - 1:r + 2, c - 1:c + 2]
    return (None if np.isnan(p) else round(p * 12, 2)), (None if np.all(np.isnan(box)) else round(float(np.nanmax(box)) * 12, 2))


def score(pairs: list[tuple[float, float]]) -> str:
    """pairs: (verwachting, meting) in mm/u -> 'raak x, gemist y, vals alarm z, droog goed w; gem. afwijking ...'"""
    hit = sum(1 for f, o in pairs if f >= WET and o >= WET)
    miss = sum(1 for f, o in pairs if f < WET and o >= WET)
    false = sum(1 for f, o in pairs if f >= WET and o < WET)
    dry = sum(1 for f, o in pairs if f < WET and o < WET)
    mae = sum(abs(f - o) for f, o in pairs) / len(pairs) if pairs else float('nan')
    return f'nat goed {hit}, gemist {miss}, vals alarm {false}, droog goed {dry}; gemiddelde afwijking {mae:.2f} mm/u'


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('snapshot')
    ap.add_argument('--schrijf', action='store_true')
    a = ap.parse_args()
    snap = json.load(open(a.snapshot, encoding='utf-8'))
    lat, lon = snap['lat'], snap['lon']
    issued = utc(snap['knmi_issued_utc'])
    client = OpenDataClient(settings().api_key)
    store = os.path.join(HERE, '..', 'data', 'toets')

    fm = os.path.join(store, snap['knmi_file'])
    if not os.path.exists(fm):
        client.download('radar_forecast', '2.0', snap['knmi_file'], store)
    nc = read_nowcast(fm)
    r, c = nc.grid.cell(lat, lon)
    knmi = {v - dt.timedelta(minutes=5): (round(float(nc.mm[k, r, c]) * 12, 2), round(float(np.nanmax(nc.mm[k, r - 1:r + 2, c - 1:c + 2])) * 12, 2))
            for k, v in enumerate(nc.valid)}

    rows = []
    for s in snap['slots']:
        start = utc(s['start'])
        end = start + dt.timedelta(minutes=5)
        name = f'RAD_NL25_RAC_RT_{end:%Y%m%d%H%M}.h5'
        path = os.path.join(store, name)
        if not os.path.exists(path):
            try:
                client.download('nl_rdr_data_rtcor_5m', '1.0', name, store)
            except Exception as e:  # noqa: BLE001
                print(f'{name}: niet op te halen ({e})', file=sys.stderr)
                continue
        obs, obs3 = measured(path, lat, lon)
        k, k3 = knmi.get(start, (None, None))
        rows.append({'start': start, 'lead': int((end - issued).total_seconds() // 60), 'obs': obs, 'obs3': obs3,
                     'knmi': k, 'knmi3': k3, 'br': s.get('buienradar')})

    f = lambda v: '–' if v is None else f'{v:.2f}'.replace('.', ',')  # noqa: E731
    out = [f'## Radartoets {snap["made_utc"][:10]}, {lat:.3f} / {lon:.3f} (KNMI {snap["knmi_file"]}, gemaakt {dt.datetime.now(UTC):%Y-%m-%d %H:%M} UTC)', '',
           '| Tijd NL | Vooruit (min) | Gemeten | Gemeten 3x3 max | KNMI | KNMI 3x3 max | Buienradar |', '|---|---|---|---|---|---|---|']
    for x in rows:
        out.append(f'| {x["start"].astimezone(NL):%H:%M} | {x["lead"]} | {f(x["obs"])} | {f(x["obs3"])} | {f(x["knmi"])} | {f(x["knmi3"])} | {f(x["br"])} |')
    out.append('')
    for label, lo, hi in (('tot 45 min vooruit', -10, 45), ('45 tot 120 min vooruit', 45, 125)):
        sel = [x for x in rows if lo < x['lead'] <= hi and x['obs'] is not None]
        for src, key in (('KNMI', 'knmi'), ('Buienradar', 'br')):
            pairs = [(x[key], x['obs']) for x in sel if x[key] is not None]
            out.append(f'- {label}, {src} ({len(pairs)} vakjes): {score(pairs)}')
    text = '\n'.join(out)
    print(text)
    if a.schrijf:
        log = os.path.join(HERE, '..', '..', 'verificatie', 'radar.md')
        new = not os.path.exists(log)
        with open(log, 'a', encoding='utf-8', newline='\n') as fh:
            if new:
                fh.write('# Radarverwachting: KNMI tegen Buienradar, getoetst aan de gemeten KNMI-radar\n\n'
                         'Bewaarde verwachtingen staan in `verificatie/radar/`; de toets is `backend/tools/toets_radar.py`.\n\n')
            fh.write(text + '\n\n')


if __name__ == '__main__':
    main()
