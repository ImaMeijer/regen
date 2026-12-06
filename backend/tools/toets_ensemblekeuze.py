"""Toets de ensemblekeuze van versie 57 (collapseTemp in app.js) tegen de metingen van de afgelopen uren.

    python -I backend/tools/toets_ensemblekeuze.py [--api https://api.regenapp.nl]

De app legt de temperatuurlijn op de plek die de meting van nu tussen de berekeningen van het HARMONIE-ensemble heeft.
Dit script doet dat achteraf voor elk KNMI-landstation: het kiest op een uur h0 dat al voorbij is en vergelijkt de uren
erna met wat er gemeten is. Het ensemble van de server bevat alleen de zes nieuwste uurbestanden, dus de terugblik
reikt een paar uur; draai het op meer dagen (ook met een front of een heldere nacht) voor een steviger beeld.

1. Waar valt de meting tussen de berekeningen (erbinnen, eronder, erboven)?
2. Gemiddelde fout in graden per uur vooruit, voor: het midden van het ensemble; één berekening volgen (de dichtstbijzijnde
   op h0); de plek volgen zoals de app (met terugschuiven naar het midden, COLLAPSE_HALF); de plek zonder terugschuiven;
   het midden plus het verschil van h0.
3. Blijft een berekening op zijn plek? De rangcorrelatie van de leden tussen het nieuwste uur en later: daar komt de
   halfwaardetijd van het terugschuiven uit (0,5 bij ongeveer COLLAPSE_HALF)."""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
import time
import urllib.request

COLLAPSE_HALF = 18   # uur, als in app.js
GRID = [(53.2, 6.6), (53.2, 5.8), (52.9, 4.8), (52.7, 6.3), (52.4, 4.9), (52.3, 5.6), (52.2, 6.7), (51.9, 4.5), (52.0, 5.7),
        (51.5, 3.9), (51.5, 5.4), (51.2, 5.9), (50.9, 5.8), (51.6, 4.7), (52.6, 5.3), (53.0, 7.0), (51.9, 6.4), (51.4, 6.1)]


def get(api: str, path: str, lat: float, lon: float) -> dict:
    req = urllib.request.Request(f'{api}/v1/{path}?lat={lat:.3f}&lon={lon:.3f}', headers={'User-Agent': 'regen-toets/0.1'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def quantile(s: list, p: float) -> float:
    pos = (len(s) - 1) * p
    lo = int(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def place_in(s: list, v: float) -> tuple[float, float]:
    """(plek 0..1, verschil buiten alle leden), als placeIn in app.js."""
    if v < s[0]:
        return 0.0, v - s[0]
    if v > s[-1]:
        return 1.0, v - s[-1]
    if len(s) == 1:
        return 0.5, 0.0
    a = next(i for i, x in enumerate(s) if x >= v)
    b = max(i for i, x in enumerate(s) if x <= v)
    pos = (a + b) / 2 if a <= b else b + (v - s[b]) / (s[a] - s[b])
    return pos / (len(s) - 1), 0.0


def spearman(a: list, b: list) -> float:
    def ranks(v):
        r = [0] * len(v)
        for k, i in enumerate(sorted(range(len(v)), key=lambda i: v[i])):
            r[i] = k
        return r
    ra, rb, m = ranks(a), ranks(b), (len(a) - 1) / 2
    den = sum((x - m) ** 2 for x in ra)
    return sum((x - m) * (y - m) for x, y in zip(ra, rb)) / den if den else 0.0


def main() -> None:
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--api', default='https://api.regenapp.nl')
    args = ap.parse_args()
    stations = {}
    for lat, lon in GRID:
        p = get(args.api, 'point', lat, lon)
        for s in p['past']['stations']:
            if s['id'] not in stations and any(v is not None for v in s['temp']):
                stations[s['id']] = {'name': s['name'], 'lat': s['lat'], 'lon': s['lon'],
                                     'obs': {t[:13]: v for t, v in zip(p['past']['hours'], s['temp']) if v is not None}}
        time.sleep(0.2)
    runs = None
    for s in stations.values():
        e = get(args.api, 'ensemble', s['lat'], s['lon'])
        runs = e['runs']
        s['t'] = [t[:13] for t in e['hourly']['time']]
        s['m'] = [v for k, v in e['hourly'].items() if k.startswith('temperature_2m')]
        time.sleep(0.2)
    print(f'{len(stations)} stations, ensemble van de runs {runs[-1]} tot {runs[0]}')

    print('\n1. De meting tussen de berekeningen, per uur (stations: eronder / erbinnen / erboven; binnen 8 van de 10)')
    hours = sorted({h for s in stations.values() for h in s['obs'] if h in s['t']})
    for h in hours:
        under = inside = over = in80 = 0
        n = 0
        for s in stations.values():
            if h not in s['obs']:
                continue
            i = s['t'].index(h)
            v = sorted(m[i] for m in s['m'] if m[i] is not None)
            if len(v) < 10:
                continue
            o, n = s['obs'][h], max(n, len(v))
            under += o < v[0]
            over += o > v[-1]
            inside += v[0] <= o <= v[-1]
            in80 += quantile(v, .1) <= o <= quantile(v, .9)
        if n:
            print(f'  {h}Z, {n:2d} leden: {under:2d} / {inside:2d} / {over:2d}; binnen 8 van de 10: {in80:2d}')

    print('\n2. Kiezen op h0, toetsen op de uren erna: gemiddelde fout in graden (aantal gevallen)')
    names = ['het midden', 'één berekening volgen', 'de plek volgen (app)', 'de plek, niet terug', 'midden + verschil van h0']
    err = {k: {} for k in names}
    for s in stations.values():
        for h0 in hours:
            if h0 not in s['obs']:
                continue
            i0 = s['t'].index(h0)
            mem = [m for m in s['m'] if m[i0] is not None]
            if len(mem) < 10:
                continue
            o0, v0 = s['obs'][h0], sorted(m[i0] for m in mem)
            p0, out = place_in(v0, o0)
            best = min(mem, key=lambda m: abs(m[i0] - o0))
            d0 = o0 - quantile(v0, .5)
            for lead in range(1, 7):
                i = i0 + lead
                if i >= len(s['t']) or s['t'][i] not in s['obs']:
                    continue
                o = s['obs'][s['t'][i]]
                v = sorted(m[i] for m in mem if m[i] is not None)
                if len(v) < len(mem):
                    continue
                w = 0.5 ** (lead / COLLAPSE_HALF)
                for k, f in zip(names, [quantile(v, .5), best[i], quantile(v, 0.5 + (p0 - 0.5) * w) + out * w,
                                        quantile(v, p0) + out, quantile(v, .5) + d0]):
                    err[k].setdefault(lead, []).append(abs(f - o))
    leads = sorted({lead for k in names for lead in err[k]})
    print(' ' * 28 + ''.join(f'+{lead} uur    ' for lead in leads))
    for k in names:
        print(f'  {k:26s}' + ''.join(f'{st.mean(err[k][lead]):.2f} ({len(err[k][lead]):3d})  ' for lead in leads))

    print('\n3. Rangcorrelatie van de leden tussen het nieuwste gemeten uur en later (gemiddeld over de stations)')
    for d in [1, 3, 6, 12, 18, 24, 36]:
        cs = []
        for s in stations.values():
            i0 = s['t'].index(hours[-1])
            i1 = i0 + d
            mem = [m for m in s['m'] if m[i0] is not None and i1 < len(m) and m[i1] is not None]
            if len(mem) >= 10:
                cs.append(spearman([m[i0] for m in mem], [m[i1] for m in mem]))
        if cs:
            print(f'  +{d:2d} uur: {st.mean(cs):+.2f}')


if __name__ == '__main__':
    main()
