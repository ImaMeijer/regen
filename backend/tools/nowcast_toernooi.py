"""Het toernooi (17 december 2026): honderd verbeteringen van het model van fase C klein proberen, de beste bevestigen.

    python backend/tools/nowcast_toernooi.py lijst                 # de configuraties van ronde 1
    python backend/tools/nowcast_toernooi.py ronde1 [--alleen naam ...] [--versie v2]
    python backend/tools/nowcast_toernooi.py stand [--versie v3] [--ronde 2]   # het scorebord tot nu toe
    python backend/tools/nowcast_toernooi.py ronde2 [--alleen naam ...]          # bevestigen, op versie 3
    python backend/tools/nowcast_toernooi.py schoon [--versie v2] [--ronde 2]  # de winst op schone dagen en vanaf 2023
    python backend/tools/nowcast_toernooi.py bevdagen              # de bevestigingsdagen die in versie 3 nog ontbreken
    bash backend/tools/toernooi_verder.sh                          # verder na een pauze: kenmerken afmaken, dan ronde 2

Opzet (vault: Regenapp - Onderzoek regenverwachting twee uur, toernooiplan 17 december 2026):
- De trainingsjaren (oktober 2020 tot en met september 2023) zijn verdeeld in weken. Eén op de drie weken is zoekdag
  (ronde 0 en 1), de andere twee zijn bevestigingsdagen (ronde 2 en 3). Hele weken, omdat opeenvolgende dagen op elkaar
  lijken.
- Binnen de zoekdagen leert elke configuratie op twee jaren en wordt ze gescoord op het derde, drie keer. Elke tiende
  leerdag gaat apart voor het aantal bomen en de drempel (evenveel regen verwacht als er viel, per minuten vooruit).
- Het scorebord: de raakscore (CSI) na 60 tot 120 minuten, gewogen, bij 0,1 en 1 mm/u. Het hoofdgetal is het verschil
  met het huidige model (de basis), gemiddeld over beide drempels, gepaard op dezelfde rijen; het interval komt uit een
  bootstrap over dagen. Ernaast: het verschil met het venster, de CSI na 15 tot 45 minuten, en waar de fouten zitten.
- Ronde 0 meet de ruis: de basis tien keer met een ander zaad voor LightGBM (de leerrijen blijven dezelfde).
- De toetsperiode (vanaf juni 2026) en de kiesdagen van 2026 doen niet mee.

- Ronde 2 bevestigt de kanshebbers op de bevestigingsdagen (versie 3, 25 % van de rijen per dag, alles daarvan om van te
  leren), met dezelfde scores. De ruis daar: vier keer de basis, elke keer zonder een ander tiende van de leerrijen.
  In ronde 1 bleek de ruis van alleen een ander zaad te klein: kleine winsten kwamen op versie 3 niet terug.

Uitkomsten per configuratie in <data>/onderzoek/fasec/toernooi/ronde1.jsonl, ronde1_v3.jsonl en ronde2_v3.jsonl (een regel
per configuratie, hervat waar het gebleven was)."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))
import nowcast_fasec as fc  # noqa: E402
import nowcast_kenmerken as kk  # noqa: E402

THRS = (0.1, 1.0)
EARLY, LATE = (15, 45), (60, 120)
BASE = dict(num_leaves=255, min_child_samples=2000, learning_rate=0.08, subsample=0.7, subsample_freq=1, colsample_bytree=0.7,
            reg_lambda=5.0, n_estimators=3000, verbose=-1, n_jobs=8)
TRAIN_FRAC = 0.5        # van de geladen rijen (die zelf 50 % van een dag zijn): 25 % van de rijen om te leren
R2_FRAC = 0.25          # ronde 2: 25 % van de rijen van elke bevestigingsdag, allemaal om van te leren (twee keer zoveel als ronde 1)


def out_dir() -> str:
    d = os.path.join(fc.out_dir(), 'toernooi')
    os.makedirs(d, exist_ok=True)
    return d


def is_search_day(d: str) -> bool:
    day = dt.datetime.strptime(d, '%Y%m%d').date()
    return ((day - dt.date(2020, 9, 28)).days // 7) % 3 == 0


def search_days(year: str) -> list[str]:
    return [d for d in fc.days_of(year) if is_search_day(d)]


# ---------------------------------------------------------------- afgeleide kenmerken (uit wat er al is)
def derived(X: np.ndarray, names: list[str]) -> tuple[np.ndarray, list[str]]:
    c = lambda n: X[:, names.index(n)]  # noqa: E731
    new = {
        'af_groei_rel_15': c('d_gem10_m15') / (c('r_gem10_m15') + 0.1),
        'af_groei_rel_30': c('d_gem10_m30') / (c('r_gem10_m30') + 0.1),
        'af_groei_rel_60': c('d_gem10_m60') / (c('r_gem10_m60') + 0.1),
        'af_h_min_radar_30': c('h_regen_30') - c('r_gem30'),
        'af_h_min_radar_10': c('h_regen_10') - c('r_gem10'),
        'af_kern_deel': c('r_gem3') / (c('r_gem30') + 0.05),
        'af_venster_min_nat10': c('venster_nat') - c('r_nat10'),
        'af_bron_min_plek': c('r_gem10') - c('p_gem10'),
        'af_zwaar_net_weg': ((np.nan_to_num(c('r_max30_m60')) >= 5) & (np.nan_to_num(c('r_max30')) < 5)).astype(np.float32),
        'af_zwaar_m30_weg': ((np.nan_to_num(c('r_max30_m30')) >= 5) & (np.nan_to_num(c('r_max30')) < 5)).astype(np.float32),
        'af_hoogte_per_sterkte': c('hoogte_max10_km') / np.log1p(c('r_max10') + 0.1),
        'af_wind_min_beweging': np.hypot(c('h_wind_oost_300m') - c('bew_oost_kmu'), c('h_wind_zuid_300m') - c('bew_zuid_kmu')),
        'af_station_min_h_temp': c('st_temp') - c('h_temp_2m'),
        'af_station_min_h_dauw': c('st_dauwpunt') - c('h_dauwpunt_2m'),
        'af_nl_nat_trend': c('nl_nat') - c('nl_nat_m60'),
    }
    return np.concatenate([X, np.stack(list(new.values()), 1).astype(np.float32)], 1), names + list(new)


# ---------------------------------------------------------------- de configuraties
def earlier(n: str) -> bool:
    return re.search(r'_m(15|30|60|120)$', n) is not None


SELECT = {
    'alle': lambda n: not n.startswith('af_'),
    'zonder stations': lambda n: not n.startswith(('st_', 'af_')),
    'zonder tijd en plek': lambda n: n not in ('zon_uur_sin', 'zon_uur_cos', 'dag_sin', 'dag_cos', 'land', 'kust_km', 'hoogte_m') and not n.startswith('af_'),
    'zonder HARMONIE-lucht': lambda n: not n.startswith('af_') and not (n.startswith('h_') and not n.startswith(('h_regen', 'h_nat', 'h_leeftijd'))),
    'zonder HARMONIE': lambda n: not n.startswith(('h_', 'af_')),
    'zonder bui en kern': lambda n: not n.startswith(('bui_', 'kern_', 'buien_', 'kernen_', 'af_')) or earlier(n),
    'zonder hoogte': lambda n: not n.startswith(('hoogte_', 'hoog_', 'd_hoogte', 'af_')) or n == 'hoogte_m',
    'zonder beweging': lambda n: not n.startswith(('bew_', 'verplaatsen_', 'af_')),
    'licht: radar en HARMONIE-regen': lambda n: not n.startswith(('st_', 'af_', 'hoogte_', 'hoog_', 'd_hoogte')) and not (n.startswith('h_') and not n.startswith(('h_regen', 'h_nat', 'h_leeftijd'))),
    'alleen radar': lambda n: not n.startswith(('st_', 'h_', 'af_', 'hoogte_', 'hoog_', 'd_hoogte')),
    'zonder 120 min terug': lambda n: not n.endswith('_m120') and not n.startswith('af_'),
    'zonder r_ van de plek': lambda n: not n.startswith(('p_', 'af_')),
    # versie 3: de kolommen van versie 2, en de groepen van de bouwers A, B en C
    'v2': lambda n: not n.startswith(('af_', 'xa_', 'xb_', 'xc_')),
    'v2+A': lambda n: not n.startswith(('af_', 'xb_', 'xc_')),
    'v2+B': lambda n: not n.startswith(('af_', 'xa_', 'xc_')),
    'v2+C': lambda n: not n.startswith(('af_', 'xa_', 'xb_')),
    'v2+A+B': lambda n: not n.startswith(('af_', 'xc_')),
    'v2+A+B+C': lambda n: not n.startswith('af_'),
    'v2+B, groei zonder vaste plek': lambda n: not n.startswith(('af_', 'xa_', 'xc_')) and not re.match(r'xb_groei\d+_(p5|p15|n_p)$', n),
}
AF_GROUPS = {
    'groei relatief': ('af_groei_rel_15', 'af_groei_rel_30', 'af_groei_rel_60'),
    'HARMONIE min radar': ('af_h_min_radar_30', 'af_h_min_radar_10'),
    'vorm van de regen': ('af_kern_deel', 'af_venster_min_nat10', 'af_bron_min_plek'),
    'zware regen net weg (exp. 7)': ('af_zwaar_net_weg', 'af_zwaar_m30_weg'),
    'hoogte per sterkte': ('af_hoogte_per_sterkte',),
    'wind tegen beweging': ('af_wind_min_beweging',),
    'station tegen HARMONIE': ('af_station_min_h_temp', 'af_station_min_h_dauw'),
    'trend over het hele beeld': ('af_nl_nat_trend',),
}
MONO = ('venster_nat', 'venster_mm1', 'r_nat10', 'r_nat30', 'r_gem10', 'r_gem30', 'r_bron', 'r_mm1_10', 'r_mm1_30')


def configs_v3() -> list[dict]:
    """Op versie 3 (met het herstel van de radarfout en de kenmerken van A, B en C): wat elke groep toevoegt."""
    out = [dict(naam='basis', groep='basis', kies='v2')]
    out += [dict(naam=f'ruis {k}', groep='ruis', kies='v2', zaad=k) for k in range(1, 6)]
    out += [dict(naam=f'groep: {k}', groep='groepen', kies=k) for k in ('v2+A', 'v2+B', 'v2+C', 'v2+A+B', 'v2+A+B+C', 'v2+B, groei zonder vaste plek')]
    out += [dict(naam='groep: v2+A+B+C, trager leren', groep='groepen', kies='v2+A+B+C', params=dict(learning_rate=0.02)),
            dict(naam='basis, trager leren', groep='groepen', kies='v2', params=dict(learning_rate=0.02)),
            dict(naam='basis, zonder doelbeelden die een kopie zijn', groep='groepen', kies='v2', gewicht='kopie0'),
            dict(naam='groep: v2+A+B+C, zonder doelbeelden die een kopie zijn', groep='groepen', kies='v2+A+B+C', gewicht='kopie0')]
    # ronde 1 nog eens, op versie 3: de kanshebbers van versie 2 (de radarfout kan de stand daar vertekend hebben),
    # en combinaties met de groepen van A, B en C
    inst = {c['naam']: c['params'] for c in configs() if c['groep'] == 'instellingen' and 'params' in c}
    slow = dict(learning_rate=0.02)
    out += [dict(naam=f'{k}', groep='instellingen', kies='v2', params=inst[k])
            for k in ('instelling 7', 'instelling 18', 'instelling 2', 'instelling 20', 'instelling 13', 'kleine bomen, veel')]
    out += [dict(naam='voorbeelden: gewicht gedempt (wortel)', groep='voorbeelden', kies='v2', gewicht='wortel'),
            dict(naam='voorbeelden: kernen in de buurt dubbel', groep='voorbeelden', kies='v2', gewicht='kernen'),
            dict(naam='voorbeelden: alleen plekken met regen in de buurt', groep='voorbeelden', kies='v2', gewicht='dichtbij'),
            dict(naam='gegevens: alle afgeleide', groep='gegevens', kies='v2', afgeleid=list(AF_GROUPS)),
            dict(naam='gegevens: afgeleid vorm van de regen', groep='gegevens', kies='v2', afgeleid=['vorm van de regen']),
            dict(naam='gegevens: zonder bui en kern', groep='gegevens', kies='zonder bui en kern', en='v2'),
            dict(naam='gegevens: de 60 belangrijkste', groep='gegevens', top=60),
            dict(naam='gegevens: de 100 belangrijkste', groep='gegevens', top=100),
            dict(naam='doel: vier klassen', groep='doel', kies='v2', doel='klassen')]
    out += [dict(naam='combinatie: v2+A, trager leren', groep='combinatie', kies='v2+A', params=slow),
            dict(naam='combinatie: v2+A+B, trager leren', groep='combinatie', kies='v2+A+B', params=slow),
            dict(naam='combinatie: v2+A+B+C, instelling 7', groep='combinatie', kies='v2+A+B+C', params=inst['instelling 7']),
            dict(naam='combinatie: v2+A+B+C, trager leren, gewicht wortel', groep='combinatie', kies='v2+A+B+C', params=slow, gewicht='wortel'),
            dict(naam='combinatie: v2+A+B+C, trager leren, alle afgeleide', groep='combinatie', kies='v2+A+B+C', params=slow,
                 afgeleid=list(AF_GROUPS)),
            dict(naam='combinatie: v2+A+B+C, trager leren, kernen dubbel', groep='combinatie', kies='v2+A+B+C', params=slow, gewicht='kernen'),
            dict(naam='combinatie: v2+A+B+C, nog trager leren (0,01)', groep='combinatie', kies='v2+A+B+C', params=dict(learning_rate=0.01))]
    return out


# De namen uit ronde 1 op versie 3 die doorgaan (gekozen op 18 december 2026). Eerst de kern en de
# twee beste aanvullingen, dan de eenvoudiger varianten, dan de controles: wat de instellingen
# zonder nieuwe kenmerken geven, wat de nieuwe kenmerken zonder trager leren geven, en de 100
# belangrijkste kenmerken als uitgenodigde eenvoudige kandidaat.
RONDE2: list[str] = [
    'groep: v2+A+B+C, trager leren',
    'combinatie: v2+A+B+C, trager leren, kernen dubbel',
    'combinatie: v2+A+B+C, trager leren, gewicht wortel',
    'combinatie: v2+A+B, trager leren',
    'combinatie: v2+A, trager leren',
    'combinatie: v2+A+B+C, instelling 7',
    'combinatie: v2+A+B+C, nog trager leren (0,01)',
    'basis, trager leren',
    'instelling 7',
    'groep: v2+A+B+C',
    'gegevens: de 100 belangrijkste',
]


def configs_r2() -> list[dict]:
    """Ronde 2: de basis, vier keer de ruis, en de kanshebbers uit ronde 1 op versie 3."""
    pool = {c['naam']: c for c in configs_v3()}
    out = [pool['basis']] + [dict(naam=f'ruis {k}', groep='ruis', kies='v2', zaad=k, leerdeel=0.9) for k in range(1, 5)]
    return out + [pool[n] for n in RONDE2]


def configs() -> list[dict]:
    out = [dict(naam='basis', groep='basis')]
    rng = np.random.default_rng(20261217)
    grid = dict(num_leaves=[31, 63, 127, 255, 511], min_child_samples=[200, 500, 2000, 5000], learning_rate=[0.03, 0.08, 0.15],
                colsample_bytree=[0.3, 0.5, 0.7, 1.0], subsample=[0.5, 0.7, 1.0], reg_lambda=[0.0, 5.0, 50.0], max_bin=[63, 255],
                min_split_gain=[0.0, 0.01], path_smooth=[0.0, 10.0])
    seen = set()
    while len(seen) < 21:
        p = {k: v[int(rng.integers(len(v)))] for k, v in grid.items()}
        key = tuple(sorted(p.items()))
        if key not in seen:
            seen.add(key)
            out.append(dict(naam=f'instelling {len(seen)}', groep='instellingen', params=p))
    out += [dict(naam='extra trees', groep='instellingen', params=dict(extra_trees=True)),
            dict(naam='trager leren', groep='instellingen', params=dict(learning_rate=0.02)),
            dict(naam='kleine bomen, veel', groep='instellingen', params=dict(num_leaves=15, learning_rate=0.05)),
            dict(naam='monotoon in de regen rond het bronpunt', groep='instellingen', monotoon=True)]
    out += [dict(naam='doel: hoeveel regen (log, kwadraat)', groep='doel', doel='log'),
            dict(naam='doel: hoeveel regen (tweedie 1,2)', groep='doel', doel='tweedie', power=1.2),
            dict(naam='doel: hoeveel regen (tweedie 1,5)', groep='doel', doel='tweedie', power=1.5),
            dict(naam='doel: hoeveel regen (huber, log)', groep='doel', doel='huber'),
            dict(naam='doel: vier klassen', groep='doel', doel='klassen'),
            dict(naam='doel: regen in 3x3 cellen', groep='doel', doel='naast'),
            dict(naam='doel: aparte modellen voor uur 1 en uur 2', groep='doel', split='uur'),
            dict(naam='doel: een model per minuten vooruit (4 groepen)', groep='doel', split='vier'),
            dict(naam='doel: binair met positief gewicht 2', groep='doel', params=dict(scale_pos_weight=2.0)),
            dict(naam='doel: vier klassen, kleine bomen', groep='doel', doel='klassen', params=dict(num_leaves=63, min_child_samples=500))]
    out += [dict(naam=f'gegevens: {k}', groep='gegevens', kies=k) for k in SELECT if k != 'alle' and not k.startswith('v2')]
    out += [dict(naam=f'gegevens: de {k} belangrijkste', groep='gegevens', top=k) for k in (20, 40, 60, 100)]
    out += [dict(naam='gegevens: alle afgeleide', groep='gegevens', afgeleid=list(AF_GROUPS))]
    out += [dict(naam=f'gegevens: afgeleid {k}', groep='gegevens', afgeleid=[k]) for k in AF_GROUPS]
    out += [dict(naam='gegevens: licht plus afgeleid', groep='gegevens', kies='licht: radar en HARMONIE-regen', afgeleid=list(AF_GROUPS)),
            dict(naam='gegevens: alleen radar plus groei relatief', groep='gegevens', kies='alleen radar', afgeleid=['groei relatief'])]
    out += [dict(naam='voorbeelden: kernen in de buurt dubbel', groep='voorbeelden', gewicht='kernen'),
            dict(naam='voorbeelden: kernen in de buurt drie keer', groep='voorbeelden', gewicht='kernen3'),
            dict(naam='voorbeelden: late minuten dubbel', groep='voorbeelden', gewicht='laat'),
            dict(naam='voorbeelden: alleen plekken met regen in de buurt', groep='voorbeelden', gewicht='dichtbij'),
            dict(naam='voorbeelden: zonder gewicht', groep='voorbeelden', gewicht='geen'),
            dict(naam='voorbeelden: gewicht gedempt (wortel)', groep='voorbeelden', gewicht='wortel'),
            dict(naam='voorbeelden: zomer en winter apart', groep='voorbeelden', split='seizoen'),
            dict(naam='voorbeelden: buiig en niet-buiig apart', groep='voorbeelden', split='buiig'),
            dict(naam='voorbeelden: rand van de regen dubbel', groep='voorbeelden', gewicht='rand'),
            dict(naam='voorbeelden: bronpunt nat dubbel', groep='voorbeelden', gewicht='bron'),
            dict(naam='voorbeelden: dag en nacht apart', groep='voorbeelden', split='dag'),
            dict(naam='voorbeelden: meer rijen om van te leren (alle geladen)', groep='voorbeelden', meer=True),
            dict(naam='voorbeelden: kernen dubbel, zonder gewicht', groep='voorbeelden', gewicht='kernen_geen'),
            dict(naam='voorbeelden: laat dubbel en kernen dubbel', groep='voorbeelden', gewicht='laat_kernen'),
            dict(naam='voorbeelden: rand dubbel en bron dubbel', groep='voorbeelden', gewicht='rand_bron')]
    out += [dict(naam='na: stapelen met het venster', groep='na', na='stapel'),
            dict(naam='na: stapelen met het venster en de situatie', groep='na', na='stapel_situatie'),
            dict(naam='na: drempel per situatie', groep='na', na='drempel_situatie'),
            dict(naam='na: drempel per seizoen', groep='na', na='drempel_seizoen'),
            dict(naam='na: drempel per dag en nacht', groep='na', na='drempel_dag'),
            dict(naam='na: venster in het eerste half uur', groep='na', na='venster_vroeg'),
            dict(naam='na: gemiddelde met het venster', groep='na', na='gemiddeld'),
            dict(naam='na: drempel per situatie en seizoen', groep='na', na='drempel_situatie_seizoen'),
            dict(naam='na: stapelen met venster, bronpunt en buren', groep='na', na='stapel_breed'),
            dict(naam='na: alle afgeleide en stapelen', groep='na', na='stapel', afgeleid=list(AF_GROUPS))]
    # ronde 0 (de ruis) direct na de basis, zodat de stand al vroeg iets zegt
    return out[:1] + [dict(naam=f'ruis {k}', groep='ruis', zaad=k) for k in range(1, 11)] + out[1:]


# ---------------------------------------------------------------- leren en voorspellen
def situation(X, names) -> np.ndarray:
    c = lambda n: X[:, names.index(n)]  # noqa: E731
    rb = np.nan_to_num(c('r_bron'), nan=-1)
    unknown = (rb < 0) | ~(np.nan_to_num(c('r_geldig30')) >= 0.9)
    return np.where(unknown, 4, np.where(rb >= 0.1, 3, np.where(c('r_max10') >= 0.1, 2, np.where(c('r_max30') >= 0.1, 1, 0)))).astype(np.int8)


def weights(cfg, X, names, m) -> np.ndarray:
    w = m['gewicht'].astype(np.float64)
    kind = cfg.get('gewicht', 'normaal')
    c = lambda n: X[:, names.index(n)]  # noqa: E731
    near_core = np.nan_to_num(c('kern_rand_km'), nan=-999) >= -30
    sit = situation(X, names)
    late = m['minuten'] >= 60
    if kind in ('geen', 'kernen_geen'):
        w = np.ones(len(w))
    if kind == 'wortel':
        w = np.sqrt(w)
    if kind in ('kernen', 'kernen_geen', 'laat_kernen'):
        w = w * np.where(near_core, 2.0, 1.0)
    if kind == 'kernen3':
        w = w * np.where(near_core, 3.0, 1.0)
    if kind in ('laat', 'laat_kernen'):
        w = w * np.where(late, 2.0, 1.0)
    if kind in ('rand', 'rand_bron'):
        w = w * np.where(sit == 2, 2.0, 1.0)
    if kind in ('bron', 'rand_bron'):
        w = w * np.where(sit == 3, 2.0, 1.0)
    if kind == 'kopie0':
        w = w * (m['y_kopie'] == 0)
    if kind == 'dichtbij':
        w = w * (m['soort'] == 1)
    return w


def part_of(cfg, X, names, m) -> np.ndarray:
    """Voor modellen die per deel leren: het deel van elke rij."""
    split = cfg.get('split')
    c = lambda n: X[:, names.index(n)]  # noqa: E731
    if split == 'uur':
        return (m['minuten'] > 60).astype(np.int8)
    if split == 'vier':
        return np.minimum((m['minuten'] - 1) // 30, 3).astype(np.int8)
    if split == 'seizoen':
        return (np.isin((m['dag'] // 100) % 100, (4, 5, 6, 7, 8, 9))).astype(np.int8)
    if split == 'buiig':
        return (np.nan_to_num(c('nl_kernen')) >= 10).astype(np.int8)
    if split == 'dag':
        return (np.nan_to_num(c('zon_uur_cos')) < 0).astype(np.int8)
    return np.zeros(len(X), np.int8)


def fit_predict(cfg, thr, Xa, ya_mm, wa, calib, Xb_list, cols, part_a, parts_b):
    """Leer op Xa (niet op calib), geef de score voor elk van de Xb's. Per deel een eigen model als de configuratie dat zegt."""
    import lightgbm as lgb
    params = dict(BASE, **cfg.get('params', {}))
    if cfg.get('zaad'):
        params['seed'] = cfg['zaad']
    doel = cfg.get('doel', 'binair')
    if doel == 'binair':
        y = (ya_mm >= thr).astype(np.int8)
    elif doel == 'naast':
        y = (cfg['_y3'] >= thr).astype(np.int8)
    elif doel == 'klassen':
        y = np.digitize(ya_mm, (0.1, 1.0, 5.0)).astype(np.int8)
        params.update(objective='multiclass', num_class=4)
    elif doel == 'tweedie':
        y = np.clip(ya_mm, 0, 100)
        params.update(objective='tweedie', tweedie_variance_power=cfg['power'])
    else:
        y = np.log1p(np.clip(ya_mm, 0, 100))
        params.update(objective='huber' if doel == 'huber' else 'regression', **({'alpha': 0.5} if doel == 'huber' else {}))
    if cfg.get('monotoon'):
        params['monotone_constraints'] = [1 if Xa_name in MONO else 0 for Xa_name in cfg['_names_used']]
        params['monotone_constraints_method'] = 'intermediate'
    outs = [np.zeros(len(x)) for x in Xb_list]
    iters = []
    for part in np.unique(part_a):
        sa = part_a == part
        model = (lgb.LGBMClassifier if doel in ('binair', 'naast', 'klassen') else lgb.LGBMRegressor)(**params)
        fit_rows, cal_rows = sa & ~calib, sa & calib
        model.fit(Xa[fit_rows][:, cols], y[fit_rows], sample_weight=wa[fit_rows], eval_set=[(Xa[cal_rows][:, cols], y[cal_rows])],
                  eval_sample_weight=[wa[cal_rows]], callbacks=[lgb.early_stopping(50, verbose=False)])
        iters.append(int(model.best_iteration_ or params['n_estimators']))
        for k, (Xb, pb) in enumerate(zip(Xb_list, parts_b)):
            sb = pb == part
            if not sb.any():
                continue
            if doel == 'klassen':
                pr = model.predict_proba(Xb[sb][:, cols], num_iteration=model.best_iteration_)
                outs[k][sb] = pr[:, 1:].sum(1) if thr < 1 else pr[:, 2:].sum(1)
            elif doel in ('binair', 'naast'):
                outs[k][sb] = model.predict_proba(Xb[sb][:, cols], num_iteration=model.best_iteration_)[:, 1]
            else:
                outs[k][sb] = model.predict(Xb[sb][:, cols], num_iteration=model.best_iteration_)
    return outs, iters


def cuts_for(score, ob, w, lead, keys=None):
    """De drempel per minuten vooruit (en per sleutel), zo dat er gewogen evenveel nat verwacht wordt als er viel."""
    out = {}
    for L in kk.LEADS:
        s = lead == L
        out[(L, -1)] = fc.bias_cut(score[s], ob[s], w[s])        # terugval als een deel te weinig regen heeft
        if keys is not None:
            for k in np.unique(keys):
                sk = s & (keys == k)
                if (ob[sk]).sum() >= 30 and (~ob[sk]).sum() >= 30:
                    out[(L, int(k))] = fc.bias_cut(score[sk], ob[sk], w[sk])
    return out


def apply_cuts(score, cuts, lead, keys=None):
    keys = np.zeros(len(score), np.int8) if keys is None else keys
    cut = np.array([cuts.get((int(L), int(k)), cuts[(int(L), -1)]) for L, k in zip(lead, keys)])
    return np.nan_to_num(score, nan=-1e9) >= cut


def tally(fcast, ob, w, lead, day, sit):
    """Tellingen: per minuten vooruit, per dag (laat), per situatie (laat)."""
    late = (lead >= LATE[0]) & (lead <= LATE[1])
    per_lead = {int(L): fc.counts(fcast[lead == L], ob[lead == L], w[lead == L]).tolist() for L in kk.LEADS}
    days = np.unique(day)
    per_day = {int(d): fc.counts(fcast[late & (day == d)], ob[late & (day == d)], w[late & (day == d)]).tolist() for d in days}
    per_sit = {int(g): fc.counts(fcast[late & (sit == g)], ob[late & (sit == g)], w[late & (sit == g)]).tolist() for g in range(5)}
    return {'lead': per_lead, 'dag': per_day, 'situatie': per_sit}


def run_config(cfg, data, importance=None) -> dict:
    """Een configuratie op de drie jaren van de zoekdagen."""
    from sklearn.linear_model import LogisticRegression
    X_all, names_all, m = data['X'], data['names'], data['m']
    names = list(names_all)
    use_af = cfg.get('afgeleid')
    if use_af:
        wanted = set(n for g in use_af for n in AF_GROUPS[g])
        cols = [i for i, n in enumerate(names) if SELECT[cfg.get('kies', 'alle')](n) or n in wanted]
    elif cfg.get('top'):
        cols = [names.index(n) for n in importance[:cfg['top']]]
    else:
        cols = [i for i, n in enumerate(names) if SELECT[cfg.get('kies', 'alle')](n)]
    if cfg.get('en'):                     # en ook binnen deze keuze (op versie 3: alleen de kolommen van versie 2)
        cols = [i for i in cols if SELECT[cfg['en']](names[i])]
    cfg['_names_used'] = [names[i] for i in cols]
    sit_all = data['sit']
    result = {'naam': cfg['naam'], 'groep': cfg['groep'], 'kenmerken': len(cols), 'jaren': {}}
    t0 = time.time()
    for year in fc.YEARS:
        tr = (data['jaar'] != year) & (data['leer'] | bool(cfg.get('meer')))
        if cfg.get('leerdeel'):          # ruis van ronde 2: zonder een ander deel van de leerrijen
            tr &= np.random.default_rng(cfg['zaad']).random(len(tr)) < cfg['leerdeel']
        te = data['jaar'] == year
        Xa, Xb = X_all[tr], X_all[te]
        ma = {k: v[tr] for k, v in m.items()}
        mb = {k: v[te] for k, v in m.items()}
        calib = fc.split_calib(ma['dag'])
        wa, wb = weights(cfg, Xa, names, ma), mb['gewicht'].astype(np.float64)
        wcal = ma['gewicht'].astype(np.float64)
        cfg['_y3'] = ma['y_3x3']
        pa_part, pb_part = part_of(cfg, Xa, names, ma), part_of(cfg, Xb, names, mb)
        sit_a, sit_b = sit_all[tr], sit_all[te]
        result['jaren'][year] = {}
        for thr in THRS:
            (pa, pb), iters = fit_predict(cfg, thr, Xa, ma['y'], wa, calib, [Xa, Xb], cols, pa_part, [pa_part, pb_part])
            oa, ob = ma['y'] >= thr, mb['y'] >= thr
            vname = 'venster_nat' if thr < 1 else 'venster_mm1'
            va, vb = np.nan_to_num(Xa[:, names.index(vname)], nan=-1), np.nan_to_num(Xb[:, names.index(vname)], nan=-1)
            na = cfg.get('na')
            keys_a = keys_b = None
            if na and na.startswith('stapel'):
                def stack(p, X, sit):
                    lp = np.log(np.clip(p, 1e-5, 1 - 1e-5) / (1 - np.clip(p, 1e-5, 1 - 1e-5))) if cfg.get('doel', 'binair') in ('binair', 'naast', 'klassen') else p
                    v = np.nan_to_num(X[:, names.index(vname)], nan=-1)
                    parts = [lp, v, (np.nan_to_num(X[:, names.index('r_bron')], nan=-1) >= thr).astype(float)]
                    if na == 'stapel_situatie':
                        parts += [(sit == g).astype(float) for g in range(4)]
                    if na == 'stapel_breed':
                        parts += [np.nan_to_num(X[:, names.index(n)]) for n in ('r_nat10', 'r_nat30', 'p_nat10')]
                    return np.stack(parts, 1)
                new_a, new_b = np.zeros(len(pa)), np.zeros(len(pb))
                for L in kk.LEADS:
                    s_cal, s_a, s_b = calib & (ma['minuten'] == L), ma['minuten'] == L, mb['minuten'] == L
                    if oa[s_cal].all() or not oa[s_cal].any():        # te weinig om te stapelen: laat het model staan
                        new_a[s_a], new_b[s_b] = pa[s_a], pb[s_b]
                        continue
                    lr = LogisticRegression(max_iter=300).fit(stack(pa[s_cal], Xa[s_cal], sit_a[s_cal]), oa[s_cal], sample_weight=wcal[s_cal])
                    new_a[s_a] = lr.predict_proba(stack(pa[s_a], Xa[s_a], sit_a[s_a]))[:, 1]
                    new_b[s_b] = lr.predict_proba(stack(pb[s_b], Xb[s_b], sit_b[s_b]))[:, 1]
                pa, pb = new_a, new_b
            elif na == 'gemiddeld':
                pa, pb = 0.5 * pa + 0.5 * np.clip(va, 0, 1), 0.5 * pb + 0.5 * np.clip(vb, 0, 1)
            if na in ('drempel_situatie', 'drempel_situatie_seizoen'):
                keys_a, keys_b = sit_a.astype(np.int8), sit_b.astype(np.int8)
            if na in ('drempel_seizoen', 'drempel_situatie_seizoen'):
                sa_ = np.isin((ma['dag'] // 100) % 100, (4, 5, 6, 7, 8, 9)).astype(np.int8)
                sb_ = np.isin((mb['dag'] // 100) % 100, (4, 5, 6, 7, 8, 9)).astype(np.int8)
                keys_a = sa_ if keys_a is None else keys_a * 2 + sa_
                keys_b = sb_ if keys_b is None else keys_b * 2 + sb_
            if na == 'drempel_dag':
                keys_a = (np.nan_to_num(Xa[:, names.index('zon_uur_cos')]) < 0).astype(np.int8)
                keys_b = (np.nan_to_num(Xb[:, names.index('zon_uur_cos')]) < 0).astype(np.int8)
            ca = cuts_for(pa[calib], oa[calib], wcal[calib], ma['minuten'][calib], None if keys_a is None else keys_a[calib])
            fb = apply_cuts(pb, ca, mb['minuten'], keys_b)
            if na == 'venster_vroeg':
                cv = cuts_for(va[calib], oa[calib], wcal[calib], ma['minuten'][calib])
                early = mb['minuten'] <= 30
                fb = np.where(early, apply_cuts(vb, cv, mb['minuten']), fb)
            res = {'model': tally(fb, ob, wb, mb['minuten'], mb['dag'], sit_b), 'bomen': iters}
            if cfg['naam'] == 'basis':
                cv = cuts_for(va[calib], oa[calib], wcal[calib], ma['minuten'][calib])
                res['venster'] = tally(apply_cuts(vb, cv, mb['minuten']), ob, wb, mb['minuten'], mb['dag'], sit_b)
                rb = np.nan_to_num(Xb[:, names.index('r_bron')], nan=-1) >= thr
                res['verplaatst'] = tally(rb, ob, wb, mb['minuten'], mb['dag'], sit_b)
            result['jaren'][year][str(thr)] = res
    result['seconden'] = round(time.time() - t0)
    for k in ('_names_used', '_y3'):
        cfg.pop(k, None)
    return result


def missing_confirm_days(version: str = 'v3') -> tuple[list[str], int]:
    """De bevestigingsdagen (de dagen van versie 2 buiten de zoekweken) die in deze versie nog geen kenmerken hebben."""
    old = kk.VERSION
    kk.VERSION = 'v2'
    want = sorted(d for y in fc.YEARS for d in fc.days_of(y) if not is_search_day(d))
    kk.VERSION = version
    have = {d for y in fc.YEARS for d in fc.days_of(y)}
    kk.VERSION = old
    return [d for d in want if d not in have], len(want)


def load_days(version: str | None, search: bool, frac: float, train_frac: float):
    """De zoekdagen (ronde 1) of de bevestigingsdagen (ronde 2): een vaste fractie van de rijen per dag, daarvan een vaste
    trekking om van te leren."""
    if not search and version not in (None, 'v2'):
        # De dagen komen uit wat er in de map staat: zolang de kenmerken nog worden berekend, zou ronde 2 stil op een deel draaien.
        missing, n_want = missing_confirm_days(version)
        if missing:
            raise SystemExit(f'{len(missing)} van de {n_want} bevestigingsdagen ontbreken nog in {version}')
    if version:
        kk.VERSION = version
    Xs, ms, years, names = [], [], [], None
    for year in fc.YEARS:
        days = [d for d in fc.days_of(year) if is_search_day(d) == search]
        X, names, m = fc.load(days, frac)
        Xs.append(X), ms.append(m), years.append(np.full(len(X), year))
    X = np.concatenate(Xs)
    m = {k: np.concatenate([mm[k] for mm in ms]) for k in ms[0]}
    X, names = derived(X, names)
    learn = np.random.default_rng(1217).random(len(X)) < train_frac
    return {'X': X, 'names': names, 'm': m, 'jaar': np.concatenate(years), 'leer': learn, 'sit': situation(X, names)}


def load_search(version: str | None):
    """Alle zoekdagen, 50 % van de rijen per dag; daarvan de helft om van te leren (vaste trekking)."""
    return load_days(version, True, 0.5, TRAIN_FRAC)


def result_path(version: str | None, ronde: int = 1) -> str:
    return os.path.join(out_dir(), f'ronde{ronde}.jsonl' if version in (None, 'v2') else f'ronde{ronde}_{version}.jsonl')


def ronde1(only: list[str] | None, version: str | None, ronde: int = 1) -> None:
    if ronde == 2:
        version = 'v3'
    path = result_path(version, ronde)
    done = {json.loads(line)['naam'] for line in open(path, encoding='utf-8')} if os.path.exists(path) else set()
    cs = configs_r2() if ronde == 2 else configs() if version in (None, 'v2') else configs_v3()
    todo = [c for c in cs if c['naam'] not in done and (not only or c['naam'] in only)]
    if not todo:
        print('niets te doen')
        return
    t0 = time.time()
    data = load_days(version, False, R2_FRAC, 1.0) if ronde == 2 else load_search(version)
    print(f'zoekdagen geladen: {len(data["X"])} rijen ({int(data["leer"].sum())} om te leren), {len(data["names"])} kenmerken, '
          f'{time.time() - t0:.0f} s', flush=True)
    imp_path = os.path.join(out_dir(), 'belang_basis.json' if version in (None, 'v2') else f'belang_basis_{version}.json')   # uit ronde 1
    importance = json.load(open(imp_path, encoding='utf-8')) if os.path.exists(imp_path) else None
    for cfg in todo:
        if cfg.get('top') and importance is None:
            print(f'{cfg["naam"]}: overgeslagen tot het belang van de basis er is', flush=True)
            continue
        try:
            res = run_config(dict(cfg), data, importance)
        except Exception as e:  # noqa: BLE001 - een configuratie mag de rest niet stoppen
            print(f'{cfg["naam"]}: mislukt: {e!r}', flush=True)
            continue
        with open(path, 'a', encoding='utf-8') as fh:
            fh.write(json.dumps(res) + '\n')
        if cfg['naam'] == 'basis' and importance is None:
            importance = basis_importance(data)
            json.dump(importance, open(imp_path, 'w', encoding='utf-8'))
        print(f'{cfg["naam"]}: {res["seconden"]} s, {score_line(res)}', flush=True)


def basis_importance(data) -> list[str]:
    """De kenmerken van versie 2 op volgorde van belang, uit een basismodel op alle leerrijen (0,1 mm/u)."""
    import lightgbm as lgb
    cols = [i for i, n in enumerate(data['names']) if SELECT['alle'](n)]
    m = data['m']
    s = data['leer']
    model = lgb.LGBMClassifier(**dict(BASE, n_estimators=150)).fit(data['X'][s][:, cols], m['y'][s] >= 0.1, sample_weight=m['gewicht'][s])
    gain = model.booster_.feature_importance(importance_type='gain')
    return [data['names'][cols[i]] for i in np.argsort(-gain)]


# ---------------------------------------------------------------- het scorebord
def late_counts(res, thr, key='model') -> np.ndarray:
    return np.array([[*res['jaren'][y][str(thr)][key]['dag'][d]] for y in fc.YEARS for d in sorted(res['jaren'][y][str(thr)][key]['dag'])])


def early_csi(res, thr, key='model') -> float:
    c = sum(np.array(res['jaren'][y][str(thr)][key]['lead'][str(L)]) for y in fc.YEARS for L in kk.LEADS if EARLY[0] <= L <= EARLY[1])
    return fc.csi(c)


def score_line(res) -> str:
    parts = []
    for thr in THRS:
        c = late_counts(res, thr).sum(0)
        parts.append(f'{thr}: CSI {fc.csi(c):.4f} ({(c[0] + c[2]) / max(c[0] + c[1], 1e-9):.2f})')
    return ', '.join(parts)


def stand(n_boot: int = 2000, version: str | None = None, ronde: int = 1) -> None:
    path = result_path('v3' if ronde == 2 else version, ronde)
    rows = [json.loads(line) for line in open(path, encoding='utf-8')]
    base = next(r for r in rows if r['naam'] == 'basis')
    rng = np.random.default_rng(1)
    n_days = len(late_counts(base, 0.1))
    pick = rng.integers(0, n_days, (n_boot, n_days))

    def gain(res, ref, key_res='model', key_ref='model'):
        diffs, boots = [], []
        for thr in THRS:
            a, b = late_counts(res, thr, key_res), late_counts(ref, thr, key_ref)
            diffs.append(fc.csi(a.sum(0)) - fc.csi(b.sum(0)))
            A, B = a[pick].sum(1), b[pick].sum(1)
            boots.append(A[:, 0] / A.sum(1) - B[:, 0] / B.sum(1))
        bt = np.mean(boots, 0)
        return float(np.mean(diffs)), float(np.percentile(bt, 5)), float(np.percentile(bt, 95)), diffs
    noise = [gain(r, base)[0] for r in rows if r['groep'] == 'ruis']
    sd = float(np.std(noise)) if len(noise) > 1 else float('nan')
    v = gain(base, base, 'model', 'venster')
    print(f'{len(rows)} configuraties. Basis: {score_line(base)}; tegen het venster {v[0]:+.4f}. Ruis (sd van {len(noise)} herhalingen): {sd:.4f}')
    table = []
    for r in rows:
        if r['groep'] == 'ruis':
            continue
        g, lo, hi, d = gain(r, base)
        e = np.mean([early_csi(r, t) - early_csi(base, t) for t in THRS])
        table.append((g, r['naam'], r['groep'], lo, hi, d, e, r['kenmerken'], r['seconden']))
    table.sort(reverse=True)
    print(f'{"winst":>8} {"90 %":>17}  {"0,1":>7} {"1,0":>7}  {"vroeg":>7}  kenm  s    configuratie')
    for g, naam, groep, lo, hi, d, e, nk_, sec in table:
        flag = ' *' if g > 2 * sd and lo > 0 else ''
        print(f'{g:+8.4f} [{lo:+.4f} {hi:+.4f}]  {d[0]:+.4f} {d[1]:+.4f}  {e:+.4f}  {nk_:4d} {sec:4d}  {naam} ({groep}){flag}')


def schoon(version: str | None = 'v3', ronde: int = 1, n_boot: int = 1000) -> None:
    """De winst tegen de basis apart op de schone dagen (geen uitgifte met een kopie bij Den Helder), op de dagen met
    kopieën en vanaf februari 2023 (het radarproduct van nu). Of een dag schoon is, staat in de kolom herstel van versie 3."""
    rows = [json.loads(line) for line in open(result_path(version, ronde), encoding='utf-8')]
    base = next(r for r in rows if r['naam'] == 'basis')
    days = sorted(int(d) for y in fc.YEARS for d in base['jaren'][y]['0.1']['model']['dag'])
    kdir = os.path.join(os.path.dirname(kk.out_dir()), 'v3')
    herstel = {}
    for d in days:
        with np.load(os.path.join(kdir, f'{d}.npz')) as z:
            herstel[d] = float(z['herstel'].mean())
    clean = np.array([herstel[d] == 0 for d in days])
    late23 = np.array([d >= 20230201 for d in days])
    print(f'{len(days)} dagen, schoon {clean.sum()}, vanaf februari 2023 {late23.sum()}')
    rng = np.random.default_rng(1)

    def counts(res, key='model'):
        return {thr: np.array([res['jaren'][y][str(thr)][key]['dag'][str(d)] for d in days for y in fc.YEARS
                               if str(d) in res['jaren'][y][str(thr)][key]['dag']]) for thr in THRS}

    def gain(a, b, sel):
        out, boots = [], []
        idx = np.nonzero(sel)[0]
        pick = rng.integers(0, len(idx), (n_boot, len(idx)))
        for thr in THRS:
            A, B = a[thr][idx], b[thr][idx]
            out.append(fc.csi(A.sum(0)) - fc.csi(B.sum(0)))
            As, Bs = A[pick].sum(1), B[pick].sum(1)
            boots.append(As[:, 0] / As.sum(1) - Bs[:, 0] / Bs.sum(1))
        bt = np.mean(boots, 0)
        return np.mean(out), np.percentile(bt, 5), np.percentile(bt, 95)

    def line(name, parts):
        return f'{name[:60]:60s} ' + ' '.join(f'{g:+.4f} [{lo:+.4f} {hi:+.4f}]' for g, lo, hi in parts)

    cb, vb = counts(base), counts(base, 'venster')
    print(f'{"":60s} {"schone dagen":>26s} {"dagen met kopieën":>26s} {"vanaf feb 2023":>26s}')
    print(line('basis tegen het venster', [gain(cb, vb, sel) for sel in (clean, ~clean, late23)]))
    table = []
    for r in rows:
        if r['naam'] == 'basis':
            continue
        c = counts(r)
        table.append(([gain(c, cb, sel) for sel in (clean, ~clean, late23)], r['naam']))
    table.sort(key=lambda x: -x[0][0][0])
    for parts, name in table:
        print(line(name, parts))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('wat', choices=['lijst', 'ronde1', 'ronde2', 'stand', 'schoon', 'bevdagen'])
    ap.add_argument('--alleen', nargs='*')
    ap.add_argument('--versie')
    ap.add_argument('--ronde', type=int, default=1)
    a = ap.parse_args()
    if a.wat == 'lijst':
        cs = configs()
        for c in cs:
            print(f"{c['groep']:12s} {c['naam']}")
        print(len(cs), 'configuraties')
    elif a.wat == 'ronde1':
        ronde1(a.alleen, a.versie)
    elif a.wat == 'ronde2':
        ronde1(a.alleen, 'v3', 2)
    elif a.wat == 'schoon':
        schoon(a.versie or 'v3', a.ronde)
    elif a.wat == 'bevdagen':
        missing, n_want = missing_confirm_days(a.versie or 'v3')
        print(' '.join(missing))
        print(f'{n_want - len(missing)} van de {n_want} bevestigingsdagen klaar', file=sys.stderr)
    else:
        stand(version=a.versie or ('v3' if a.ronde == 2 else None), ronde=a.ronde)   # ronde 2 is altijd op versie 3


if __name__ == '__main__':
    main()
