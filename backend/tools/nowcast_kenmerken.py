"""De kenmerken voor het eigen model (fase B, 15 december 2026): per plek, moment en aantal minuten vooruit een rij
getallen over wat er op dat moment bekend was, en wat er daarna echt viel.

    python backend/tools/nowcast_kenmerken.py reken 202106 202107 [--processen 6]
    python backend/tools/nowcast_kenmerken.py stand
    python backend/tools/nowcast_kenmerken.py namen
    python backend/tools/nowcast_kenmerken.py zelftest

Per radardag één bestand <data>/onderzoek/kenmerken/v1/<JJJJMMDD>.npz:
- X:      float32 (rij, kenmerk); NaN = niet bekend (bijvoorbeeld geen HARMONIE, of het bronpunt buiten het beeld).
- namen:  de naam van elk kenmerk.
- t:      het moment van uitgifte (einde van het laatste radarbeeld, seconden sinds 1970 UTC); elk half uur.
- minuten: hoe ver vooruit (15, 30, ... 120).
- rij, kolom: de radarcel van de plek P.
- y, y_3x3: wat er viel op P op het doeltijdstip (mm/u) en de hoogste waarde in de 3 x 3 cellen eromheen.
- gewicht: hoeveel plekken deze rij vertegenwoordigt (plekken met regen in de buurt zijn vaker gekozen dan droge).
- soort:  1 = regen in de buurt of onderweg, 0 = droog.

Hoe een rij ontstaat (zie nowcast_kern.py voor de begrippen). Uit de laatste vier beelden volgt de beweging. Voor plek
P en n stappen vooruit is B het bronpunt: waar de regen die over n stappen boven P is, nu hangt. De kenmerken
beschrijven de regen rond B nu, de bui (vanaf 0,5 mm/u) en de felle kern (vanaf 5 mm/u) waar B in of bij ligt, hetzelfde
stukje lucht 15, 30, 60 en 120 minuten geleden
(meebewegend, dus de bui zelf en niet de plek), hoe goed verplaatsen het afgelopen uur werkte, de beweging, en wat
HARMONIE voor P verwacht. Van HARMONIE telt alleen de nieuwste run die er op dat moment al was: een run is 2,5 uur na
zijn tijd bruikbaar.

Een uitgifte doet alleen mee als de acht benodigde beelden (nu, 5, 10, 15, 30, 60 en 120 minuten geleden) er zijn met
het gewone bereik van die dag. De waarheid is de radar; een doelbeeld zonder meting op P geeft geen rij.

De hoogte van de bui komt uit radar_tar_echotopheight_5min (nowcast_archief.py hoogte); dat product dekt ongeveer de
helft van het radarrooster, dus ver buiten Nederland is de hoogte onbekend. Wat er nog niet in zit: de stationsmetingen."""
from __future__ import annotations

import argparse
import collections
import importlib
import types
import datetime as dt
import glob
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))
import nowcast_archief as na  # noqa: E402
import nowcast_harmonie as nh  # noqa: E402
import nowcast_kern as nk  # noqa: E402

UTC = dt.timezone.utc
VERSION = os.environ.get('REGEN_KENMERKEN_VERSIE', 'v2')  # 'v2'          # v2 (16 december 2026): plekken in Nederland met 30 km rand, radarruis uit de uitkomst, stations, venster
LEADS = [15, 30, 45, 60, 75, 90, 105, 120]          # minuten vooruit
STEPS = [m // 5 for m in LEADS]
BACK = [3, 6, 12, 24]                                # stappen terug: 15, 30, 60, 120 minuten
WINDOWS = ((3, 7), (10, 21), (30, 61))               # (km, breedte van het venster in cellen)
OBJECT_MMH = 0.5                                     # een bui: aaneengesloten cellen vanaf 0,5 mm/u, minstens 4 cellen
CORE_MMH = 5.0                                       # een kern: hetzelfde vanaf 5 mm/u (±35 dBZ), het felle deel van een bui
NL_BOX = (50.4, 54.0, 2.6, 7.8)                      # zoals de kaart in meet_nowcast.py
LATTICE = 6                                          # km tussen de kandidaat-plekken
PLACES_KM = 30.0                                     # plekken alleen in Nederland met een rand van zoveel km
ISSUE_STEP = 3600                                    # een uitgifte per uur (v1: elk half uur)
AVAILABLE = 9000                                     # een HARMONIE-run is 2,5 uur na zijn tijd bruikbaar
F4 = np.float32
# Extra kenmerken uit het toernooi (17 december 2026): modules in tools/, elk met een functie features(ctx) die
# {naam: array (minuten, plek)} teruggeeft. Welke modules meedoen staat in REGEN_EXTRA (komma's). Zonder REGEN_EXTRA is de
# uitkomst precies versie 2; met extra modules komen hun kenmerken achteraan, zodat de kolommen van versie 2 gelijk blijven.
EXTRA = [importlib.import_module(m.strip()) for m in os.environ.get('REGEN_EXTRA', '').split(',') if m.strip()]
META = ('t', 'minuten', 'rij', 'kolom', 'gewicht', 'soort', 'y', 'y_3x3', 'y_ruw', 'herstel', 'y_kopie')
# Het herstel van de radarfout van Den Helder (nowcast_kern.is_copy): vanaf versie 3, niet in versie 2.
FIX_DH = VERSION != 'v2' and os.environ.get('REGEN_HERSTEL_DH', '1') == '1'


def out_dir() -> str:
    return os.path.join(nh.settings().data_dir, 'onderzoek', 'kenmerken', VERSION)


# ---------------------------------------------------------------- kaarten per radarbeeld
def stat_maps(img: np.ndarray) -> dict[str, np.ndarray]:
    ok = np.isfinite(img)
    z = np.where(ok, img, 0).astype(F4)
    wet, heavy = (z >= nk.WET).astype(F4), (z >= 1.0).astype(F4)
    m = {'nu': img}
    for km, size in WINDOWS:
        m[f'gem{km}'] = ndimage.uniform_filter(z, size, mode='constant')
        m[f'nat{km}'] = ndimage.uniform_filter(wet, size, mode='constant')
        m[f'max{km}'] = ndimage.maximum_filter(z, size, mode='constant')
    m['mm1_10'] = ndimage.uniform_filter(heavy, 21, mode='constant')
    m['mm1_30'] = ndimage.uniform_filter(heavy, 61, mode='constant')
    m['geldig30'] = ndimage.uniform_filter(ok.astype(F4), 61, mode='constant')
    return m


def object_maps(img: np.ndarray, full: bool, thr: float = OBJECT_MMH) -> tuple[dict[str, np.ndarray], dict[str, float]]:
    """Kaarten over de bui waar een cel in ligt of het dichtst bij ligt, en getallen over het hele beeld."""
    z = np.where(np.isfinite(img), img, 0).astype(F4)
    mask = z >= thr
    lab, n = ndimage.label(mask, structure=np.ones((3, 3), int))
    if n:
        size = np.bincount(lab.ravel(), minlength=n + 1)
        keep = size >= 4
        keep[0] = False
        mask = keep[lab]
        lab, n = ndimage.label(mask, structure=np.ones((3, 3), int))
    scal = {'n_buien': float(n)}
    if not n:
        far = np.full(img.shape, -999.0, F4)
        zero = np.zeros(img.shape, F4)
        maps = {'rand': far, 'opp': zero, 'max': zero}
        if full:
            maps.update({'gem': zero, 'lang': np.ones(img.shape, F4), 'n50': zero})
        scal.update({'bui_opp_gem': 0.0, 'bui_opp_max': 0.0})
        return maps, scal
    flat = lab.ravel()
    area = np.bincount(flat, minlength=n + 1).astype(np.float64)
    peak = ndimage.maximum(z, lab, index=np.arange(n + 1)).astype(F4)
    dist_out, (ir, ic) = ndimage.distance_transform_edt(~mask, return_indices=True)
    dist_in = ndimage.distance_transform_edt(mask)
    near = lab[ir, ic]
    maps = {'rand': (dist_in - dist_out).astype(F4), 'opp': area[near].astype(F4), 'max': peak[near]}
    scal.update({'bui_opp_gem': float(area[1:].mean()), 'bui_opp_max': float(area[1:].max())})
    if full:
        total = np.bincount(flat, weights=z.ravel(), minlength=n + 1)
        rr, cc = np.divmod(np.arange(flat.size), img.shape[1])
        s_r, s_c = np.bincount(flat, weights=rr, minlength=n + 1), np.bincount(flat, weights=cc, minlength=n + 1)
        a = np.maximum(area, 1)
        m_r, m_c = s_r / a, s_c / a
        v_r = np.bincount(flat, weights=rr * rr, minlength=n + 1) / a - m_r ** 2 + 1 / 12
        v_c = np.bincount(flat, weights=cc * cc, minlength=n + 1) / a - m_c ** 2 + 1 / 12
        cov = np.bincount(flat, weights=rr * cc, minlength=n + 1) / a - m_r * m_c
        half, det = (v_r + v_c) / 2, np.sqrt(np.maximum(((v_r - v_c) / 2) ** 2 + cov ** 2, 0))
        elong = np.sqrt((half + det) / np.maximum(half - det, 1 / 12)).astype(F4)   # lange as gedeeld door korte as
        maps['gem'] = (total / a).astype(F4)[near]
        maps['lang'] = elong[near]
        dots = np.zeros(img.shape, F4)
        np.add.at(dots, (np.clip(np.rint(m_r[1:]).astype(int), 0, img.shape[0] - 1),
                         np.clip(np.rint(m_c[1:]).astype(int), 0, img.shape[1] - 1)), 1)
        maps['n50'] = ndimage.uniform_filter(dots, 101, mode='constant') * (101 * 101)
    return maps, scal


# ---------------------------------------------------------------- HARMONIE
class Harmonie:
    """De nieuwste run die er op een moment al was, en zijn velden op de radarcellen."""

    def __init__(self, series: str = 'herberekening', keep: int = 2):
        self.series, self.keep, self.cache, self.geo = series, keep, collections.OrderedDict(), None

    def run_time(self, t: int) -> int:
        step = 21600 if self.series == 'herberekening' else 3600
        return ((t - AVAILABLE) // step) * step

    def load(self, run_t: int):
        if run_t not in self.cache:
            path = nh.run_path(self.series, dt.datetime.fromtimestamp(run_t, UTC))
            self.cache[run_t] = nh.lees(path) if os.path.exists(path) else None
            while len(self.cache) > self.keep:
                self.cache.popitem(last=False)
            if self.cache[run_t] is not None and self.geo is None:
                self._geo(*self.cache[run_t])
        self.cache.move_to_end(run_t)
        return self.cache[run_t]

    def _geo(self, meta: dict, d: dict) -> None:
        c = meta['uitsnede']
        lon, lat = nk.lonlat()
        jf, i_f = (lat - c['lat0']) / c['dlat'], (lon - c['lon0']) / c['dlon']
        nj, ni = d['land'].shape
        j, i = np.rint(jf).astype(int), np.rint(i_f).astype(int)
        jh, ih = np.rint((jf - 0.5) / 2).astype(int), np.rint((i_f - 0.5) / 2).astype(int)
        inside = (j >= 0) & (j < nj) & (i >= 0) & (i < ni) & (jh >= 0) & (jh < nj // 2) & (ih >= 0) & (ih < ni // 2)
        land = d['land'] >= 0.5
        km = 111.2 * c['dlat']
        coast = (ndimage.distance_transform_edt(land) - ndimage.distance_transform_edt(~land)) * km
        self.geo = {'j': np.where(inside, j, 0), 'i': np.where(inside, i, 0), 'jh': np.where(inside, jh, 0), 'ih': np.where(inside, ih, 0),
                    'inside': inside, 'land': d['land'].astype(F4), 'kust': coast.astype(F4), 'hoogte': (d['hoogte'] / 9.80665).astype(F4),
                    'dy': 111200.0 * c['dlat'], 'dx': 111200.0 * c['dlon'] * math.cos(math.radians(c['lat0'] + c['dlat'] * nj / 2)),
                    'full': (nj, ni)}

    def at(self, rows: np.ndarray, cols: np.ndarray, field: np.ndarray) -> np.ndarray:
        """Een veld (hele of halve rooster) op radarcellen; buiten de uitsnede NaN."""
        g = self.geo
        full = field.shape == g['full']
        v = field[g['j' if full else 'jh'][rows, cols], g['i' if full else 'ih'][rows, cols]]
        return np.where(g['inside'][rows, cols], v, np.nan).astype(F4)


def hour_fields(meta: dict, d: dict, cache: dict, kind: str, name: str, hour: int):
    """Een veld op een heel uur van de run. kind 'nu': zoals het er staat; 'som': de hoeveelheid in het uur dat op `hour`
    eindigt (het verschil van twee sommen, nooit negatief: zie nowcast_controle.py)."""
    key = (kind, name, hour)
    if key not in cache:
        hrs = meta['uren']
        if hour not in hrs:
            cache[key] = None
        elif kind == 'nu':
            cache[key] = d[name][hrs.index(hour)]
        else:
            before = d[name][hrs.index(hour - 1)] if hour - 1 in hrs else (0.0 if hour == 1 else None)
            cache[key] = None if before is None else np.maximum(d[name][hrs.index(hour)] - before, 0)
    return cache[key]


def at_time(meta, d, cache, name: str, h: float):
    """Een momentveld op een tijd tussen twee uren, lineair ertussen."""
    lo, hi = int(math.floor(h)), int(math.ceil(h))
    a, b = hour_fields(meta, d, cache, 'nu', name, lo), hour_fields(meta, d, cache, 'nu', name, hi)
    if a is None or b is None:
        return None
    w = h - lo
    return a if lo == hi else (1 - w) * a + w * b


H_NAMES = ['h_leeftijd_uur', 'h_regen_nu', 'h_regen_nu_30', 'h_nat_nu_30', 'h_regen_nu_bron30', 'h_regen', 'h_regen_10', 'h_regen_30',
           'h_nat_30', 'h_regen_max_30', 'h_regen_trend_30', 'h_nat_min_radar', 'h_korrelhagel', 'h_korrelhagel_max_30', 'h_korrelhagel_bron',
           'h_bewolking', 'h_bewolking_laag', 'h_bewolking_midden', 'h_bewolking_hoog', 'h_wolkenbasis_m', 'h_menglaag_m',
           'h_temp_2m', 'h_dauwpunt_2m', 'h_temp_min_dauwpunt', 'h_temp_grond_min_2m', 'h_temp_2m_min_300m', 'h_vocht_2m',
           'h_wind_10m_kmu', 'h_wind_300m_kmu', 'h_wind_oost_300m', 'h_wind_zuid_300m', 'h_windverschil_kmu', 'h_windstoot_kmu',
           'h_samenkomst_10', 'h_druk_hpa', 'h_druk_verandering', 'h_zon_wm2', 'h_warmte_wm2', 'h_verdamping_wm2']


def harmonie_features(f: dict, har: Harmonie, t: int, pr, pc, br, bc, radar_nat30_p) -> None:
    """Vult f met de kenmerken uit de nieuwste run die er op t al was (NaN als die er niet is)."""
    n_l, n_p = br.shape
    for name in H_NAMES:
        f[name] = np.full((n_l, n_p), np.nan, F4)
    run_t = har.run_time(t)
    loaded = har.load(run_t)
    if loaded is None or har.geo is None:
        return
    meta, d = loaded
    cache: dict = {}
    g = har.geo
    h0 = (t - run_t) / 3600.0
    P = lambda field: har.at(pr, pc, field)  # noqa: E731
    bri, bci = np.rint(br).astype(int), np.rint(bc).astype(int)
    inside = np.isfinite(br) & np.isfinite(bc) & (bri >= 0) & (bri < nk.NROWS) & (bci >= 0) & (bci < nk.NCOLS)
    bri, bci = np.where(inside, bri, 0), np.where(inside, bci, 0)
    B = lambda field: np.where(inside, har.at(bri, bci, field), np.nan).astype(F4)  # noqa: E731
    f['h_leeftijd_uur'][:] = h0
    rain_now = hour_fields(meta, d, cache, 'som', 'neerslag_som', int(math.ceil(h0)))
    if rain_now is not None:
        mean30 = ndimage.uniform_filter(rain_now, 31, mode='nearest')
        wet30 = ndimage.uniform_filter((rain_now >= nk.WET).astype(F4), 31, mode='nearest')
        f['h_regen_nu'][:] = P(rain_now)
        f['h_regen_nu_30'][:] = P(mean30)
        f['h_nat_nu_30'][:] = P(wet30)
        f['h_nat_min_radar'][:] = P(wet30) - radar_nat30_p       # het model natter (+) of droger (-) dan de radar, nu
        f['h_regen_nu_bron30'] = B(mean30)
    graupel_now = at_time(meta, d, cache, 'korrelhagel_kolom', h0)
    if graupel_now is not None:
        f['h_korrelhagel_bron'] = B(graupel_now)
    pres0 = at_time(meta, d, cache, 'druk_zee', h0)
    hrs = meta['uren']
    for li, lead in enumerate(LEADS):
        h = h0 + lead / 60.0
        hc = int(math.ceil(h))
        rain = hour_fields(meta, d, cache, 'som', 'neerslag_som', hc)
        if rain is not None:
            key = ('venster', hc)
            if key not in cache:
                cache[key] = (ndimage.uniform_filter(rain, 11, mode='nearest'), ndimage.uniform_filter(rain, 31, mode='nearest'),
                              ndimage.uniform_filter((rain >= nk.WET).astype(F4), 31, mode='nearest'), ndimage.maximum_filter(rain, 31, mode='nearest'))
            m10, m30, w30, x30 = cache[key]
            f['h_regen'][li], f['h_regen_10'][li], f['h_regen_30'][li] = P(rain), P(m10), P(m30)
            f['h_nat_30'][li], f['h_regen_max_30'][li] = P(w30), P(x30)
            f['h_regen_trend_30'][li] = f['h_regen_30'][li] - f['h_regen_nu_30'][li]
        inst = lambda name: at_time(meta, d, cache, name, h)  # noqa: E731
        gr = inst('korrelhagel_kolom')
        if gr is not None:
            f['h_korrelhagel'][li] = P(gr)
            f['h_korrelhagel_max_30'][li] = P(ndimage.maximum_filter(gr, 31, mode='nearest'))
        for src, name in (('bewolking', 'h_bewolking'), ('bewolking_laag', 'h_bewolking_laag'), ('bewolking_midden', 'h_bewolking_midden'),
                          ('bewolking_hoog', 'h_bewolking_hoog'), ('menglaag', 'h_menglaag_m'), ('vocht_2m', 'h_vocht_2m')):
            a = inst(src)
            if a is not None:
                f[name][li] = P(a)
        base = hour_fields(meta, d, cache, 'nu', 'wolkenbasis', int(round(h)))     # NaN = geen wolk: niet middelen
        if base is not None:
            f['h_wolkenbasis_m'][li] = P(base)
        t2, td, t0g, t300 = inst('temperatuur_2m'), inst('dauwpunt_2m'), inst('temperatuur_0m'), inst('temperatuur_300m')
        if t2 is not None and td is not None:
            f['h_temp_2m'][li], f['h_dauwpunt_2m'][li] = P(t2) - 273.15, P(td) - 273.15
            f['h_temp_min_dauwpunt'][li] = P(t2) - P(td)
        if t2 is not None and t0g is not None and t300 is not None:
            f['h_temp_grond_min_2m'][li] = P(t0g) - P(t2)
            f['h_temp_2m_min_300m'][li] = P(t2) - P(t300)
        u10, v10, u300, v300 = inst('wind_u_10m'), inst('wind_v_10m'), inst('wind_u_300m'), inst('wind_v_300m')
        if u10 is not None and v10 is not None:
            pu, pv = P(u10), P(v10)
            f['h_wind_10m_kmu'][li] = np.hypot(pu, pv) * 3.6
            key = ('samenkomst', round(h, 3))
            if key not in cache:   # samenkomst van de wind op 10 m, per uur (1/u): positief = lucht stroomt samen
                conv = -(np.gradient(u10, g['dx'], axis=1) + np.gradient(v10, g['dy'], axis=0)) * 3600
                cache[key] = ndimage.uniform_filter(conv.astype(F4), 11, mode='nearest')
            f['h_samenkomst_10'][li] = P(cache[key])
            if u300 is not None and v300 is not None:
                qu, qv = P(u300), P(v300)
                f['h_wind_300m_kmu'][li] = np.hypot(qu, qv) * 3.6
                f['h_wind_oost_300m'][li], f['h_wind_zuid_300m'][li] = qu * 3.6, -qv * 3.6
                f['h_windverschil_kmu'][li] = np.hypot(qu - pu, qv - pv) * 3.6
        gu, gv = inst('windstoot_u_10m'), inst('windstoot_v_10m')
        if gu is not None and gv is not None:
            f['h_windstoot_kmu'][li] = np.hypot(P(gu), P(gv)) * 3.6
        pres = inst('druk_zee')
        if pres is not None and pres0 is not None:
            f['h_druk_hpa'][li] = P(pres) / 100
            f['h_druk_verandering'][li] = (P(pres) - P(pres0)) / 100
        if hc in hrs and hc - 1 in hrs:      # stroom in het uur dat op hc eindigt (mag negatief zijn: niet afkappen)
            for src, name in (('zon_som', 'h_zon_wm2'), ('warmte_som', 'h_warmte_wm2'), ('verdamping_som', 'h_verdamping_wm2')):
                f[name][li] = P(d[src][hrs.index(hc)] - d[src][hrs.index(hc - 1)]) / 3600


# ---------------------------------------------------------------- stations
# Uurgegevens van de KNMI-stations (daggegevens.knmi.nl, alle grootheden), per maand in <archief>/stations/<JJJJMM>.json.gz.
# Een uur H van een dag loopt van H-1 tot H UTC. Bij een uitgifte op t telt het laatste uur dat op of voor t eindigt.
ST_VARS = {'T': 0.1, 'TD': 0.1, 'P': 0.1, 'FH': 0.1, 'FX': 0.1, 'DD': 1.0, 'N': 1.0, 'SQ': 0.1, 'Q': 1.0, 'RH': 0.1, 'DR': 0.1, 'U': 1.0}
ST_NAMES = ['st_afstand_km', 'st_temp', 'st_dauwpunt', 'st_temp_min_dauwpunt', 'st_temp_3u', 'st_druk_hpa', 'st_druk_3u', 'st_wind_kmu',
            'st_windstoot_kmu', 'st_wind_oost', 'st_wind_noord', 'st_bewolking', 'st_zon_uur', 'st_straling', 'st_regen_mm', 'st_regen_duur',
            'st_vocht']


class Stations:
    def __init__(self):
        self.months, self.loc = {}, None

    def _locations(self):
        import sqlite3
        db = sqlite3.connect('file:' + os.path.join(nh.settings().data_dir, 'metingen.sqlite').replace('\\', '/') + '?mode=ro', uri=True)
        try:
            rows = db.execute('SELECT id, lat, lon FROM station').fetchall()
        finally:
            db.close()
        codes = [int(r[0][-3:]) for r in rows]
        rc = np.array([nk.cell_of(r[1], r[2]) for r in rows], F4)
        self.loc = (codes, rc)

    def _month(self, key: str):
        if key not in self.months:
            import gzip
            import json as _json
            path = os.path.join(na.root(), 'stations', key + '.json.gz')
            table = {}
            if os.path.exists(path):
                codes = self.loc[0]
                index = {c: i for i, c in enumerate(codes)}
                for r in _json.load(gzip.open(path)):
                    i = index.get(r['station_code'])
                    if i is None:
                        continue
                    end = int((dt.datetime.fromisoformat(r['date'][:10]).replace(tzinfo=UTC) + dt.timedelta(hours=r['hour'])).timestamp())
                    row = table.setdefault(end, np.full((len(ST_VARS), len(codes)), np.nan, F4))
                    for k, (var, scale) in enumerate(ST_VARS.items()):
                        v = r.get(var)
                        if v is not None:
                            row[k, i] = (max(v, 0) if var in ('RH', 'SQ', 'DR') else v) * scale
            self.months[key] = table
            while len(self.months) > 3:
                self.months.pop(next(iter(self.months)))
        return self.months[key]

    def hour(self, end: int):
        d = dt.datetime.fromtimestamp(end - 1, UTC)
        return self._month(f'{d:%Y%m}').get(end)

    def features(self, t: int, pr, pc) -> dict[str, np.ndarray]:
        """Per plek de waarde van het dichtstbijzijnde station dat die grootheid dat uur had."""
        if self.loc is None:
            self._locations()
        out = {n: np.full(len(pr), np.nan, F4) for n in ST_NAMES}
        end = t - t % 3600
        now, before = self.hour(end), self.hour(end - 3 * 3600)
        if now is None:
            return out
        rc = self.loc[1]
        dist = np.hypot(pr[:, None] - rc[None, :, 0], pc[:, None] - rc[None, :, 1])        # km
        var = list(ST_VARS)

        def nearest(row, also=None):
            ok = np.isfinite(row) & (np.isfinite(also) if also is not None else True)
            if not ok.any():
                return np.full(len(pr), np.nan, F4), np.full(len(pr), -1)
            d = np.where(ok[None, :], dist, np.inf)
            j = d.argmin(1)
            return row[j], j

        T, j = nearest(now[var.index('T')])
        out['st_afstand_km'] = np.where(j >= 0, dist[np.arange(len(pr)), np.maximum(j, 0)], np.nan).astype(F4)
        out['st_temp'] = T
        out['st_dauwpunt'] = nearest(now[var.index('TD')])[0]
        out['st_temp_min_dauwpunt'] = out['st_temp'] - out['st_dauwpunt']
        out['st_vocht'] = nearest(now[var.index('U')])[0]
        if before is not None:
            dT = now[var.index('T')] - before[var.index('T')]
            dP = now[var.index('P')] - before[var.index('P')]
            out['st_temp_3u'] = nearest(dT)[0]
            out['st_druk_3u'] = nearest(dP)[0]
        out['st_druk_hpa'] = nearest(now[var.index('P')])[0]
        fh, jw = nearest(now[var.index('FH')], now[var.index('DD')])
        dd = np.where(jw >= 0, now[var.index('DD')][np.maximum(jw, 0)], np.nan)
        calm = (dd == 0) | (dd == 990)                        # 0: windstil, 990: veranderlijk
        rad = np.radians(np.where(calm, 0, dd))
        out['st_wind_kmu'] = fh * 3.6
        out['st_wind_oost'] = np.where(calm, 0, -np.sin(rad) * fh * 3.6).astype(F4)     # de wind waait naar het oosten (+)
        out['st_wind_noord'] = np.where(calm, 0, -np.cos(rad) * fh * 3.6).astype(F4)
        out['st_windstoot_kmu'] = nearest(now[var.index('FX')])[0] * 3.6
        out['st_bewolking'] = nearest(now[var.index('N')])[0]
        out['st_zon_uur'] = nearest(now[var.index('SQ')])[0]
        out['st_straling'] = nearest(now[var.index('Q')])[0]
        out['st_regen_mm'] = nearest(now[var.index('RH')])[0]
        out['st_regen_duur'] = nearest(now[var.index('DR')])[0]
        return {k: v.astype(F4) for k, v in out.items()}


# ---------------------------------------------------------------- een uitgifte
_NL = None


def nl_mask() -> np.ndarray:
    global _NL
    if _NL is None:
        lon, lat = nk.lonlat()
        _NL = (lat >= NL_BOX[0]) & (lat <= NL_BOX[1]) & (lon >= NL_BOX[2]) & (lon <= NL_BOX[3])
    return _NL


def pick_points(rng, near_map: np.ndarray, valid: np.ndarray, n_near: int, n_dry: int):
    """Plekken op een rooster van 6 km binnen Nederland en omgeving, met een willekeurige verschuiving per uitgifte."""
    r0, c0 = rng.integers(0, LATTICE, 2)
    rr, cc = np.meshgrid(np.arange(r0 + 2, nk.NROWS - 2, LATTICE), np.arange(c0 + 2, nk.NCOLS - 2, LATTICE), indexing='ij')
    rr, cc = rr.ravel(), cc.ravel()
    sel = valid[rr, cc]
    rr, cc = rr[sel], cc[sel]
    near = near_map[rr, cc]
    out = []
    for flag, n in ((True, n_near), (False, n_dry)):
        idx = np.flatnonzero(near == flag)
        if len(idx):
            take = rng.choice(idx, min(n, len(idx)), replace=False)
            out.append((rr[take], cc[take], np.full(len(take), len(idx) / len(take), F4), np.full(len(take), int(flag), np.int8)))
    if not out:
        return None
    return tuple(np.concatenate([o[k] for o in out]) for k in range(4))


def sample(m: np.ndarray, r: np.ndarray, c: np.ndarray) -> np.ndarray:
    """Een kaart op (rij, kolom) als kommagetallen: de dichtstbijzijnde cel, buiten het beeld NaN."""
    ok = np.isfinite(r) & np.isfinite(c)
    ri, ci = np.rint(np.where(ok, r, 0)).astype(int), np.rint(np.where(ok, c, 0)).astype(int)
    inside = ok & (ri >= 0) & (ri < m.shape[0]) & (ci >= 0) & (ci < m.shape[1])
    return np.where(inside, m[np.where(inside, ri, 0), np.where(inside, ci, 0)], np.nan).astype(F4)


def issue_rows(t: int, rad, har: Harmonie, prev_v, n_near: int, n_dry: int, points=None, eth=None, st=None):
    """(kenmerken {naam: (minuten, plek)}, de kolommen ernaast, de beweging) voor één uitgifte, of None.
    Met `points` (rijen, kolommen) worden die plekken genomen in plaats van een trekking."""
    need = sorted({0, 1, 2, 3} | set(BACK))
    if not all(rad.usable(t - s * nk.STEP) for s in need):
        return None
    now = rad.mmh(t)
    past = {k: rad.mmh(t - k * nk.STEP) for k in BACK}
    # Is een van de laatste vier beelden een kopie (de radarfout van Den Helder), dan de beweging uit beelden met 10 minuten
    # tussenruimte, gedeeld door 2. Alleen beelden tot en met t.
    fixed = FIX_DH and any(nk.is_copy(rad, t - s * nk.STEP) for s in (0, 1, 2, 3)) and all(rad.usable(t - s * nk.STEP) for s in (2, 4, 6))
    if fixed:
        v = (nk.motion([rad.mmh(t - s * nk.STEP) for s in (6, 4, 2)] + [now]) / 2).astype(np.float32)
    else:
        v = nk.motion([rad.mmh(t - s * nk.STEP) for s in (3, 2, 1)] + [now])
    disp = nk.displacements(v, STEPS)
    maps = stat_maps(now)
    obj, scal = object_maps(now, True)
    maps_b = {k: stat_maps(past[k]) for k in BACK}
    obj_b = {k: object_maps(past[k], False)[0] for k in BACK}
    core, core_scal = object_maps(now, True, CORE_MMH)
    core_b = {k: object_maps(past[k], False, CORE_MMH)[0] for k in BACK}
    box = nl_mask()
    valid_now = np.isfinite(now)
    if points is None:
        # regen in de buurt of onderweg: binnen 30 km van de plek nu, of binnen 30 km van een van de bronpunten
        near = maps['max30'] >= nk.WET
        for n in STEPS:
            near |= np.nan_to_num(nk.warp(maps['max30'], disp[n], cval=0.0, order=0)) >= nk.WET
        pts = pick_points(np.random.default_rng(t), near, nk.netherlands(PLACES_KM) & valid_now, n_near, n_dry)
        if pts is None:
            return None
        pr, pc, weight, kind = pts
    else:
        pr, pc = np.asarray(points[0]), np.asarray(points[1])
        weight, kind = np.ones(len(pr), F4), np.full(len(pr), -1, np.int8)
    n_p, n_l = len(pr), len(LEADS)
    f = collections.OrderedDict()
    full = lambda a: np.broadcast_to(np.asarray(a, F4), (n_l, n_p)).copy()  # noqa: E731

    # --- het bronpunt per aantal minuten vooruit
    br = np.stack([pr + disp[n][1, pr, pc] for n in STEPS]).astype(F4)       # (minuten, plek)
    bc = np.stack([pc + disp[n][0, pr, pc] for n in STEPS]).astype(F4)
    f['minuten'] = full(np.array(LEADS)[:, None])
    f['bron_afstand_km'] = np.hypot(br - pr, bc - pc)

    # --- de regen rond het bronpunt, nu
    f['r_bron'] = sample(now, br, bc)                       # dit is de verwachting van "alleen verplaatsen"
    for key in ('gem3', 'gem10', 'gem30', 'nat3', 'nat10', 'nat30', 'max3', 'max10', 'max30', 'mm1_10', 'mm1_30', 'geldig30'):
        f[f'r_{key}'] = sample(maps[key], br, bc)
    # --- het venster: het natte deel van de verplaatste regen in een venster rond P (halve breedte 1 km per 10 minuten),
    # precies de meetlat van nowcast_eigen.py
    f['venster_nat'] = np.full((n_l, n_p), np.nan, F4)
    f['venster_mm1'] = np.full((n_l, n_p), np.nan, F4)
    for li, (lead, n) in enumerate(zip(LEADS, STEPS)):
        moved = nk.warp(now, disp[n])
        ok = np.isfinite(moved)
        z = np.where(ok, moved, 0)
        size = 2 * max(1, round(lead / 10)) + 1
        f['venster_nat'][li] = np.where(ok[pr, pc], ndimage.uniform_filter((z >= nk.WET).astype(F4), size, mode='constant')[pr, pc], np.nan)
        f['venster_mm1'][li] = np.where(ok[pr, pc], ndimage.uniform_filter((z >= 1.0).astype(F4), size, mode='constant')[pr, pc], np.nan)
    # --- en op de plek zelf, nu
    f['p_nu'] = full(now[pr, pc])
    for key in ('gem10', 'nat10', 'nat30', 'max30'):
        f[f'p_{key}'] = full(maps[key][pr, pc])

    # --- de bui waar het bronpunt in of bij ligt
    f['bui_rand_km'] = sample(obj['rand'], br, bc)          # positief: zo ver binnen de bui; negatief: zo ver erbuiten
    for key, name in (('opp', 'bui_opp_km2'), ('max', 'bui_max'), ('gem', 'bui_gem'), ('lang', 'bui_lang'), ('n50', 'buien_binnen_50km')):
        f[name] = sample(obj[key], br, bc)
    # --- de felle kern (vanaf 5 mm/u) waar het bronpunt in of bij ligt: een frontale band is één bui, maar heeft veel kernen
    f['kern_rand_km'] = sample(core['rand'], br, bc)
    for key, name in (('opp', 'kern_opp_km2'), ('max', 'kern_max'), ('n50', 'kernen_binnen_50km')):
        f[name] = sample(core[key], br, bc)

    # --- hetzelfde stukje lucht eerder (meebewegend): het bronpunt van het bronpunt
    age = np.zeros((n_l, n_p), F4)
    alive = np.ones((n_l, n_p), bool)
    for k in BACK:
        minutes = k * 5
        b2r = br + sample(disp[k][1], br, bc)
        b2c = bc + sample(disp[k][0], br, bc)
        mb, ob = maps_b[k], obj_b[k]
        for key in ('gem3', 'gem10', 'gem30', 'nat10', 'nat30', 'max10', 'max30'):
            f[f'r_{key}_m{minutes}'] = sample(mb[key], b2r, b2c)
        f[f'bui_rand_km_m{minutes}'] = sample(ob['rand'], b2r, b2c)
        f[f'bui_opp_km2_m{minutes}'] = sample(ob['opp'], b2r, b2c)
        f[f'bui_max_m{minutes}'] = sample(ob['max'], b2r, b2c)
        # verandering sinds toen (groei is positief)
        f[f'd_gem10_m{minutes}'] = f['r_gem10'] - f[f'r_gem10_m{minutes}']
        f[f'd_nat30_m{minutes}'] = f['r_nat30'] - f[f'r_nat30_m{minutes}']
        f[f'd_max10_m{minutes}'] = f['r_max10'] - f[f'r_max10_m{minutes}']
        f[f'groei_opp_m{minutes}'] = np.log((f['bui_opp_km2'] + 10) / (f[f'bui_opp_km2_m{minutes}'] + 10))
        f[f'kern_rand_km_m{minutes}'] = sample(core_b[k]['rand'], b2r, b2c)
        f[f'kern_opp_km2_m{minutes}'] = sample(core_b[k]['opp'], b2r, b2c)
        f[f'groei_kern_m{minutes}'] = np.log((f['kern_opp_km2'] + 5) / (f[f'kern_opp_km2_m{minutes}'] + 5))
        # leeftijd: tot hoe lang geleden lag er al een bui binnen 5 km van dit stukje lucht
        there = np.nan_to_num(f[f'bui_rand_km_m{minutes}'], nan=-999.0) >= -5
        alive &= there
        age = np.where(alive, minutes, age)
    f['bui_leeftijd_min'] = np.where(f['bui_rand_km'] >= -5, age, np.nan).astype(F4)
    # versnelt de groei: de verandering in het laatste kwartier tegen die in het kwartier daarvoor
    f['dd_gem10'] = f['d_gem10_m15'] - (f['d_gem10_m30'] - f['d_gem10_m15'])
    f['dd_nat30'] = f['d_nat30_m15'] - (f['d_nat30_m30'] - f['d_nat30_m15'])

    # --- hoe hoog de bui is (de top van de radarecho, km), bij het bronpunt nu en een kwartier en half uur eerder
    h_now = eth.km(t) if eth is not None else None
    for name in ('hoogte_bron_km', 'hoogte_max3_km', 'hoogte_max10_km', 'hoogte_gem10_km', 'hoog_deel10', 'hoogte_max10_m15', 'hoogte_max10_m30',
                 'd_hoogte_max10_m15', 'd_hoogte_max10_m30'):
        f[name] = full(np.nan)
    if h_now is not None:
        seen = np.isfinite(h_now)
        hz = np.where(seen, h_now, 0).astype(F4)
        f['hoogte_bron_km'] = sample(h_now, br, bc)
        near_ok = sample(ndimage.uniform_filter(seen.astype(F4), 21, mode='constant'), br, bc) >= 0.5     # minstens half in bereik
        f['hoogte_max3_km'] = np.where(near_ok, sample(ndimage.maximum_filter(hz, 7, mode='constant'), br, bc), np.nan)
        f['hoogte_max10_km'] = np.where(near_ok, sample(ndimage.maximum_filter(hz, 21, mode='constant'), br, bc), np.nan)
        f['hoogte_gem10_km'] = np.where(near_ok, sample(ndimage.uniform_filter(hz, 21, mode='constant'), br, bc), np.nan)
        f['hoog_deel10'] = np.where(near_ok, sample(ndimage.uniform_filter((hz >= 6).astype(F4), 21, mode='constant'), br, bc), np.nan)   # deel hoger dan 6 km
        for k in (3, 6):
            h_then = eth.km(t - k * nk.STEP)
            if h_then is None:
                continue
            b2r, b2c = br + sample(disp[k][1], br, bc), bc + sample(disp[k][0], br, bc)
            then = sample(ndimage.maximum_filter(np.where(np.isfinite(h_then), h_then, 0).astype(F4), 21, mode='constant'), b2r, b2c)
            f[f'hoogte_max10_m{k * 5}'] = np.where(near_ok, then, np.nan)
            f[f'd_hoogte_max10_m{k * 5}'] = f['hoogte_max10_km'] - f[f'hoogte_max10_m{k * 5}']

    # --- het hele beeld
    cells = valid_now & box
    f['nl_nat'] = full(float((now[cells] >= nk.WET).mean()) if cells.any() else np.nan)
    for k in (6, 12):
        ok = np.isfinite(past[k]) & box
        f[f'nl_nat_m{k * 5}'] = full(float((past[k][ok] >= nk.WET).mean()) if ok.any() else np.nan)
    f['nl_buien'] = full(scal['n_buien'])
    f['nl_bui_opp_gem'] = full(scal['bui_opp_gem'])
    f['nl_bui_opp_max'] = full(scal['bui_opp_max'])
    f['nl_kernen'] = full(core_scal['n_buien'])

    # --- de beweging
    f['bew_oost_kmu'] = sample(v[0], br, bc) * 12
    f['bew_zuid_kmu'] = sample(v[1], br, bc) * 12
    f['bew_snelheid_kmu'] = np.hypot(f['bew_oost_kmu'], f['bew_zuid_kmu'])
    wet_cells = valid_now & (np.nan_to_num(now) >= nk.WET)
    f['bew_mediaan_kmu'] = full(float(np.median(np.hypot(v[0], v[1])[wet_cells])) * 12 if wet_cells.any() else 0.0)
    if prev_v is not None:      # hoe vast is de beweging: het verschil met de vorige uitgifte (een uur geleden)
        f['bew_verschil_kmu'] = np.hypot(sample(v[0] - prev_v[0], br, bc), sample(v[1] - prev_v[1], br, bc)) * 12
    else:
        f['bew_verschil_kmu'] = full(np.nan)

    # --- hoe goed werkte verplaatsen het afgelopen half uur en uur, rond het bronpunt (1 = precies goed)
    b_wet = np.nan_to_num(now) >= nk.WET
    for k in (6, 12):
        a_wet = np.nan_to_num(nk.warp(past[k], disp[k])) >= nk.WET
        hits = ndimage.uniform_filter((a_wet & b_wet).astype(F4), 61, mode='constant')
        union = ndimage.uniform_filter((a_wet | b_wet).astype(F4), 61, mode='constant')
        csi = np.where(union > 1e-6, hits / np.maximum(union, 1e-6), np.nan).astype(F4)
        f[f'verplaatsen_raak_m{k * 5}'] = sample(csi, br, bc)

    # --- HARMONIE: de nieuwste run die er al was
    harmonie_features(f, har, t, pr, pc, br, bc, maps['nat30'][pr, pc])

    # --- tijd en plek
    lon, _ = nk.lonlat()
    when = dt.datetime.fromtimestamp(t, UTC)
    sun = (when.hour + when.minute / 60 + lon[pr, pc] / 15 + np.array(LEADS)[:, None] / 60) % 24      # zonnetijd op het doeltijdstip
    f['zon_uur_sin'], f['zon_uur_cos'] = np.sin(2 * np.pi * sun / 24).astype(F4), np.cos(2 * np.pi * sun / 24).astype(F4)
    doy = when.timetuple().tm_yday
    f['dag_sin'], f['dag_cos'] = full(math.sin(2 * math.pi * doy / 365.25)), full(math.cos(2 * math.pi * doy / 365.25))
    for name, key in (('land', 'land'), ('kust_km', 'kust'), ('hoogte_m', 'hoogte')):
        f[name] = full(har.at(pr, pc, har.geo[key])) if har.geo is not None else full(np.nan)
    # --- de stations: het laatste uur dat op of voor t eindigt, het dichtstbijzijnde station per grootheid
    st_f = st.features(t, pr.astype(F4), pc.astype(F4)) if st is not None else {n: np.full(n_p, np.nan, F4) for n in ST_NAMES}
    for name in ST_NAMES:
        f[name] = full(st_f[name])

    # --- extra kenmerken uit het toernooi (zie EXTRA)
    if EXTRA:
        ctx = types.SimpleNamespace(t=t, rad=rad, har=har, eth=eth, st=st, pr=pr, pc=pc, br=br, bc=bc, disp=disp, v=v, prev_v=prev_v,
                                    now=now, past=past, maps=maps, maps_b=maps_b, obj=obj, obj_b=obj_b, core=core, core_b=core_b,
                                    LEADS=LEADS, STEPS=STEPS, BACK=BACK, n_l=n_l, n_p=n_p, sample=sample, f=f)
        for mod in EXTRA:
            for name, a in mod.features(ctx).items():
                if name in f:
                    raise ValueError(f'{mod.__name__}: kenmerk {name} bestaat al')
                f[name] = np.broadcast_to(np.asarray(a, F4), (n_l, n_p)).copy()

    # --- wat er echt viel
    # Radarruis telt niet als regen: een natte cel waar 5 minuten ervoor en erna binnen 2 km (5 x 5 cellen) niets nat is.
    # Ontbreekt het beeld ervoor of erna, dan blijft de uitkomst zoals hij is. y_ruw is de uitkomst zonder opschonen.
    y = np.full((n_l, n_p), np.nan, F4)
    y_raw = np.full((n_l, n_p), np.nan, F4)
    y_box = np.full((n_l, n_p), np.nan, F4)
    for li, lead in enumerate(LEADS):
        tt = t + lead * 60
        if not rad.usable(tt):
            continue
        truth = rad.mmh(tt)
        y_raw[li] = truth[pr, pc]
        a, b = rad.mmh(tt - nk.STEP), rad.mmh(tt + nk.STEP)
        if a is not None and b is not None:
            around = np.maximum(ndimage.maximum_filter(np.nan_to_num(a), 5, mode='constant'), ndimage.maximum_filter(np.nan_to_num(b), 5, mode='constant'))
            truth = np.where((truth >= nk.WET) & (around < nk.WET), 0, truth)
        y[li] = truth[pr, pc]
        y_box[li] = ndimage.maximum_filter(np.where(np.isfinite(truth), truth, -1), 3, mode='nearest')[pr, pc]
    y_box = np.where(np.isfinite(y), y_box, np.nan)
    cols = {'t': np.full((n_l, n_p), t, np.int64), 'minuten': f['minuten'].astype(np.int16), 'rij': np.broadcast_to(pr, (n_l, n_p)).astype(np.int16),
            'kolom': np.broadcast_to(pc, (n_l, n_p)).astype(np.int16), 'gewicht': np.broadcast_to(weight, (n_l, n_p)).astype(F4),
            'soort': np.broadcast_to(kind, (n_l, n_p)).astype(np.int8), 'y': y, 'y_3x3': y_box, 'y_ruw': y_raw,
            'herstel': np.full((n_l, n_p), int(fixed), np.int8),
            # het doelbeeld is in het gebied van Den Helder een kopie: de uitkomst kan daar 5 minuten oud zijn (geen kenmerk)
            'y_kopie': np.broadcast_to(np.array([int(FIX_DH and nk.is_copy(rad, t + L * 60)) for L in LEADS], np.int8)[:, None], (n_l, n_p)).copy()}
    return f, cols, v, {'br': br, 'bc': bc, 'disp': disp, 'now': now, 'past': past}


class _Fake:
    """Verzonnen beelden, alleen om de namen van de kenmerken op te vragen."""

    def usable(self, t):
        return True

    def mmh(self, t):
        a = np.zeros(na.SHAPE, F4)
        a[400:420, 300:330] = 2.0
        return a


class _Moving:
    """Verzonnen regen voor de zelftest: veertig vlekken die samen met een vaste snelheid schuiven, en die met `growth`
    per uur groter worden (0 = ze blijven gelijk)."""

    def __init__(self, t0: int, v=(2.0, -1.0), growth: float = 0.0):
        rng = np.random.default_rng(7)
        self.t0, self.v, self.growth = t0, v, growth
        self.blobs = [(rng.uniform(200, 560), rng.uniform(150, 550), rng.uniform(5, 14), rng.uniform(4, 12)) for _ in range(40)]
        self.yy, self.xx = np.mgrid[0:nk.NROWS, 0:nk.NCOLS].astype(F4)

    def usable(self, t):
        return True

    def mmh(self, t):
        n = (t - self.t0) / nk.STEP
        scale = 1 + self.growth * n / 12
        a = np.zeros(na.SHAPE, F4)
        for r, c, size, amp in self.blobs:
            rr, cc = r + self.v[1] * n, c + self.v[0] * n
            a += amp * np.exp(-((self.yy - rr) ** 2 + (self.xx - cc) ** 2) / (2 * (size * scale) ** 2))
        a[a < 0.05] = 0
        return a


def zelftest() -> None:
    """Klopt het meebewegen? Bij regen die alleen schuift, moeten de kenmerken van nu en van eerder gelijk zijn en moet
    de verplaatste regen gelijk zijn aan wat er valt. Bij vlekken die groeien, moet de groei positief zijn."""
    t0 = 1_625_400_000
    rr, cc = np.meshgrid(np.arange(250, 520, 15), np.arange(200, 500, 15), indexing='ij')
    pts = (rr.ravel(), cc.ravel())
    li = LEADS.index(60)
    for growth, label in ((0.0, 'alleen schuiven'), (0.3, 'groeien met 30 % per uur')):
        f, cols, v, _ = issue_rows(t0, _Moving(t0, growth=growth), Harmonie(), None, 0, 0, points=pts)
        rain = f['r_gem10'][li] >= 0.5
        east, south = np.median(f['bew_oost_kmu'][li][rain]) / 12, np.median(f['bew_zuid_kmu'][li][rain]) / 12
        rel = lambda name: float(np.median((f[name][li][rain]) / f['r_gem10'][li][rain]))  # noqa: E731
        y, adv = cols['y'][li], f['r_bron'][li]
        both = (adv >= 0.5) | (y >= 0.5)
        err = float(np.median(np.abs(adv - y)[both] / np.maximum(y, adv)[both]))
        g60, k60 = float(np.median(f['groei_opp_m60'][li][rain])), float(np.median(f['d_gem10_m60'][li][rain] / f['r_gem10'][li][rain]))
        print(f'{label}: beweging {east:.2f} oost, {south:.2f} zuid (opgelegd 2,00 en -1,00); gemiddelde binnen 10 km veranderde in een uur '
              f'{100 * k60:+.0f} %, het oppervlak van de bui {100 * (math.exp(g60) - 1):+.0f} %; verplaatst tegen gevallen: mediane afwijking {100 * err:.0f} %')
        assert abs(east - 2) < 0.2 and abs(south + 1) < 0.2
        if growth == 0:
            assert abs(k60) < 0.05 and abs(g60) < 0.05 and err < 0.08, (k60, g60, err)
            assert abs(rel('d_gem10_m15')) < 0.03 and abs(rel('d_gem10_m120')) < 0.08
        else:
            assert k60 > 0.15 and g60 > 0.15, (k60, g60)
    print('zelftest geslaagd')


def names() -> list[str]:
    return list(issue_rows(1_600_000_000, _Fake(), Harmonie(), None, 4, 2)[0])


def day_issues(day: dt.date) -> list[int]:
    first = int(dt.datetime(day.year, day.month, day.day, 8, 30, tzinfo=UTC).timestamp())
    return [first + ISSUE_STEP * k for k in range(86400 // ISSUE_STEP)]


def reken_dag(args) -> str:
    day_s, series, n_near, n_dry = args
    day = dt.datetime.strptime(day_s, '%Y%m%d').date()
    target = os.path.join(out_dir(), day_s + '.npz')
    if os.path.exists(target):
        return f'{day_s}: is er al'
    if not na.day_done(day):
        return f'{day_s}: radar ontbreekt'
    t0 = time.time()
    rad, har, eth, st = nk.Radar(keep=2), Harmonie(series), nk.Hoogte(keep=2), Stations()
    blocks, metas, prev_v, prev_t, used, no_h, col_names = [], [], None, None, 0, 0, None
    for t in day_issues(day):
        res = issue_rows(t, rad, har, prev_v if prev_t == t - ISSUE_STEP else None, n_near, n_dry, eth=eth, st=st)
        if res is None:
            prev_v = None
            continue
        f, m, v, _ = res
        prev_v, prev_t = v, t
        keep = np.isfinite(m['y']).ravel()
        if not keep.any():
            continue
        used += 1
        no_h += int(np.isnan(f['h_leeftijd_uur']).all())
        blocks.append(np.stack([a.ravel()[keep] for a in f.values()], 1).astype(F4))
        metas.append({k: a.ravel()[keep] for k, a in m.items()})
        col_names = list(f)
    if not blocks:
        return f'{day_s}: geen bruikbare uitgifte'
    os.makedirs(out_dir(), exist_ok=True)
    X = np.concatenate(blocks)
    part = f'{target}.{os.getpid()}.part.npz'     # eigen naam per proces: twee rekenaars kunnen elkaar op een dag tegenkomen
    np.savez_compressed(part, X=X, namen=np.array(col_names), **{k: np.concatenate([m[k] for m in metas]) for k in metas[0]})
    os.replace(part, target)
    return (f'{day_s}: {used} van {86400 // ISSUE_STEP} uitgiften, {len(X)} rijen, {X.shape[1]} kenmerken, {no_h} uitgiften zonder HARMONIE, '
            f'{(time.time() - t0) / max(used, 1):.1f} s per uitgifte')


def reken(keys: list[str], series: str, workers: int, n_near: int, n_dry: int) -> None:
    days = sorted(os.path.basename(p)[:8] for p in glob.glob(os.path.join(na.root(), 'radar', '20*', '*.npz')))
    days = [d for d in days if any(d.startswith(k) for k in keys)]
    if os.environ.get('REGEN_ACHTERSTEVOREN') == '1':    # een tweede rekenaar die van de andere kant begint
        days = days[::-1]
    print(f'{len(days)} dagen', flush=True)
    with ProcessPoolExecutor(workers) as ex:
        for line in ex.map(reken_dag, [(d, series, n_near, n_dry) for d in days]):
            print(line, flush=True)


def load(keys: list[str] | None = None):
    """(X, namen, kolommen ernaast) van alle dagen die met een van de sleutels beginnen."""
    paths = sorted(glob.glob(os.path.join(out_dir(), '*.npz')))
    paths = [p for p in paths if '.part.' not in p and (not keys or any(os.path.basename(p).startswith(k) for k in keys))]
    xs, ms, nm = [], collections.defaultdict(list), None
    for p in paths:
        with np.load(p) as z:
            nm = [str(n) for n in z['namen']]
            xs.append(z['X'])
            for k in META:
                ms[k].append(z[k] if k in z.files else np.zeros(len(z['t']), np.int8))
    return np.concatenate(xs), nm, {k: np.concatenate(v) for k, v in ms.items()}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('wat', choices=['reken', 'stand', 'namen', 'zelftest'])
    ap.add_argument('welke', nargs='*', help='JJJJ, JJJJMM of JJJJMMDD')
    ap.add_argument('--reeks', default='herberekening', choices=['herberekening', 'p1'])
    ap.add_argument('--processen', type=int, default=5)
    ap.add_argument('--dichtbij', type=int, default=40, help='plekken met regen in de buurt per uitgifte')
    ap.add_argument('--droog', type=int, default=10, help='droge plekken per uitgifte')
    a = ap.parse_args()
    if a.wat == 'reken':
        reken(a.welke or ['20'], a.reeks, a.processen, a.dichtbij, a.droog)
    elif a.wat == 'zelftest':
        zelftest()
    elif a.wat == 'namen':
        for i, n in enumerate(names()):
            print(i, n)
    else:
        paths = sorted(glob.glob(os.path.join(out_dir(), '*.npz')))
        rows = sum(len(np.load(p)['t']) for p in paths)
        print(f'{len(paths)} dagen, {rows} rijen, {sum(os.path.getsize(p) for p in paths) / 1e6:.0f} MB in {out_dir()}')


if __name__ == '__main__':
    main()
