"""Wanneer verliest het model van de KNMI-nowcast? Een analyse over alle metingen (21 december 2026).

Alleen dagen die al open zijn: de 109 dagen van 2026 uit de steekproef (januari tot en met 11 december, nu allemaal
kiesdagen) en de drie trainingsjaren. De nieuwe dagen vanaf 12 december 2026 blijven dicht (lat2.md); dit script raakt
ze niet aan. Het model is r4_finale met de drempels van het leren, zoals in de tweede toets. Er verandert niets aan het
model of aan de scripts van de toets; dit script leest alleen.

Per station en per aantal minuten vooruit vergelijken we twee ja-nee-verwachtingen met wat er viel:
  winst      het model heeft gelijk en de KNMI-nowcast niet
  verlies    de KNMI-nowcast heeft gelijk en het model niet
             - te nat: het model zei regen, de nowcast droog, en het bleef droog
             - te droog: het model zei droog, de nowcast regen, en het regende

    python -I tools/nowcast_verlies.py snel                  # 2026, uit toets.npz en stations2026_ronde4.npz
    python -I tools/nowcast_verlies.py kenmerken [--processen 2]   # 2026: de kenmerken op de stations opnieuw uitrekenen
    python -I tools/nowcast_verlies.py diep                  # 2026 met de kenmerken
    python -I tools/nowcast_verlies.py jaren [--deel 0.2]    # de trainingsjaren: per jaar het model dat dat jaar niet zag
    python -I tools/nowcast_verlies.py dagen                 # per dag (trainingsjaren) en per uitgifte (2026)
    python -I tools/nowcast_verlies.py weertype              # per weertype

Uitvoer in verificatie/nowcast/verlies*.txt en <data>/onderzoek/verlies/.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
UTC = dt.timezone.utc
THR = (0.1, 1.0)
LATE = (60, 120)
NEW_FROM = '2026-12-12'          # vanaf hier dicht (lat2.md)


def fasec_dir() -> str:
    import nowcast_fasec as fc
    return fc.out_dir()


def out_dir() -> str:
    import nowcast_fasec as fc
    d = os.path.join(os.path.dirname(fc.out_dir()), 'verlies')
    os.makedirs(d, exist_ok=True)
    return d


def leer_drempels() -> dict:
    with open(os.path.join(fasec_dir(), 'model_r4_finale.json'), encoding='utf-8') as fh:
        return json.load(fh)['drempels']


def soorten() -> dict:
    with open(os.path.join(REPO, 'verificatie', 'nowcast', 'steekproef.csv'), encoding='utf-8') as fh:
        return {r['dag']: r['soort'] for r in csv.DictReader(fh)}


def rijen2026() -> dict:
    """Alle rijen van 2026 (kiesdagen januari tot en met mei en de oude toetsdagen), plat: één element per station,
    uitgifte en minuten vooruit. Alleen waar alle verwachtingen en de waarheid er zijn."""
    parts = []
    for name in ('stations2026_ronde4', 'toets'):
        z = np.load(os.path.join(fasec_dir(), name + '.npz'))
        n_st = z['ob'].shape[1]
        rep = lambda a: np.repeat(a, n_st)  # noqa: E731
        parts.append({'dag': rep(z['dag']), 't': rep(z['t']), 'L': rep(z['L']), 'station': np.tile(np.arange(n_st), len(z['dag'])),
                      **{k: z[k].ravel() for k in ('ob', 'knmi', 'verplaatst', 'p0_1_finale', 'p1_0_finale', 'gemidd')}})
    r = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    assert (r['dag'] < NEW_FROM).all()
    good = np.isfinite(r['ob']) & np.isfinite(r['knmi']) & np.isfinite(r['verplaatst']) & np.isfinite(r['gemidd'])
    return {k: v[good] for k, v in r.items()}


def beslis(r: dict, thr: float, dr: dict) -> tuple:
    """(model, knmi, gemeten, verplaatst) als ja-nee bij drempel thr."""
    cut = np.full(121, np.nan, np.float32)
    for L, c in dr[str(thr)].items():
        cut[int(L)] = c
    m = r['p0_1_finale' if thr < 1 else 'p1_0_finale'] >= cut[r['L']]
    return m, r['knmi'] >= thr, r['ob'] >= thr, np.nan_to_num(r['verplaatst']) >= thr


def telling(m, k, o, sel) -> dict:
    m, k, o = m[sel], k[sel], o[sel]
    h_m, h_k = (m & o).sum(), (k & o).sum()
    a_m = (m & o).sum() + (m & ~o).sum() + (~m & o).sum()
    a_k = (k & o).sum() + (k & ~o).sum() + (~k & o).sum()
    return {'n': int(sel.sum()), 'nat': int(o.sum()),
            'winst': int(((m == o) & (k != o)).sum()), 'verlies': int(((k == o) & (m != o)).sum()),
            'te_nat': int((m & ~k & ~o).sum()), 'te_droog': int((~m & k & o).sum()),
            'csi_m': h_m / max(a_m, 1), 'csi_k': h_k / max(a_k, 1),
            'vg_m': (m.sum()) / max(o.sum(), 1), 'vg_k': (k.sum()) / max(o.sum(), 1)}


def regel(label: str, t: dict, width: int = 34) -> str:
    if t['nat'] == 0 and t['winst'] + t['verlies'] == 0:
        return f'  {label:{width}s} {t["n"]:8d} keer, geen regen en geen verschil'
    return (f'  {label:{width}s} {t["n"]:8d} keer, nat {t["nat"]:6d} | winst {t["winst"]:6d} verlies {t["verlies"]:6d} '
            f'(te nat {t["te_nat"]:5d}, te droog {t["te_droog"]:5d}) | raakscore model {t["csi_m"]:.3f} KNMI {t["csi_k"]:.3f} '
            f'| verwacht/gemeten model {t["vg_m"]:.2f} KNMI {t["vg_k"]:.2f}')


def snel() -> None:
    r = rijen2026()
    dr = leer_drempels()
    soort = soorten()
    # de regen op het station op het moment van uitgifte, uit de dagbestanden van de steekproef
    import meet_nowcast as mn
    now = np.full(len(r['ob']), np.nan, np.float32)
    for d in np.unique(r['dag']):
        s = np.load(os.path.join(mn.out_dir(), d + '.npz'))
        idx = {int(t): k for k, t in enumerate(s['issues'])}
        sel = np.flatnonzero(r['dag'] == d)
        now[sel] = s['p_pt'][[idx[int(t)] for t in r['t'][sel]], r['station'][sel]]
    hour = np.array([dt.datetime.fromtimestamp(int(t), UTC).hour for t in r['t']])     # UTC
    month = np.array([int(d[5:7]) for d in r['dag']])
    kind = np.array([soort.get(d, '?') for d in r['dag']])
    lines = ['Wanneer verliest het model van de KNMI-nowcast? 2026, de 52 stations (109 dagen, januari tot en met 11 december).',
             'Model r4_finale met de drempels van het leren (zoals in de tweede toets). Waarheid: de radar zoals de steekproef hem mat.',
             'Winst: het model heeft gelijk en de nowcast niet. Verlies: andersom. Te nat: het model zei regen, de nowcast droog,',
             'en het bleef droog. Te droog: het model zei droog, de nowcast regen, en het regende.', '']
    for thr in THR:
        m, k, o, v = beslis(r, thr, dr)
        late = (r['L'] >= LATE[0]) & (r['L'] <= LATE[1])
        lines.append(f'=== {thr} mm/u ===')
        lines.append(regel('alles, 15 tot 120 min', telling(m, k, o, np.ones_like(late))))
        lines.append(regel(f'alles, {LATE[0]} tot {LATE[1]} min', telling(m, k, o, late)))
        lines.append('Per aantal minuten vooruit:')
        for L in sorted(set(r['L'])):
            lines.append(regel(f'{L} min', telling(m, k, o, r['L'] == L)))
        lines.append(f'Wat alleen verplaatsen zegt, tegen wat er viel ({LATE[0]} tot {LATE[1]} min):')
        for lab, sel in (('verplaatst nat, gevallen', v & o), ('verplaatst nat, droog gebleven', v & ~o),
                         ('verplaatst droog, toch gevallen', ~v & o), ('verplaatst droog, droog gebleven', ~v & ~o)):
            lines.append(regel(lab, telling(m, k, o, late & sel)))
        lines.append(f'Regen op het station bij de uitgifte ({LATE[0]} tot {LATE[1]} min):')
        nn = np.nan_to_num(now, nan=-1)
        for lab, sel in (('droog (< 0,1)', nn < 0.1), ('licht (0,1 tot 1)', (nn >= 0.1) & (nn < 1)), ('matig (1 tot 5)', (nn >= 1) & (nn < 5)), ('zwaar (5 en meer)', nn >= 5)):
            lines.append(regel(lab, telling(m, k, o, late & sel)))
        lines.append(f'Wat de verplaatste radar op het station brengt ({LATE[0]} tot {LATE[1]} min):')
        vv = np.nan_to_num(r['verplaatst'])
        for lab, sel in (('droog (< 0,1)', vv < 0.1), ('licht (0,1 tot 1)', (vv >= 0.1) & (vv < 1)), ('matig (1 tot 5)', (vv >= 1) & (vv < 5)), ('zwaar (5 en meer)', vv >= 5)):
            lines.append(regel(lab, telling(m, k, o, late & sel)))
        lines.append(f'Soort dag ({LATE[0]} tot {LATE[1]} min):')
        for lab in ('buiig', 'aaneengesloten', 'droog'):
            lines.append(regel(lab, telling(m, k, o, late & (kind == lab))))
        lines.append(f'Maand ({LATE[0]} tot {LATE[1]} min):')
        for mo in range(1, 13):
            if (month == mo).any():
                lines.append(regel(f'maand {mo}', telling(m, k, o, late & (month == mo))))
        lines.append(f'Uur van uitgifte, UTC ({LATE[0]} tot {LATE[1]} min):')
        for a, b in ((0, 6), (6, 12), (12, 18), (18, 24)):
            lines.append(regel(f'{a:02d} tot {b:02d} UTC', telling(m, k, o, late & (hour >= a) & (hour < b))))
        lines.append('')
    # per uitgifte: de raakscore na 60 tot 120 minuten bij 0,1 mm/u, model min nowcast
    m, k, o, v = beslis(r, 0.1, dr)
    late = (r['L'] >= LATE[0]) & (r['L'] <= LATE[1])
    keys = np.char.add(r['dag'].astype(str), np.char.add('_', r['t'].astype(str)))
    rows = []
    for key in np.unique(keys[late]):
        sel = late & (keys == key)
        if o[sel].sum() < 60:
            continue
        t_ = telling(m, k, o, sel)
        rows.append((t_['csi_m'] - t_['csi_k'], key, t_))
    rows.sort()
    d_ = np.array([x[0] for x in rows])
    lines.append(f'Per uitgifte met minstens 60 natte stationstijden ({len(rows)}), raakscore na {LATE[0]} tot {LATE[1]} min bij 0,1 mm/u, model min KNMI:')
    lines.append(f'  model slechter (< -0,02): {(d_ < -0.02).mean():.0%}, gelijk: {(abs(d_) <= 0.02).mean():.0%}, beter: {(d_ > 0.02).mean():.0%}; '
                 f'mediaan {np.median(d_):+.3f}')
    lines.append('  De 15 slechtste uitgiften (UTC):')
    for diff, key, t_ in rows[:15]:
        d, t = key.split('_')
        lines.append(f'    {dt.datetime.fromtimestamp(int(t), UTC):%Y-%m-%d %H:%M} ({soort.get(d, "?")}) {diff:+.3f}  nat {t_["nat"]}, '
                     f'verwacht/gemeten model {t_["vg_m"]:.2f} KNMI {t_["vg_k"]:.2f}, te nat {t_["te_nat"]}, te droog {t_["te_droog"]}')
    text = '\n'.join(lines)
    print(text)
    with open(os.path.join(REPO, 'verificatie', 'nowcast', 'verlies.txt'), 'w', encoding='utf-8') as fh:
        fh.write(text + '\n')


# ---------------------------------------------------------------- de kenmerken die we bekijken
# Een keuze uit de 275 kenmerken van het model: alleen die zich in gewone woorden laten uitleggen.
KEEP = ['bron_afstand_km', 'r_bron', 'r_gem10', 'r_nat10', 'r_nat30', 'r_max10', 'r_mm1_10', 'venster_nat', 'venster_mm1',
        'p_nu', 'p_nat10', 'bui_rand_km', 'bui_opp_km2', 'bui_max', 'buien_binnen_50km', 'bui_leeftijd_min', 'kern_opp_km2',
        'groei_opp_m30', 'groei_opp_m60', 'd_gem10_m30', 'd_nat30_m60', 'dd_gem10', 'dd_nat30', 'hoogte_max10_km', 'hoog_deel10',
        'nl_nat', 'nl_nat_m60', 'nl_buien', 'nl_bui_opp_max', 'bew_snelheid_kmu', 'bew_verschil_kmu', 'verplaatsen_raak_m30',
        'verplaatsen_raak_m60', 'h_leeftijd_uur', 'h_regen', 'h_regen_30', 'h_nat_30', 'h_nat_min_radar', 'h_regen_nu_bron30',
        'h_regen_trend_30', 'h_korrelhagel_max_30', 'h_temp_2m', 'h_menglaag_m', 'h_bewolking', 'h_wind_300m_kmu',
        'h_temp_2m_min_300m', 'zon_uur_sin', 'zon_uur_cos', 'dag_sin', 'dag_cos', 'kust_km', 'land', 'xa_waaier_nat',
        'xa_spreiding_langs_km', 'xa_spreiding_dwars_km', 'xb_groei30_route', 'xb_groei60_route', 'xb_vp30_samenhang_10',
        'xb_spoor_opp_m60']


def check_env() -> None:
    import nowcast_kenmerken as kk
    if kk.VERSION != 'v3' or [m.__name__ for m in kk.EXTRA] != ['nowcast_extra_a', 'nowcast_extra_b']:
        raise SystemExit('zet REGEN_KENMERKEN_VERSIE=v3 en REGEN_EXTRA=nowcast_extra_a,nowcast_extra_b')


def kenmerken_dag(day_iso: str) -> str | None:
    """De kenmerken op de 52 stations voor alle uitgiften van een dag van 2026, zoals de toets ze uitrekende
    (nowcast_fasec.stations_day), met de kansen van het model ernaast."""
    import meet_nowcast as mn
    import nowcast_fasec as fc
    import nowcast_kenmerken as kk
    import nowcast_kern as nk
    target = os.path.join(out_dir(), 'kenmerken2026', day_iso + '.npz')
    if os.path.exists(target):
        return target
    os.makedirs(os.path.dirname(target), exist_ok=True)
    boosters, meta = fc.load_final('r4_finale')
    s = np.load(os.path.join(mn.out_dir(), day_iso + '.npz'))
    common = mn.Common(mn.BLEND_LAT, mn.BLEND_LON, nk.radar_grid())
    cells = [common.cell(float(a), float(b)) for a, b in zip(s['station_lat'], s['station_lon'])]
    pr = np.array([common.rows[j, i] for j, i in cells])
    pc = np.array([common.cols[j, i] for j, i in cells])
    n_st = len(pr)
    rad, har, eth, st = nk.Radar(keep=2), kk.Harmonie('p1'), nk.Hoogte(keep=2), kk.Stations()
    out = {k: [] for k in ('t', 'L', 'station', 'p0_1', 'p1_0', 'X')}
    for k, t in enumerate(s['issues']):
        if not s['ok'][k]:
            continue
        res = kk.issue_rows(int(t), rad, har, None, 0, 0, points=(pr, pc), eth=eth, st=st)
        if res is None:
            continue
        f, cols, _, _ = res
        lead = cols['minuten'].ravel()
        X = np.stack([f[n].ravel() for n in meta['namen']], 1).astype(np.float32)
        out['t'].append(np.full(len(lead), int(t), np.int64))
        out['L'].append(lead.astype(np.int16))
        out['station'].append(np.tile(np.arange(n_st), len(lead) // n_st).astype(np.int16))
        out['p0_1'].append(boosters[0.1].predict(X).astype(np.float32))
        out['p1_0'].append(boosters[1.0].predict(X).astype(np.float32))
        out['X'].append(np.stack([f[n].ravel() for n in KEEP], 1).astype(np.float32))
    if not out['t']:
        return None
    np.savez_compressed(target + '.part.npz', namen=np.array(KEEP), **{k: np.concatenate(v) for k, v in out.items()})
    os.replace(target + '.part.npz', target)
    print(f'{day_iso}: {sum(len(x) for x in out["t"])} rijen', flush=True)
    return target


def kenmerken(workers: int) -> None:
    from concurrent.futures import ProcessPoolExecutor
    check_env()
    days = sorted(set(rijen2026()['dag']))
    print(f'{len(days)} dagen van 2026, {workers} processen', flush=True)
    with ProcessPoolExecutor(workers) as ex:
        for k, p in enumerate(ex.map(kenmerken_dag, days)):
            print(f'  {k + 1} van {len(days)}: {p}', flush=True)


def jaren(frac: float) -> None:
    """De trainingsjaren: per dag het model dat dat jaar niet zag (r4_finale_zonder_J*), met zijn drempels, naast alleen
    verplaatsen (r_bron), dat in 2026 even goed scoort als de KNMI-nowcast. Een vaste fractie van de rijen per dag,
    30 tot 120 minuten vooruit."""
    import glob
    import nowcast_fasec as fc
    import nowcast_kenmerken as kk
    check_env()
    target = os.path.join(out_dir(), f'jaren_{frac}.npz')
    loaded = {y: fc.load_final(f'r4_finale_zonder_{y}') for y in fc.YEARS}
    out = {k: [] for k in ('dag', 't', 'L', 'y', 'gewicht', 'p0_1', 'p1_0', 'X')}
    days = sorted(os.path.basename(p)[:8] for p in glob.glob(os.path.join(kk.out_dir(), '*.npz')) if '.part.' not in p)
    for i, d in enumerate(days):
        year = next(y for y, (lo, hi) in fc.YEARS.items() if lo <= d <= hi)
        boosters, meta = loaded[year]
        with np.load(os.path.join(kk.out_dir(), d + '.npz')) as z:
            names = [str(x) for x in z['namen']]
            take = (np.random.default_rng([fc.SEED, int(d), 7]).random(len(z['t'])) < frac) & (z['minuten'] >= 30) & np.isfinite(z['y'])
            if 'y_kopie' in z.files:
                take &= z['y_kopie'] == 0
            X = z['X'][take]
            idx = {n: j for j, n in enumerate(names)}
            Xm = X[:, [idx[n] for n in meta['namen']]]
            out['dag'].append(np.full(int(take.sum()), int(d), np.int32))
            out['t'].append(z['t'][take])
            out['L'].append(z['minuten'][take])
            out['y'].append(z['y'][take])
            out['gewicht'].append(z['gewicht'][take])
            out['p0_1'].append(boosters[0.1].predict(Xm, num_threads=2).astype(np.float32))
            out['p1_0'].append(boosters[1.0].predict(Xm, num_threads=2).astype(np.float32))
            out['X'].append(X[:, [idx[n] for n in KEEP]])
        if (i + 1) % 50 == 0:
            print(f'  {i + 1} van {len(days)} dagen', flush=True)
    cuts = {y: m['drempels'] for y, (_, m) in loaded.items()}
    np.savez_compressed(target, namen=np.array(KEEP), drempels=json.dumps(cuts), **{k: np.concatenate(v) for k, v in out.items()})
    print(f'klaar: {target}', flush=True)


# ---------------------------------------------------------------- de analyse
NICE = {
    'minuten': 'minuten vooruit', 'uur': 'uur van de dag (UTC)', 'maand': 'maand',
    'bron_afstand_km': 'afstand die de regen aflegt (km)', 'r_bron': 'regen op het bronpunt (mm/u)',
    'r_gem10': 'gemiddelde regen binnen 10 km van het bronpunt (mm/u)', 'r_nat10': 'deel nat binnen 10 km van het bronpunt',
    'r_nat30': 'deel nat binnen 30 km van het bronpunt', 'r_max10': 'zwaarste regen binnen 10 km van het bronpunt (mm/u)',
    'r_mm1_10': 'deel vanaf 1 mm/u binnen 10 km van het bronpunt', 'venster_nat': 'deel nat in het venster',
    'venster_mm1': 'deel vanaf 1 mm/u in het venster', 'p_nu': 'regen op de plek nu (mm/u)', 'p_nat10': 'deel nat binnen 10 km van de plek nu',
    'bui_rand_km': 'afstand tot de rand van de bui (km, plus = erbinnen)', 'bui_opp_km2': 'grootte van de bui (km2)',
    'bui_max': 'zwaarste regen in de bui (mm/u)', 'buien_binnen_50km': 'aantal buien binnen 50 km', 'bui_leeftijd_min': 'leeftijd van de bui (min)',
    'kern_opp_km2': 'grootte van de kern (km2)', 'groei_opp_m30': 'groei van de bui, afgelopen half uur', 'groei_opp_m60': 'groei van de bui, afgelopen uur',
    'd_gem10_m30': 'verandering van de regen in hetzelfde stukje lucht, afgelopen half uur (mm/u)',
    'd_nat30_m60': 'verandering van het natte deel in hetzelfde stukje lucht, afgelopen uur', 'dd_gem10': 'versnelling van die verandering',
    'dd_nat30': 'versnelling van de verandering van het natte deel', 'hoogte_max10_km': 'hoogste buitop binnen 10 km (km)',
    'hoog_deel10': 'deel van de buien binnen 10 km dat hoog reikt', 'nl_nat': 'deel van het beeld nat', 'nl_nat_m60': 'deel van het beeld nat, een uur geleden',
    'nl_buien': 'aantal buien in het beeld', 'nl_bui_opp_max': 'grootste bui in het beeld (km2)', 'bew_snelheid_kmu': 'snelheid van de regen (km/u)',
    'bew_verschil_kmu': 'verschil in beweging binnen het beeld (km/u)', 'verplaatsen_raak_m30': 'hoe goed verplaatsen het afgelopen half uur werkte',
    'verplaatsen_raak_m60': 'hoe goed verplaatsen het afgelopen uur werkte', 'h_leeftijd_uur': 'leeftijd van de HARMONIE-run (uur)',
    'h_regen': 'HARMONIE: regen op de plek in het doeluur (mm)', 'h_regen_30': 'HARMONIE: gemiddelde regen binnen 30 km (mm)',
    'h_nat_30': 'HARMONIE: deel nat binnen 30 km', 'h_nat_min_radar': 'HARMONIE min radar: deel nat binnen 30 km nu',
    'h_regen_nu_bron30': 'HARMONIE: regen nu rond het bronpunt', 'h_regen_trend_30': 'HARMONIE: neemt de regen toe of af',
    'h_korrelhagel_max_30': 'HARMONIE: korrelhagel binnen 30 km', 'h_temp_2m': 'temperatuur (HARMONIE, °C)', 'h_menglaag_m': 'dikte van de menglaag (m)',
    'h_bewolking': 'bewolking (HARMONIE)', 'h_wind_300m_kmu': 'wind op 300 m (km/u)', 'h_temp_2m_min_300m': 'temperatuurverschil 2 m en 300 m',
    'kust_km': 'afstand tot de kust (km)', 'land': 'boven land', 'xa_waaier_nat': 'deel van de waaier van routes dat nat is',
    'xa_spreiding_langs_km': 'onzekerheid in de beweging, langs (km)', 'xa_spreiding_dwars_km': 'onzekerheid in de beweging, dwars (km)',
    'xb_groei30_route': 'groei langs de route, afgelopen half uur', 'xb_groei60_route': 'groei langs de route, afgelopen uur',
    'xb_vp30_samenhang_10': 'hoe goed het beeld van een half uur geleden past', 'xb_spoor_opp_m60': 'grootte van het spoor een uur geleden',
}
SKIP_IN_TREE = {'zon_uur_sin', 'zon_uur_cos', 'dag_sin', 'dag_cos'}      # vervangen door uur en maand


def nice(n: str) -> str:
    return NICE.get(n, n)


def wauc(x: np.ndarray, bad: np.ndarray, w: np.ndarray) -> float:
    """Gewogen kans dat een slecht geval een hogere waarde heeft dan een goed geval (0,5 = zegt niets)."""
    ok = np.isfinite(x)
    x, bad, w = x[ok], bad[ok], w[ok]
    if bad.all() or not bad.any():
        return np.nan
    u, inv = np.unique(x, return_inverse=True)
    wb = np.bincount(inv, weights=w * bad, minlength=len(u))
    wg = np.bincount(inv, weights=w * ~bad, minlength=len(u))
    below_g = np.cumsum(wg) - wg
    return float((wb * (below_g + 0.5 * wg)).sum() / (wb.sum() * wg.sum()))


def wquant(x, w, qs):
    o = np.argsort(x)
    c = np.cumsum(w[o])
    return [x[o][min(np.searchsorted(c, q * c[-1]), len(o) - 1)] for q in qs]


def tree_rules(X, names, bad, w, train, depth: int = 3, min_frac: float = 0.04):
    from sklearn.tree import DecisionTreeClassifier
    clf = DecisionTreeClassifier(max_depth=depth, min_weight_fraction_leaf=min_frac, random_state=0)
    Xf = np.nan_to_num(X, nan=-999.0)
    clf.fit(Xf[train], bad[train], sample_weight=w[train])
    tr = clf.tree_
    rules = {}

    def walk(node, path):
        if tr.children_left[node] == -1:
            rules[node] = path
            return
        f, th = names[tr.feature[node]], tr.threshold[node]
        walk(tr.children_left[node], path + [(f, '<=', th)])
        walk(tr.children_right[node], path + [(f, '>', th)])
    walk(0, [])
    return clf, rules


def fmt_rule(path) -> str:
    parts = []
    for f, op, th in path:
        val = 'onbekend' if th < -900 else (f'{th:.2f}' if abs(th) < 100 else f'{th:.0f}')
        parts.append(f'{nice(f)} {op} {val}')
    return ' en '.join(parts) if parts else 'alles'


def analyse(lines: list, title: str, d: dict, base_name: str, holdout, apply_trees: dict | None = None) -> dict:
    """d: L, y, w, p0_1, p1_0, cut0_1, cut1_0 (per rij), base0_1, base1_0 (de vergelijking: KNMI of verplaatsen, ja-nee),
    X, namen. Per drempel twee groepen: waar het model regen bijtekent (de vergelijking droog, het model nat) en waar het
    regen weghaalt (andersom). Per groep: hoe vaak terecht, welke kenmerken de foute gevallen onderscheiden, en een
    kleine beslisboom die in woorden zegt waar het misgaat, geleerd op een deel van de dagen en nagekeken op de rest."""
    names = list(d['namen']) + ['uur', 'maand', 'minuten']
    X = np.concatenate([d['X'], d['extra']], 1)
    trees = {}
    late = (d['L'] >= LATE[0]) & (d['L'] <= LATE[1])
    lines += ['', '#' * 100, title, '#' * 100]
    for thr in THR:
        key = '0_1' if thr < 1 else '1_0'
        m = d['p' + key] >= d['cut' + key]
        b = d['base' + key]
        o = d['y'] >= thr
        w = d['w']
        lines.append(f'\n=== {thr} mm/u, {LATE[0]} tot {LATE[1]} min ===')
        tot = w[late].sum()
        win = w[late & (m == o) & (b != o)].sum()
        loss = w[late & (m != o) & (b == o)].sum()
        lines.append(f'Winst {win / tot:.2%} van alle keren, verlies {loss / tot:.2%} (tegen {base_name}).')
        for setname, sel, badmask, good_l, bad_l in (
                ('bijtekenen', late & m & ~b, ~o, 'er viel regen', 'het bleef droog'),
                ('weghalen', late & ~m & b, o, 'het bleef droog', 'het regende toch')):
            n_set = w[sel].sum()
            bad = badmask[sel]
            ws = w[sel]
            Xs = X[sel]
            rate = ws[bad].sum() / max(n_set, 1e-9)
            lines.append(f'\n-- Het model {"tekent regen bij" if setname == "bijtekenen" else "haalt regen weg"} waar {base_name} '
                         f'{"droog" if setname == "bijtekenen" else "nat"} zegt: {n_set / tot:.2%} van alle keren. '
                         f'Terecht ({good_l}) {1 - rate:.0%}, fout ({bad_l}) {rate:.0%}.')
            if bad.sum() < 50 or (~bad).sum() < 50:
                lines.append('   te weinig gevallen om verder te kijken')
                continue
            # welke kenmerken onderscheiden de foute gevallen
            aucs = [(wauc(Xs[:, j], bad, ws), names[j]) for j in range(len(names)) if names[j] not in SKIP_IN_TREE]
            aucs = sorted([a for a in aucs if np.isfinite(a[0])], key=lambda a: -abs(a[0] - 0.5))
            lines.append('   Wat de foute gevallen onderscheidt (0,50 = niets; boven 0,5: hoger bij fout, onder 0,5: lager bij fout):')
            for a, n in aucs[:10]:
                j = names.index(n)
                xs = Xs[:, j]
                ok = np.isfinite(xs)
                qs = wquant(xs[ok], ws[ok], [0.2, 0.4, 0.6, 0.8]) if ok.sum() > 100 else []
                edges = [-np.inf] + sorted(set(qs)) + [np.inf]
                bins = []
                for lo, hi in zip(edges[:-1], edges[1:]):
                    s2 = ok & (xs > lo) & (xs <= hi)
                    if ws[s2].sum() > 0:
                        bins.append(f'{"≤" if lo == -np.inf else ">"}{(hi if lo == -np.inf else lo):.3g}: {ws[s2 & bad].sum() / ws[s2].sum():.0%}')
                lines.append(f'     {a:.2f}  {nice(n)}   [fout per vijfde: {", ".join(bins)}]')
            # een kleine boom, geleerd op de ene helft van de dagen en nagekeken op de andere
            tr_mask = holdout(sel)
            feats = [j for j, n in enumerate(names) if n not in SKIP_IN_TREE]
            clf, rules = tree_rules(Xs[:, feats], [names[j] for j in feats], bad, ws, tr_mask)
            leaf = clf.apply(np.nan_to_num(Xs[:, feats], nan=-999.0))
            lines.append(f'   Beslisboom (diepte 3), geleerd op de helft van de dagen; per blad: deel van de groep en hoe vaak fout, geleerd | nagekeken:')
            for node, path in sorted(rules.items(), key=lambda kv: -(ws[(leaf == kv[0]) & bad].sum() / max(ws[leaf == kv[0]].sum(), 1e-9))):
                a_, b_ = (leaf == node) & tr_mask, (leaf == node) & ~tr_mask
                f_a = ws[a_ & bad].sum() / max(ws[a_].sum(), 1e-9)
                f_b = ws[b_ & bad].sum() / max(ws[b_].sum(), 1e-9)
                lines.append(f'     {ws[a_].sum() / max(ws[tr_mask].sum(), 1e-9):4.0%} fout {f_a:4.0%} | {ws[b_].sum() / max(ws[~tr_mask].sum(), 1e-9):4.0%} '
                             f'fout {f_b:4.0%}   als {fmt_rule(path)}')
            trees[(thr, setname)] = (clf, [names[j] for j in feats], rules)
            if apply_trees and (thr, setname) in apply_trees:
                clf2, fn2, rules2 = apply_trees[(thr, setname)]
                idx = [names.index(n) for n in fn2]
                leaf2 = clf2.apply(np.nan_to_num(Xs[:, idx], nan=-999.0))
                lines.append('   De boom van de trainingsjaren, hier toegepast; per blad: deel van de groep en hoe vaak fout:')
                for node, path in rules2.items():
                    s2 = leaf2 == node
                    if ws[s2].sum() > 0:
                        lines.append(f'     {ws[s2].sum() / n_set:4.0%} fout {ws[s2 & bad].sum() / ws[s2].sum():4.0%}   als {fmt_rule(path)}')
    return trees


def extra_cols(t: np.ndarray, L: np.ndarray) -> np.ndarray:
    hour = ((t // 3600) % 24).astype(np.float32)
    u, inv = np.unique(t, return_inverse=True)
    month = np.array([dt.datetime.fromtimestamp(int(x), UTC).month for x in u], np.float32)[inv]
    return np.stack([hour, month, L.astype(np.float32)], 1)


def diep(only_years: bool = False) -> None:
    lines = ['Wanneer verliest het model? De verliesgevallen gegroepeerd, met de kenmerken erbij (21 december 2026).',
             'Twee dingen kan het model wat verplaatsen niet kan: regen bijtekenen waar de verplaatste radar droog is, en regen',
             'weghalen waar die nat is. Elk gaat soms mis. Per groep: welke kenmerken de foute gevallen onderscheiden, en een kleine',
             'beslisboom die in woorden zegt waar het vaak misgaat. Model r4_finale; trainingsjaren: per jaar het model dat dat jaar',
             'niet zag, met zijn eigen drempels; 2026: de drempels van het leren, zoals in de tweede toets.']
    trees = None
    jpath = os.path.join(out_dir(), 'jaren_0.2.npz')
    if os.path.exists(jpath):
        z = np.load(jpath)
        cuts = json.loads(str(z['drempels']))
        import nowcast_fasec as fc
        dag = z['dag']
        year = np.where(dag <= int(fc.YEARS['J1'][1]), 'J1', np.where(dag <= int(fc.YEARS['J2'][1]), 'J2', 'J3'))
        L = z['L'].astype(np.int64)
        d = {'L': L, 'y': z['y'], 'w': z['gewicht'].astype(np.float64), 'p0_1': z['p0_1'], 'p1_0': z['p1_0'],
             'X': z['X'], 'namen': [str(x) for x in z['namen']], 'extra': extra_cols(z['t'], L)}
        for thr, key in ((0.1, '0_1'), (1.0, '1_0')):
            c = np.zeros(len(L), np.float32)
            for y_ in ('J1', 'J2', 'J3'):
                for l_, v in cuts[y_][str(thr)].items():
                    c[(year == y_) & (L == int(l_))] = v
            d['cut' + key] = c
            d['base' + key] = np.nan_to_num(d['X'][:, d['namen'].index('r_bron')]) >= thr
        even = (dag % 2) == 0
        trees = analyse(lines, f'De drie trainingsjaren (oktober 2020 tot en met september 2023), {len(L)} rijen (een vijfde), tegen alleen verplaatsen',
                        d, 'verplaatsen', lambda sel: even[sel])
    kdir = os.path.join(out_dir(), 'kenmerken2026')
    if os.path.isdir(kdir) and not only_years:
        r = rijen2026()
        keyr = {}
        for i, (dd, t, L, s) in enumerate(zip(r['dag'], r['t'], r['L'], r['station'])):
            keyr[(int(t), int(L), int(s))] = i
        parts = []
        for p in sorted(os.listdir(kdir)):
            if p.endswith('.npz') and '.part.' not in p and p[:10] < NEW_FROM:
                parts.append(np.load(os.path.join(kdir, p)))
        if parts:
            t = np.concatenate([z['t'] for z in parts])
            L = np.concatenate([z['L'] for z in parts]).astype(np.int64)
            st = np.concatenate([z['station'] for z in parts])
            X = np.concatenate([z['X'] for z in parts])
            p01 = np.concatenate([z['p0_1'] for z in parts])
            p10 = np.concatenate([z['p1_0'] for z in parts])
            idx = np.array([keyr.get((int(a), int(b), int(c)), -1) for a, b, c in zip(t, L, st)])
            ok = idx >= 0
            i2 = idx[ok]
            same = np.abs(p01[ok] - r['p0_1_finale'][i2])
            lines.append(f'\n(controle: de kansen van het model op de stations wijken hoogstens {same.max():.2g} af van die van de eerste toets)')
            dr = leer_drempels()
            d = {'L': L[ok], 'y': r['ob'][i2], 'w': np.ones(int(ok.sum())), 'p0_1': p01[ok], 'p1_0': p10[ok],
                 'X': X[ok], 'namen': [str(x) for x in parts[0]['namen']], 'extra': extra_cols(t[ok], L[ok])}
            for thr, key in ((0.1, '0_1'), (1.0, '1_0')):
                c = np.full(121, np.nan, np.float32)
                for l_, v in dr[str(thr)].items():
                    c[int(l_)] = v
                d['cut' + key] = c[d['L']]
                d['base' + key] = r['knmi'][i2] >= thr
            dag = r['dag'][i2]
            even = np.array([int(x[8:10]) % 2 == 0 for x in dag])
            n_days = len(np.unique(dag))
            analyse(lines, f'2026 op de 52 stations ({n_days} dagen, januari tot en met 11 december), tegen de KNMI-nowcast',
                    d, 'de KNMI-nowcast', lambda sel: even[sel], apply_trees=trees)
    text = '\n'.join(lines)
    print(text)
    with open(os.path.join(REPO, 'verificatie', 'nowcast', 'verlies-diep.txt'), 'w', encoding='utf-8') as fh:
        fh.write(text + '\n')


def per_groep(lines: list, title: str, unit: str, g: np.ndarray, d: dict, base_name: str, min_wet: float, holdout_of_group) -> None:
    """Per groep (een dag, of een uitgifte): de raakscore van het model en van de vergelijking na 60 tot 120 minuten, en
    de gemiddelde omstandigheden in die groep (over de rijen met regen binnen 30 km van het bronpunt). Welke omstandigheden
    horen bij de groepen waar het model verliest?"""
    names = list(d['namen']) + ['uur', 'maand']
    X = np.concatenate([d['X'], d['extra'][:, :2]], 1)
    late = (d['L'] >= LATE[0]) & (d['L'] <= LATE[1])
    near = np.nan_to_num(d['X'][:, d['namen'].index('r_nat30')]) > 0
    lines += ['', '#' * 100, title, '#' * 100]
    uniq, inv = np.unique(g, return_inverse=True)
    w = d['w']
    # de omstandigheden per groep: gewogen gemiddelde over de rijen met regen in de buurt
    ww = w * near
    sw = np.bincount(inv, weights=ww, minlength=len(uniq))
    feat = np.full((len(uniq), X.shape[1]), np.nan)
    for j in range(X.shape[1]):
        x = X[:, j]
        ok = np.isfinite(x)
        s = np.bincount(inv[ok], weights=(ww * x)[ok], minlength=len(uniq))
        c = np.bincount(inv[ok], weights=ww[ok], minlength=len(uniq))
        feat[:, j] = np.where(c > 0, s / np.maximum(c, 1e-12), np.nan)
    for thr in THR:
        key = '0_1' if thr < 1 else '1_0'
        m, b, o = d['p' + key] >= d['cut' + key], d['base' + key], d['y'] >= thr

        def cnt(f):
            return [np.bincount(inv, weights=w * late * x, minlength=len(uniq)) for x in (f & o, ~f & o, f & ~o)]
        hm, mm, fm = cnt(m)
        hb, mb, fb = cnt(b)
        wet = hm + mm
        keep = wet >= min_wet
        csi_m = hm / np.maximum(hm + mm + fm, 1e-12)
        csi_b = hb / np.maximum(hb + mb + fb, 1e-12)
        if keep.sum() < 30:
            lines.append(f'\n=== {thr} mm/u: maar {keep.sum()} {unit} met genoeg regen, te weinig ===')
            continue
        diff = (csi_m - csi_b)[keep]
        vg_m, vg_b = ((hm + fm) / np.maximum(wet, 1e-12))[keep], ((hb + fb) / np.maximum(wet, 1e-12))[keep]
        worse = diff < -0.02
        lines.append(f'\n=== {thr} mm/u: {keep.sum()} {unit} met genoeg regen; model slechter (< -0,02) {worse.mean():.0%}, '
                     f'gelijk {(abs(diff) <= 0.02).mean():.0%}, beter {(diff > 0.02).mean():.0%}; mediaan {np.median(diff):+.3f} ===')
        # hoe verliest het model in de slechtere groepen: te nat of te droog?
        drier = worse & (vg_m < vg_b - 0.05)
        wetter = worse & (vg_m > vg_b + 0.05)
        lines.append(f'In de {unit} waar het model slechter is: in {drier.sum()} verwacht het minder regen dan {base_name} (te droog), '
                     f'in {wetter.sum()} meer (te nat), in {(worse & ~drier & ~wetter).sum()} ongeveer evenveel.')
        F = feat[keep]
        sw_k = sw[keep]
        lines.append(f'Wat de {unit} waar het model slechter is onderscheidt (0,50 = niets; boven 0,5: hoger als het model slechter is):')
        aucs = []
        for j, n in enumerate(names):
            if n in SKIP_IN_TREE:
                continue
            a = wauc(F[:, j], worse, np.ones(len(F)))
            if np.isfinite(a):
                aucs.append((a, n, j))
        aucs.sort(key=lambda a: -abs(a[0] - 0.5))
        for a, n, j in aucs[:10]:
            x = F[:, j]
            ok = np.isfinite(x)
            qs = sorted(set(np.quantile(x[ok], [0.2, 0.4, 0.6, 0.8])))
            edges = [-np.inf] + qs + [np.inf]
            bins = []
            for lo, hi in zip(edges[:-1], edges[1:]):
                s2 = ok & (x > lo) & (x <= hi)
                if s2.sum():
                    bins.append(f'{"≤" if lo == -np.inf else ">"}{(hi if lo == -np.inf else lo):.3g}: {worse[s2].mean():.0%}')
            lines.append(f'  {a:.2f}  {nice(n)}   [slechter per vijfde: {", ".join(bins)}]')
        # een kleine boom op de groepen
        tr = holdout_of_group(uniq[keep])
        feats = [j for j, n in enumerate(names) if n not in SKIP_IN_TREE]
        clf, rules = tree_rules(F[:, feats], [names[j] for j in feats], worse, np.ones(len(F)), tr, depth=2, min_frac=0.08)
        leaf = clf.apply(np.nan_to_num(F[:, feats], nan=-999.0))
        lines.append(f'Beslisboom (diepte 2) op de helft van de {unit}; per blad: deel van de {unit} en hoe vaak het model slechter is, geleerd | nagekeken:')
        for node, path in sorted(rules.items(), key=lambda kv: -worse[leaf == kv[0]].mean()):
            a_, b_ = (leaf == node) & tr, (leaf == node) & ~tr
            lines.append(f'  {a_.sum() / max(tr.sum(), 1):4.0%} slechter {worse[a_].mean() if a_.any() else np.nan:4.0%} | '
                         f'{b_.sum() / max((~tr).sum(), 1):4.0%} slechter {worse[b_].mean() if b_.any() else np.nan:4.0%}   als {fmt_rule(path)}')
        # de slechtste groepen
        order = np.argsort(diff)[:12]
        lines.append(f'De 12 slechtste {unit}:')
        col = {n: names.index(n) for n in ('maand', 'nl_nat', 'buien_binnen_50km', 'bui_opp_km2', 'h_korrelhagel_max_30', 'h_temp_2m', 'bew_snelheid_kmu', 'hoogte_max10_km')}
        for i in order:
            gid = uniq[keep][i]
            lab = gid if isinstance(gid, str) else (str(gid) if gid < 10**8 else dt.datetime.fromtimestamp(int(gid), UTC).strftime('%Y-%m-%d %H:%M'))
            f = F[i]
            lines.append(f'  {lab}: {diff[i]:+.3f}, verwacht/gemeten model {vg_m[i]:.2f} {base_name} {vg_b[i]:.2f} | maand {f[col["maand"]]:.0f}, '
                         f'beeld nat {f[col["nl_nat"]]:.2f}, buien binnen 50 km {f[col["buien_binnen_50km"]]:.1f}, bui {f[col["bui_opp_km2"]]:.0f} km2, '
                         f'korrelhagel {f[col["h_korrelhagel_max_30"]]:.2f}, {f[col["h_temp_2m"]]:.0f} °C, {f[col["bew_snelheid_kmu"]]:.0f} km/u, buitop {f[col["hoogte_max10_km"]]:.1f} km')


def dagen() -> None:
    """De trainingsjaren per dag, en (als de kenmerken er zijn) 2026 per uitgifte."""
    import nowcast_fasec as fc
    lines = ['Wanneer verliest het model? Per dag (trainingsjaren, tegen alleen verplaatsen) en per uitgifte (2026, tegen de KNMI-nowcast).',
             'Per groep de raakscore na 60 tot 120 minuten, en de omstandigheden: gemiddeld over de plekken met regen binnen 30 km.']
    z = np.load(os.path.join(out_dir(), 'jaren_0.2.npz'))
    cuts = json.loads(str(z['drempels']))
    dag = z['dag']
    year = np.where(dag <= int(fc.YEARS['J1'][1]), 'J1', np.where(dag <= int(fc.YEARS['J2'][1]), 'J2', 'J3'))
    L = z['L'].astype(np.int64)
    d = {'L': L, 'y': z['y'], 'w': z['gewicht'].astype(np.float64), 'p0_1': z['p0_1'], 'p1_0': z['p1_0'],
         'X': z['X'], 'namen': [str(x) for x in z['namen']], 'extra': extra_cols(z['t'], L)}
    for thr, key in ((0.1, '0_1'), (1.0, '1_0')):
        c = np.zeros(len(L), np.float32)
        for y_ in ('J1', 'J2', 'J3'):
            for l_, v in cuts[y_][str(thr)].items():
                c[(year == y_) & (L == int(l_))] = v
        d['cut' + key] = c
        d['base' + key] = np.nan_to_num(d['X'][:, d['namen'].index('r_bron')]) >= thr
    # genoeg regen: de gewichten zijn per dag zo gezet dat ze samen het hele gebied voorstellen; neem de dagen met minstens
    # 2 % nat na 60 tot 120 minuten
    late = (L >= LATE[0]) & (L <= LATE[1])
    tot = np.bincount(np.unique(dag, return_inverse=True)[1], weights=d['w'] * late)
    min_wet = 0.02 * np.median(tot)
    per_groep(lines, 'De trainingsjaren per dag (1.094 dagen), tegen alleen verplaatsen', 'dagen', dag, d, 'verplaatsen', min_wet,
              lambda u: (u % 2) == 0)
    # per maand: het verschil in raakscore
    for thr, key in ((0.1, '0_1'), (1.0, '1_0')):
        m, b, o = d['p' + key] >= d['cut' + key], d['base' + key], d['y'] >= thr
        month = d['extra'][:, 1]
        parts = []
        for mo in range(1, 13):
            s = late & (month == mo)
            ww = d['w'][s]
            hm = (ww * (m[s] & o[s])).sum(); am = (ww * (m[s] | o[s])).sum()
            hb = (ww * (b[s] & o[s])).sum(); ab = (ww * (b[s] | o[s])).sum()
            parts.append(f'{mo}: {hm / max(am, 1e-9) - hb / max(ab, 1e-9):+.3f}')
        lines.append(f'\nPer maand, {thr} mm/u, raakscore model min verplaatsen (gewogen): ' + ', '.join(parts))
    kdir = os.path.join(out_dir(), 'kenmerken2026')
    files = sorted(p for p in os.listdir(kdir) if p.endswith('.npz') and '.part.' not in p and p[:10] < NEW_FROM) if os.path.isdir(kdir) else []
    if files:
        r = rijen2026()
        keyr = {(int(t), int(L_), int(s)): i for i, (t, L_, s) in enumerate(zip(r['t'], r['L'], r['station']))}
        parts = [np.load(os.path.join(kdir, p)) for p in files]
        t = np.concatenate([q['t'] for q in parts]); L2 = np.concatenate([q['L'] for q in parts]).astype(np.int64)
        st = np.concatenate([q['station'] for q in parts])
        idx = np.array([keyr.get((int(a), int(b_), int(c)), -1) for a, b_, c in zip(t, L2, st)])
        ok = idx >= 0
        i2 = idx[ok]
        dr = leer_drempels()
        d2 = {'L': L2[ok], 'y': r['ob'][i2], 'w': np.ones(int(ok.sum())), 'p0_1': np.concatenate([q['p0_1'] for q in parts])[ok],
              'p1_0': np.concatenate([q['p1_0'] for q in parts])[ok], 'X': np.concatenate([q['X'] for q in parts])[ok],
              'namen': [str(x) for x in parts[0]['namen']], 'extra': extra_cols(t[ok], L2[ok])}
        for thr, key in ((0.1, '0_1'), (1.0, '1_0')):
            c = np.full(121, np.nan, np.float32)
            for l_, v in dr[str(thr)].items():
                c[int(l_)] = v
            d2['cut' + key] = c[d2['L']]
            d2['base' + key] = r['knmi'][i2] >= thr
        per_groep(lines, f'2026 per uitgifte ({len(files)} dagen), op de 52 stations, tegen de KNMI-nowcast', 'uitgiften', t[ok], d2,
                  'de KNMI-nowcast', 60, lambda u: np.array([dt.datetime.fromtimestamp(int(x), UTC).day % 2 == 0 for x in u]))
    text = '\n'.join(lines)
    print(text)
    with open(os.path.join(REPO, 'verificatie', 'nowcast', 'verlies-dagen.txt'), 'w', encoding='utf-8') as fh:
        fh.write(text + '\n')


def group_stats(g: np.ndarray, d: dict) -> tuple:
    """Per groep (dag of uitgifte): de omstandigheden (gemiddeld over de rijen met regen binnen 30 km van het bronpunt) en
    per drempel de raakscore van model en vergelijking na 60 tot 120 minuten."""
    uniq, inv = np.unique(g, return_inverse=True)
    w = d['w']
    late = (d['L'] >= LATE[0]) & (d['L'] <= LATE[1])
    ww = w * (np.nan_to_num(d['X'][:, d['namen'].index('r_nat30')]) > 0)
    F = {}
    for j, n in enumerate(list(d['namen']) + ['uur', 'maand']):
        x = d['X'][:, j] if j < len(d['namen']) else d['extra'][:, j - len(d['namen'])]
        ok = np.isfinite(x)
        s = np.bincount(inv[ok], weights=(ww * x)[ok], minlength=len(uniq))
        c = np.bincount(inv[ok], weights=ww[ok], minlength=len(uniq))
        F[n] = np.where(c > 0, s / np.maximum(c, 1e-12), np.nan)
    out = {}
    for thr in THR:
        key = '0_1' if thr < 1 else '1_0'
        m, b, o = d['p' + key] >= d['cut' + key], d['base' + key], d['y'] >= thr

        def cnt(f):
            return [np.bincount(inv, weights=w * late * x, minlength=len(uniq)) for x in (f & o, ~f & o, f & ~o)]
        hm, mm, fm = cnt(m)
        hb, mb, fb = cnt(b)
        out[thr] = dict(wet=hm + mm, diff=hm / np.maximum(hm + mm + fm, 1e-12) - hb / np.maximum(hb + mb + fb, 1e-12),
                        vg_m=(hm + fm) / np.maximum(hm + mm, 1e-12), vg_b=(hb + fb) / np.maximum(hb + mb, 1e-12))
    return uniq, F, out


WEERTYPES = [
    ('grote regengebieden (meer dan een kwart van het beeld nat)', lambda F: F['nl_nat'] >= 0.25),
    ('buiig, middelgrote buien (100 tot 2.000 km2)', lambda F: (F['bui_opp_km2'] > 100) & (F['bui_opp_km2'] <= 2000) & (F['nl_nat'] < 0.25)),
    ('koude buien (tot 6 °C, korrelhagel in HARMONIE)', lambda F: (F['h_temp_2m'] <= 6) & (F['h_korrelhagel_max_30'] > 0.02) & (F['nl_nat'] < 0.25)),
    ('kleine zomerbuien (vanaf 12 °C, buien tot 100 km2)', lambda F: (F['h_temp_2m'] >= 12) & (F['bui_opp_km2'] <= 100)),
    ('weinig regen, kleine buien (beeld minder dan 7 % nat, buien tot 100 km2)', lambda F: (F['nl_nat'] < 0.07) & (F['bui_opp_km2'] <= 100)),
]


def weertype_tabel(lines: list, title: str, unit: str, uniq, F, out, base_name: str, min_wet: dict) -> None:
    lines += ['', title]
    for thr in THR:
        k = out[thr]['wet'] >= min_wet[thr]
        dd = out[thr]['diff']
        lines.append(f'  {thr} mm/u, {k.sum()} {unit} met genoeg regen: model slechter (< -0,02) op {np.mean(dd[k] < -0.02):.0%}, mediaan {np.median(dd[k]):+.3f}')
        for lab, rule in WEERTYPES:
            with np.errstate(invalid='ignore'):
                s = k & rule(F)
            if s.sum() < 5:
                lines.append(f'    {lab:75s} {s.sum():4d} {unit}')
                continue
            worse = dd[s] < -0.02
            drier = worse & (out[thr]['vg_m'][s] < out[thr]['vg_b'][s] - 0.05)
            lines.append(f'    {lab:75s} {s.sum():4d} {unit}: slechter {worse.mean():4.0%} (waarvan te droog {drier.sum()} van {worse.sum()}), '
                         f'mediaan verschil {np.median(dd[s]):+.3f}, verwacht/gemeten model {np.median(out[thr]["vg_m"][s]):.2f} '
                         f'{base_name} {np.median(out[thr]["vg_b"][s]):.2f}')


def data_jaren() -> dict:
    import nowcast_fasec as fc
    z = np.load(os.path.join(out_dir(), 'jaren_0.2.npz'))
    cuts = json.loads(str(z['drempels']))
    dag = z['dag']
    year = np.where(dag <= int(fc.YEARS['J1'][1]), 'J1', np.where(dag <= int(fc.YEARS['J2'][1]), 'J2', 'J3'))
    L = z['L'].astype(np.int64)
    d = {'L': L, 'y': z['y'], 'w': z['gewicht'].astype(np.float64), 'p0_1': z['p0_1'], 'p1_0': z['p1_0'], 'dag': dag, 't': z['t'],
         'X': z['X'], 'namen': [str(x) for x in z['namen']], 'extra': extra_cols(z['t'], L)}
    for thr, key in ((0.1, '0_1'), (1.0, '1_0')):
        c = np.zeros(len(L), np.float32)
        for y_ in ('J1', 'J2', 'J3'):
            for l_, v in cuts[y_][str(thr)].items():
                c[(year == y_) & (L == int(l_))] = v
        d['cut' + key] = c
        d['base' + key] = np.nan_to_num(d['X'][:, d['namen'].index('r_bron')]) >= thr
    return d


def data_2026() -> dict | None:
    kdir = os.path.join(out_dir(), 'kenmerken2026')
    files = sorted(p for p in os.listdir(kdir) if p.endswith('.npz') and '.part.' not in p and p[:10] < NEW_FROM) if os.path.isdir(kdir) else []
    if not files:
        return None
    r = rijen2026()
    keyr = {(int(t), int(L_), int(s)): i for i, (t, L_, s) in enumerate(zip(r['t'], r['L'], r['station']))}
    parts = [np.load(os.path.join(kdir, p)) for p in files]
    t = np.concatenate([q['t'] for q in parts])
    L2 = np.concatenate([q['L'] for q in parts]).astype(np.int64)
    st = np.concatenate([q['station'] for q in parts])
    idx = np.array([keyr.get((int(a), int(b_), int(c)), -1) for a, b_, c in zip(t, L2, st)])
    ok = idx >= 0
    i2 = idx[ok]
    dr = leer_drempels()
    p01 = np.concatenate([q['p0_1'] for q in parts])[ok]
    d = {'L': L2[ok], 'y': r['ob'][i2], 'w': np.ones(int(ok.sum())), 'p0_1': p01,
         'p1_0': np.concatenate([q['p1_0'] for q in parts])[ok], 'X': np.concatenate([q['X'] for q in parts])[ok],
         'namen': [str(x) for x in parts[0]['namen']], 'extra': extra_cols(t[ok], L2[ok]), 't': t[ok], 'dag': r['dag'][i2],
         'n_dagen': len(files), 'controle': float(np.abs(p01 - r['p0_1_finale'][i2]).max())}
    for thr, key in ((0.1, '0_1'), (1.0, '1_0')):
        c = np.full(121, np.nan, np.float32)
        for l_, v in dr[str(thr)].items():
            c[int(l_)] = v
        d['cut' + key] = c[d['L']]
        d['base' + key] = r['knmi'][i2] >= thr
    return d


def weertype() -> None:
    lines = ['Per weertype: hoe vaak verliest het model? Trainingsjaren per dag (tegen alleen verplaatsen) en 2026 per uitgifte',
             '(tegen de KNMI-nowcast). Het weertype komt uit de omstandigheden van die dag of uitgifte, gemiddeld over de plekken met',
             'regen binnen 30 km. Een dag of uitgifte kan in meer dan één type vallen.']
    d = data_jaren()
    late = (d['L'] >= LATE[0]) & (d['L'] <= LATE[1])
    tot = np.bincount(np.unique(d['dag'], return_inverse=True)[1], weights=d['w'] * late)
    uniq, F, out = group_stats(d['dag'], d)
    weertype_tabel(lines, 'De trainingsjaren, per dag:', 'dagen', uniq, F, out, 'verplaatsen',
                   {0.1: 0.02 * np.median(tot), 1.0: 0.005 * np.median(tot)})
    d2 = data_2026()
    if d2 is not None:
        uniq, F, out = group_stats(d2['t'], d2)
        weertype_tabel(lines, f'2026 per uitgifte ({d2["n_dagen"]} dagen, 52 stations):', 'uitgiften', uniq, F, out, 'KNMI',
                       {0.1: 60, 1.0: 20})
    text = '\n'.join(lines)
    print(text)
    with open(os.path.join(REPO, 'verificatie', 'nowcast', 'verlies-weertype.txt'), 'w', encoding='utf-8') as fh:
        fh.write(text + '\n')


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('wat', choices=['snel', 'kenmerken', 'diep', 'jaren', 'dagen', 'weertype'])
    ap.add_argument('--processen', type=int, default=2)
    ap.add_argument('--deel', type=float, default=0.1)
    ap.add_argument('--alleen-jaren', action='store_true')
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    if a.wat == 'snel':
        snel()
    elif a.wat == 'kenmerken':
        kenmerken(a.processen)
    elif a.wat == 'jaren':
        jaren(a.deel)
    elif a.wat == 'diep':
        diep(a.alleen_jaren)
    elif a.wat == 'dagen':
        dagen()
    elif a.wat == 'weertype':
        weertype()
    else:
        raise SystemExit(f'{a.wat}: nog niet gebouwd')


if __name__ == '__main__':
    main()
