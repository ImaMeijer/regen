"""Toernooi, groep A (17 december 2026): routes en randen.

    python backend/tools/nowcast_extra_a.py zelftest
    python backend/tools/nowcast_extra_a.py echt 2021-07-04T14:30 [2022-06-18T12:30 ...]

Mee te rekenen met REGEN_EXTRA=nowcast_extra_a (zie EXTRA in nowcast_kenmerken.py). De meeste missers liggen vlak naast
bestaande regen. Het model kent één bronpunt B per aantal minuten vooruit, en ronde of vierkante vensters rond B en P.
Een fout in de richting of de snelheid van de beweging verschuift de regen dwars op of langs de route; een rond venster
maakt dat verschil niet (experiment 2 uit het rapport met acht experimenten). Deze groep geeft het model:

1. De onzekerheid van de beweging. De beweging nog drie keer bepaald met pysteps (Lucas-Kanade, zoals nk.motion):
   - lang2: uit de beelden van 30, 20, 10 en 0 minuten geleden (2 stappen ertussen), de snelheid terug per 5 minuten;
   - lang4: uit 60, 40, 20 en 0 minuten geleden (4 stappen ertussen);
   - glad:  uit dezelfde vier beelden als de gewone beweging, eerst afgevlakt over 7 x 7 km.
   Alleen de losse vectoren (±0,5 s per beweging in plaats van 1,6 s: het uitsmeren over het hele beeld en het
   omrekenen van het rooster naar lengte en breedte zijn het dure deel). Ze worden uitgesmeerd zoals pysteps dat doet
   (samenvoegen binnen 20 km, dan de 20 dichtstbijzijnde met gewicht 1 / (afstand + 0,5) ** 0,5), maar alleen op de
   punten van de baan van P terug, met dezelfde stappen als nk.displacements. Op een echt beeld geeft dat op de cellen
   precies het veld van nk.motion (verschil 1e-7 cel per stap). Geen vectoren gevonden: onbekend. Het kenmerk is het verschil in de weg die de regen aflegt tot P (B min het andere bronpunt), in km
   na de horizon: langs de beweging (+ = de andere beweging is sneller) en dwars erop (+ = de andere beweging buigt naar
   links, gezien in de richting van de beweging). De spreiding langs en dwars is de wortel uit het gemiddelde kwadraat
   van die verschillen, met als ondergrens 10 % van de verplaatsing (langs), 5 graden (dwars) en 0,5 km per 10 minuten.
2. Een waaier van 17 routes: B zelf, en twee ringen van 8 routes op 1 en 2 keer de spreiding (langs en dwars, de ring
   is dus een ellips). Een route langs de beweging naar voren is een snellere beweging, opzij een andere richting. Van
   elke route telt de regen nu bij zijn bronpunt. Een route buiten het radarbereik telt niet als droog maar niet mee.
3. Ter controle: het natte deel in de hele ellips van de waaier (2 keer de spreiding, dicht bemonsterd) en in een
   cirkel rond B met dezelfde oppervlakte. Wint de waaier alleen van B, dan kan de winst uit gewoon middelen komen; wint
   de ellips van de cirkel, dan doet het onderscheid tussen langs en dwars ertoe.
4. Het venster (venster_nat in nowcast_kenmerken: het natte deel van de verplaatste regen in een vierkant rond P met
   halve breedte 1 km per 10 minuten) ook half en dubbel zo groot, en als rechthoek twee keer zo lang langs de beweging
   als dwars erop, met ongeveer dezelfde oppervlakte als het vierkant.

Alles gebruikt alleen radarbeelden tot en met t (nu, en 5 tot 60 minuten geleden) en de beweging en bronpunten uit ctx,
die ook alleen op beelden tot en met t rusten."""
from __future__ import annotations

import contextlib
import datetime as dt
import io
import math
import os
import sys
import time
import types
import warnings

import numpy as np
from scipy import ndimage
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nowcast_kern as nk  # noqa: E402

F4 = np.float32
# de andere bewegingen: (naam, stappen terug, oudste eerst; stappen tussen de beelden; afvlakken over zoveel km)
ALTS = (('lang2', (6, 4, 2, 0), 2, 0), ('lang4', (12, 8, 4, 0), 4, 0), ('glad', (3, 2, 1, 0), 1, 7))
SPEED_REL = 0.10                       # ondergrens van de spreiding langs: 10 % van de verplaatsing
DIR_REL = math.tan(math.radians(5))    # dwars: 5 graden
FLOOR_KM_MIN = 0.05                    # en altijd minstens 0,5 km per 10 minuten vooruit
MIN_KM = 0.5                           # een kortere verplaatsing heeft geen richting
RINGS, N_DIR = (1.0, 2.0), 8
ROUTES = np.array([(0.0, 0.0)] + [(r * math.cos(k * math.pi / 4), r * math.sin(k * math.pi / 4)) for r in RINGS for k in range(N_DIR)])
DENSE, FAR = 0.25, 3.0                 # de ellips dicht bemonsterd: stap en uiterste, in spreidingen
NO_FIRST, NO_LAST = 135.0, 0.0         # geen natte route op de plek binnen twee uur: alsof die na twee uur komt en al weg is
LK_META = {'projection': '+proj=stere +lat_0=90 +lon_0=0.0 +lat_ts=60.0 +a=6378137 +b=6356752 +x_0=0 +y_0=0', 'x1': 0.0,
           'y1': -4415000.0, 'x2': 700000.0, 'y2': -3650000.0, 'xpixelsize': 1000.0, 'ypixelsize': 1000.0, 'cartesian_unit': 'm',
           'yorigin': 'upper', 'institution': 'KNMI', 'accutime': 5.0, 'unit': 'mm/h', 'zerovalue': 0.0, 'threshold': nk.WET,
           'zr_a': 200.0, 'zr_b': 1.6}      # zoals nk.motion
NAMES = ([f'xa_{a[0]}_{k}_km' for a in ALTS for k in ('langs', 'dwars')] + ['xa_spreiding_langs_km', 'xa_spreiding_dwars_km'] +
         ['xa_waaier_geldig', 'xa_waaier_nat', 'xa_waaier_mm1', 'xa_waaier_p50', 'xa_waaier_p90', 'xa_waaier_afstand',
          'xa_aankomst_eerste_min', 'xa_aankomst_laatste_min', 'xa_ellips_nat', 'xa_ellips_mm1', 'xa_rond_nat', 'xa_rond_mm1'] +
         [f'xa_venster_{s}_{k}' for s in ('half', 'dubbel', 'langs') for k in ('nat', 'mm1')])


# ---------------------------------------------------------------- de beweging op een andere manier
_TEMPLATE = {}


def _dataset(stack: np.ndarray):
    """De beelden als xarray-dataset voor pysteps. convert_input_to_xarray_dataset rekent elke keer lengte en breedte
    van het hele rooster uit (0,26 s); dat gebeurt hier één keer, daarna komen alleen de beelden erin. Lucas-Kanade
    kijkt niet naar de tijd tussen de beelden, dus één sjabloon (vier beelden, 5 minuten) is goed voor elke tussenruimte."""
    if stack.shape not in _TEMPLATE:
        from pysteps.xarray_helpers import convert_input_to_xarray_dataset
        _TEMPLATE[stack.shape] = convert_input_to_xarray_dataset(np.zeros(stack.shape), None, LK_META, dt.datetime(2000, 1, 1), nk.STEP)
    tpl = _TEMPLATE[stack.shape]
    var = tpl.attrs['precip_var']
    ds = tpl.copy(deep=False)
    ds[var] = tpl[var].copy(data=stack)
    return ds


def sparse_motion(images: list[np.ndarray], spacing: int, smooth: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Losse bewegingsvectoren uit beelden in mm/u (oudste eerst, `spacing` stappen ertussen): xy (kolom, rij) en uv
    (cellen per stap naar het oosten en het zuiden). Zoals nk.motion, maar zonder het uitsmeren over het hele beeld; wel
    al samengevoegd binnen 20 km, zoals pysteps vlak voor het uitsmeren doet."""
    os.environ.setdefault('PYSTEPS_SILENT_IMPORT', '1')
    with contextlib.redirect_stdout(io.StringIO()):
        from pysteps import motion as pm
        from pysteps.utils import transformation
        from pysteps.utils.cleansing import decluster
    stack = [np.where(np.isfinite(i), i, 0.0).astype(np.float64) for i in images]
    if smooth:
        stack = [ndimage.uniform_filter(s, smooth, mode='constant') for s in stack]
    ds = _dataset(np.stack(stack))
    xy, uv = pm.get_method('LK')(transformation.dB_transform(ds, threshold=nk.WET, zerovalue=-15.0), dense=False)
    xy, uv = np.asarray(xy, np.float64).reshape(-1, 2), np.asarray(uv, np.float64).reshape(-1, 2)
    if len(xy) > 1:
        xy, uv = decluster(xy, uv, 20, 1)
    return xy, uv / spacing


class Field:
    """De beweging op willekeurige punten uit losse vectoren, met de afstandsweging van pysteps (idwinterp2d)."""

    def __init__(self, xy: np.ndarray, uv: np.ndarray):
        self.uv = uv
        self.const = (0.0, 0.0) if len(xy) == 0 else (tuple(uv[0]) if len(xy) == 1 else None)
        self.tree = cKDTree(xy) if self.const is None else None

    def __call__(self, rows: np.ndarray, cols: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """(naar het oosten, naar het zuiden) in cellen per stap op (rij, kolom)."""
        if self.const is not None:
            return np.full(rows.shape, self.const[0]), np.full(rows.shape, self.const[1])
        k = min(20, len(self.uv))
        dist, ind = self.tree.query(np.column_stack([cols.ravel(), rows.ravel()]), k=k)
        if k == 1:
            dist, ind = dist[:, None], ind[:, None]
        w = 1.0 / np.sqrt(dist + 0.5)
        w /= w.sum(1, keepdims=True)
        return (self.uv[ind, 0] * w).sum(1).reshape(rows.shape), (self.uv[ind, 1] * w).sum(1).reshape(rows.shape)


def grid_field(v: np.ndarray):
    """Een bewegingsveld (2, rij, kolom) als functie van punten, zoals nk._sample_v het leest."""
    def f(rows, cols):
        c = [rows, cols]
        return (map_coordinates(v[0], c, order=1, mode='nearest', prefilter=False),
                map_coordinates(v[1], c, order=1, mode='nearest', prefilter=False))
    return f


def track(field, r0: np.ndarray, c0: np.ndarray, steps) -> dict[int, tuple[np.ndarray, np.ndarray]]:
    """{n: (rij, kolom) van het bronpunt} van de punten (r0, c0): dezelfde stappen als nk.displacements, maar alleen langs
    de baan van deze punten terug."""
    want, last = set(int(s) for s in steps), int(max(steps))
    r0, c0 = np.asarray(r0, np.float64), np.asarray(c0, np.float64)
    dr, dc = np.zeros_like(r0), np.zeros_like(c0)
    ic, ir = field(r0, c0)
    out = {}
    for n in range(1, last + 1):
        ic, ir = field(r0 + dr - ir / 2, c0 + dc - ic / 2)
        dr, dc = dr - ir, dc - ic
        if n in want:
            out[n] = (r0 + dr, c0 + dc)
        if n < last:
            ic, ir = field(r0 + dr, c0 + dc)
    return out


def axes(pr, pc, br, bc):
    """Per (minuten, plek) de eenheidsvector u van P naar B (tegen de beweging in) en w naar links van de beweging, als
    (rij, kolom), en de lengte van de verplaatsing in km. Zonder richting (verplaatsing onder 0,5 km) wijst u naar het
    westen (alsof de regen naar het oosten trekt); `has_dir` zegt waar de richting echt is."""
    dr, dc = br - np.asarray(pr)[None, :], bc - np.asarray(pc)[None, :]
    dist = np.hypot(dr, dc)
    has_dir = dist >= MIN_KM
    safe = np.where(has_dir, dist, 1.0)
    ur, uc = np.where(has_dir, dr / safe, 0.0), np.where(has_dir, dc / safe, -1.0)
    # de beweging m = -u; links van m is (rij, kolom) = (-m_kolom, m_rij) = (u_kolom, -u_rij)
    return ur, uc, uc, -ur, dist, has_dir


# ---------------------------------------------------------------- de waaier en de vensters rond B
def _frac(vals: np.ndarray, thr: float, axis=0) -> np.ndarray:
    valid = np.isfinite(vals)
    n = valid.sum(axis)
    return np.where(n > 0, (np.nan_to_num(vals, nan=0.0) >= thr).sum(axis) / np.maximum(n, 1), np.nan)


def fan(now, sample, br, bc, ur, uc, wr, wc, sa, sc) -> dict[str, np.ndarray]:
    """De 17 routes en de dicht bemonsterde ellips en cirkel rond B. sa, sc: de spreiding langs en dwars (km)."""
    out = {}
    a, x = ROUTES[:, 0, None, None], ROUTES[:, 1, None, None]
    vals = sample(now, br + a * sa * ur + x * sc * wr, bc + a * sa * uc + x * sc * wc)          # (route, minuten, plek)
    out['xa_waaier_geldig'] = np.isfinite(vals).mean(0)
    out['xa_waaier_nat'] = _frac(vals, nk.WET)
    out['xa_waaier_mm1'] = _frac(vals, 1.0)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        out['xa_waaier_p50'], out['xa_waaier_p90'] = np.nanpercentile(vals, [50, 90], axis=0)
    # dicht: een rooster van 0,25 spreiding in de ellips tot 3 spreidingen; de ellips van de waaier is die tot 2
    g = np.arange(-FAR, FAR + 1e-9, DENSE)
    A, X = (m.ravel() for m in np.meshgrid(g, g, indexing='ij'))
    rho = np.hypot(A, X)
    keep = rho <= FAR + 1e-9
    A, X, rho = A[keep, None, None], X[keep, None, None], rho[keep]
    vals = sample(now, br + A * sa * ur + X * sc * wr, bc + A * sa * uc + X * sc * wc)
    inner = rho <= 2 + 1e-9
    out['xa_ellips_nat'], out['xa_ellips_mm1'] = _frac(vals[inner], nk.WET), _frac(vals[inner], 1.0)
    wet = np.nan_to_num(vals, nan=0.0) >= nk.WET
    near = np.where(wet, rho[:, None, None], np.inf).min(0)
    out['xa_waaier_afstand'] = np.where(np.isfinite(vals).any(0), np.minimum(near, FAR), np.nan)
    # de cirkel met dezelfde oppervlakte als de ellips tot 2 spreidingen: straal 2 * wortel(sa * sc)
    half_r = np.sqrt(sa * sc)
    A, X = A[inner], X[inner]
    vals = sample(now, br + A * half_r * ur + X * half_r * wr, bc + A * half_r * uc + X * half_r * wc)
    out['xa_rond_nat'], out['xa_rond_mm1'] = _frac(vals, nk.WET), _frac(vals, 1.0)
    return out


def arrival(nat: np.ndarray, leads) -> tuple[np.ndarray, np.ndarray]:
    """Per plek de eerste en de laatste horizon (minuten) waarop minstens één route nat is."""
    leads = np.asarray(leads, np.float64)
    hit = np.nan_to_num(nat, nan=0.0) > 0
    known = np.isfinite(nat).any(0)
    anyhit = hit.any(0)
    first = np.where(anyhit, leads[hit.argmax(0)], NO_FIRST)
    last = np.where(anyhit, leads[len(leads) - 1 - hit[::-1].argmax(0)], NO_LAST)
    return np.where(known, first, np.nan), np.where(known, last, np.nan)


def _odd(x: float) -> int:
    return 2 * int(round((x - 1) / 2)) + 1


def windows(now, disp, pr, pc, leads, steps, ur, uc, wr, wc, has_dir) -> dict[str, np.ndarray]:
    """Het venster rond P op de verplaatste regen, zoals venster_nat in issue_rows (cellen zonder meting of buiten het
    beeld tellen als droog, NaN als P zelf geen verplaatste waarde heeft), maar half en dubbel zo groot en als
    rechthoek langs de beweging. Alleen op de cellen rond de plekken, niet op het hele beeld. 'basis' is het gewone
    venster, ter controle (geen kenmerk: dat bestaat al)."""
    n_l, n_p = len(leads), len(pr)
    out = {f'{s}_{k}': np.full((n_l, n_p), np.nan) for s in ('basis', 'half', 'dubbel', 'langs') for k in ('nat', 'mm1')}
    pr, pc = np.asarray(pr), np.asarray(pc)
    for li, (lead, n) in enumerate(zip(leads, steps)):
        h = max(1, round(lead / 10))            # precies zoals in issue_rows
        hh, H = max(1, round(h / 2)), 2 * h
        o = np.arange(-H, H + 1)
        rows, cols = pr[:, None, None] + o[None, :, None], pc[:, None, None] + o[None, None, :]
        inside = (rows >= 0) & (rows < nk.NROWS) & (cols >= 0) & (cols < nk.NCOLS)
        ri, ci = np.where(inside, rows, 0), np.where(inside, cols, 0)
        d = disp[n]
        coords = [(ri.astype(F4) + d[1, ri, ci]).ravel(), (ci.astype(F4) + d[0, ri, ci]).ravel()]   # zoals nk.warp, in float32
        moved = map_coordinates(now, coords, order=1, mode='constant', cval=np.nan, prefilter=False).reshape(inside.shape)
        moved = np.where(inside, moved, np.nan)
        centre = np.isfinite(moved[:, H, H])
        z = np.nan_to_num(moved, nan=0.0)
        # de rechthoek: na x nw cellen (oneven), twee keer zo lang als breed, ongeveer (2h + 1)^2 cellen
        na_, nw_ = _odd(math.sqrt(2) * (2 * h + 1)), _odd((2 * h + 1) / math.sqrt(2))
        A, X = (m.ravel() for m in np.meshgrid(np.arange(na_) - (na_ - 1) / 2, np.arange(nw_) - (nw_ - 1) / 2, indexing='ij'))
        orr = np.clip(np.rint(A[:, None] * ur[li][None, :] + X[:, None] * wr[li][None, :]).astype(int), -H, H) + H
        occ = np.clip(np.rint(A[:, None] * uc[li][None, :] + X[:, None] * wc[li][None, :]).astype(int), -H, H) + H
        for thr, tag in ((nk.WET, 'nat'), (1.0, 'mm1')):
            wet = z >= thr
            for name, k in (('basis', h), ('half', hh), ('dubbel', H)):
                out[f'{name}_{tag}'][li] = np.where(centre, wet[:, H - k:H + k + 1, H - k:H + k + 1].mean((1, 2)), np.nan)
            rect = wet[np.arange(n_p)[None, :], orr, occ].mean(0)
            out[f'langs_{tag}'][li] = np.where(centre & has_dir[li], rect, np.nan)
    return out


# ---------------------------------------------------------------- alles samen
def features(ctx) -> dict[str, np.ndarray]:
    t0 = time.perf_counter()
    n_l, n_p = ctx.n_l, ctx.n_p
    pr, pc = np.asarray(ctx.pr), np.asarray(ctx.pc)
    br, bc = np.asarray(ctx.br, np.float64), np.asarray(ctx.bc, np.float64)
    lead = np.asarray(ctx.LEADS, np.float64)[:, None]
    ur, uc, wr, wc, dist, has_dir = axes(pr, pc, br, bc)
    out = {}
    # 1. de beweging op drie andere manieren: het verschil in de weg van de regen tot P (B min het andere bronpunt)
    sq_a, sq_c, used = np.zeros((n_l, n_p)), np.zeros((n_l, n_p)), 0
    for name, back, spacing, smooth in ALTS:
        out[f'xa_{name}_langs_km'] = np.full((n_l, n_p), np.nan)
        out[f'xa_{name}_dwars_km'] = np.full((n_l, n_p), np.nan)
        if not all(ctx.rad.usable(ctx.t - k * nk.STEP) for k in back):
            continue
        imgs = [ctx.now if k == 0 else ctx.past[k] if k in ctx.past else ctx.rad.mmh(ctx.t - k * nk.STEP) for k in back]
        xy, uv = sparse_motion(imgs, spacing, smooth)
        if not len(xy):         # niets gevonden om te volgen: onbekend (pysteps zou hier "stil" zeggen)
            continue
        src = track(Field(xy, uv), pr, pc, ctx.STEPS)
        er = br - np.stack([src[n][0] for n in ctx.STEPS])
        ec = bc - np.stack([src[n][1] for n in ctx.STEPS])
        along, cross = -(er * ur + ec * uc), er * wr + ec * wc
        sq_a, sq_c, used = sq_a + along ** 2, sq_c + cross ** 2, used + 1
        out[f'xa_{name}_langs_km'] = np.where(has_dir, along, np.nan)
        out[f'xa_{name}_dwars_km'] = np.where(has_dir, cross, np.nan)
    rms_a, rms_c = np.sqrt(sq_a / max(used, 1)), np.sqrt(sq_c / max(used, 1))
    sa = np.maximum.reduce([rms_a, SPEED_REL * dist, FLOOR_KM_MIN * lead + 0 * dist])
    sc = np.maximum.reduce([rms_c, DIR_REL * dist, FLOOR_KM_MIN * lead + 0 * dist])
    out['xa_spreiding_langs_km'], out['xa_spreiding_dwars_km'] = sa, sc
    t1 = time.perf_counter()
    # 2 en 3. de waaier, de ellips en de cirkel
    out.update(fan(ctx.now, ctx.sample, br, bc, ur, uc, wr, wc, sa, sc))
    out['xa_aankomst_eerste_min'], out['xa_aankomst_laatste_min'] = arrival(out['xa_waaier_nat'], ctx.LEADS)
    # 4. het venster op meer maten
    win = windows(ctx.now, ctx.disp, pr, pc, ctx.LEADS, ctx.STEPS, ur, uc, wr, wc, has_dir)
    for k in ('half', 'dubbel', 'langs'):
        for tag in ('nat', 'mm1'):
            out[f'xa_venster_{k}_{tag}'] = win[f'{k}_{tag}']
    features.timing = (t1 - t0, time.perf_counter() - t1)
    assert list(out) == NAMES or sorted(out) == sorted(NAMES)
    return {k: np.broadcast_to(np.asarray(out[k], F4), (n_l, n_p)) for k in NAMES}


features.timing = (0.0, 0.0)


# ---------------------------------------------------------------- controle
def _ctx(t, rad, nkm, points=None, n_near=40, n_dry=10):
    """Een uitgifte zoals issue_rows hem maakt, met de ctx die het aansluitpunt aan de extra modules geeft."""
    res = nkm.issue_rows(t, rad, nkm.Harmonie(), None, n_near, n_dry, points=points)
    if res is None:
        return None, None
    f, cols, v, extra = res
    pr, pc = cols['rij'][0].astype(int), cols['kolom'][0].astype(int)
    return types.SimpleNamespace(t=t, rad=rad, pr=pr, pc=pc, br=extra['br'], bc=extra['bc'], disp=extra['disp'], v=v, now=extra['now'],
                                 past=extra['past'], LEADS=nkm.LEADS, STEPS=nkm.STEPS, BACK=nkm.BACK, n_l=len(nkm.LEADS), n_p=len(pr),
                                 sample=nkm.sample, f=f), cols


def _checks(ctx, out, label: str) -> None:
    """Wat op elke uitgifte moet kloppen, echt of verzonnen."""
    f = ctx.f
    # de baan langs de punten met het gewone veld geeft precies de bronpunten van issue_rows
    src = track(grid_field(ctx.v), ctx.pr, ctx.pc, ctx.STEPS)
    err = max(float(np.nanmax(np.abs(np.stack([src[n][0] for n in ctx.STEPS]) - ctx.br))),
              float(np.nanmax(np.abs(np.stack([src[n][1] for n in ctx.STEPS]) - ctx.bc))))
    assert err < 1e-3, err
    # de middelste route is het bronpunt: nat daar betekent minstens 1 van de 17 routes nat en afstand 0
    rb = f['r_bron']
    wet_b = np.nan_to_num(rb, nan=0.0) >= nk.WET
    assert (out['xa_waaier_nat'][wet_b] >= 1 / 17 - 1e-6).all()
    assert (out['xa_waaier_afstand'][wet_b] == 0).all() and (out['xa_waaier_afstand'][np.isfinite(rb) & ~wet_b] > 0).all()
    # aankomst: de eerste en laatste horizon met een natte route omvatten die waarop B nat is
    leads = np.asarray(ctx.LEADS, np.float64)[:, None]
    lw = np.where(wet_b, leads, np.nan)
    has = wet_b.any(0)
    assert (out['xa_aankomst_eerste_min'][0][has] <= np.nanmin(lw[:, has], 0)).all()
    assert (out['xa_aankomst_laatste_min'][0][has] >= np.nanmax(lw[:, has], 0)).all()
    # het gewone venster, op de cellen rond de plekken nagerekend, is venster_nat en venster_mm1 van issue_rows
    ur, uc, wr, wc, dist, has_dir = axes(ctx.pr, ctx.pc, ctx.br.astype(np.float64), ctx.bc.astype(np.float64))
    win = windows(ctx.now, ctx.disp, ctx.pr, ctx.pc, ctx.LEADS, ctx.STEPS, ur, uc, wr, wc, has_dir)
    for tag in ('nat', 'mm1'):
        a, b = win[f'basis_{tag}'], f[f'venster_{tag}']
        assert np.array_equal(np.isnan(a), np.isnan(b)), tag
        assert np.nanmax(np.abs(a - b)) < 1e-5, (tag, np.nanmax(np.abs(a - b)))
    for k in NAMES:
        v = out[k]
        if k.startswith(('xa_waaier_nat', 'xa_waaier_mm1', 'xa_waaier_geldig', 'xa_ellips', 'xa_rond', 'xa_venster')):
            assert np.nanmin(v) >= 0 and np.nanmax(v) <= 1, k
    print(f'{label}: bronpunten nagerekend langs de baan (verschil {err:.1e} cel), middelste route = r_bron, aankomst omvat B, '
          f'venster_nat en venster_mm1 nagerekend')


class _Turning:
    """Verzonnen regen die tot een kwartier geleden 1 cel per stap naar het oosten en 1 naar het noorden trok, en sinds
    een kwartier 3 cellen per stap recht naar het oosten."""

    def __init__(self, t0: int, nkm):
        self.base = nkm._Moving(t0, v=(0.0, 0.0))
        self.t0 = t0

    def usable(self, t):
        return True

    def mmh(self, t):
        n = (t - self.t0) / nk.STEP
        east, south = (3 * n, 0.0) if n >= -3 else (-9 + (n + 3), -(n + 3))
        b = self.base
        a = np.zeros(nk.na.SHAPE, F4)
        for r, c, size, amp in b.blobs:
            a += amp * np.exp(-((b.yy - (r + south)) ** 2 + (b.xx - (c + east)) ** 2) / (2 * size * size))
        a[a < 0.05] = 0
        return a


def zelftest() -> None:
    import nowcast_kenmerken as nkm
    # 1. de baan langs de punten: bij een draaiende beweging gelijk aan nk.displacements
    yy, xx = np.mgrid[0:nk.NROWS, 0:nk.NCOLS].astype(F4)
    v = np.stack([-0.01 * (yy - 382), 0.01 * (xx - 350)]).astype(F4)
    pts_r, pts_c = np.array([482, 300, 600]), np.array([350, 200, 500])
    d = nk.displacements(v, [6, 24])
    src = track(grid_field(v), pts_r, pts_c, [6, 24])
    for n in (6, 24):
        er, ec = nk.source(d[n], pts_r, pts_c)
        assert np.abs(src[n][0] - er).max() < 1e-3 and np.abs(src[n][1] - ec).max() < 1e-3
    print('baan: langs de punten gelijk aan nk.displacements (draaiende beweging, 6 en 24 stappen)')

    # 2. de losse vectoren: een vaste beweging van 2 oost en 1 noord per stap, op elke tussenruimte en afgevlakt
    t0 = 1_625_400_000
    mv = nkm._Moving(t0)
    for name, back, spacing, smooth in ALTS:
        xy, uv = sparse_motion([mv.mmh(t0 - k * nk.STEP) for k in back], spacing, smooth)
        u, w = Field(xy, uv)(np.array([300.0, 400.0, 450.0]), np.array([250.0, 300.0, 400.0]))
        print(f'beweging {name}: {len(xy)} vectoren, {np.median(u):.2f} oost en {np.median(w):.2f} zuid (opgelegd 2,00 en -1,00)')
        assert abs(np.median(u) - 2) < 0.15 and abs(np.median(w) + 1) < 0.15

    # 3. een hele uitgifte op regen die alleen schuift: de andere bewegingen zijn het eens, de spreiding is de ondergrens
    rr, cc = np.meshgrid(np.arange(250, 520, 15), np.arange(200, 500, 15), indexing='ij')
    pts = (rr.ravel(), cc.ravel())
    ctx, _ = _ctx(t0, mv, nkm, points=pts)
    out = features(ctx)
    li = ctx.LEADS.index(60)
    rain = ctx.f['r_gem10'][li] >= 0.5
    for name, *_ in ALTS:
        la, dw = np.median(out[f'xa_{name}_langs_km'][li][rain]), np.median(out[f'xa_{name}_dwars_km'][li][rain])
        print(f'alleen schuiven, {name}: na 60 minuten {la:+.2f} km langs, {dw:+.2f} km dwars')
        assert abs(la) < 1.0 and abs(dw) < 1.0
    floor = np.maximum(SPEED_REL * np.hypot(ctx.br - ctx.pr, ctx.bc - ctx.pc), FLOOR_KM_MIN * 60)[li]
    share = float(np.mean(np.abs(out['xa_spreiding_langs_km'][li] - floor) < 0.5))
    print(f'alleen schuiven: de spreiding langs is op {100 * share:.0f} % van de plekken (binnen 0,5 km) de ondergrens')
    assert share > 0.8
    _checks(ctx, out, 'alleen schuiven')
    print(f'rekentijd op dit beeld: andere bewegingen {features.timing[0]:.2f} s, waaier en vensters {features.timing[1]:.2f} s')

    # 4. regen die afremt en draait: tot een kwartier geleden 1 oost en 1 noord per stap, nu 3 oost. De langere
    # bases zien een langzamere beweging die naar links (noord) afbuigt: langs negatief, dwars positief.
    ctx, _ = _ctx(t0, _Turning(t0, nkm), nkm, points=pts)
    out = features(ctx)
    rain = ctx.f['r_gem10'][li] >= 0.5
    med = {name: (float(np.median(out[f'xa_{name}_langs_km'][li][rain])), float(np.median(out[f'xa_{name}_dwars_km'][li][rain])))
           for name, *_ in ALTS}
    for name, (la, dw) in med.items():
        print(f'afremmen en draaien, {name}: na 60 minuten {la:+.1f} km langs, {dw:+.1f} km dwars')
    # verwacht na 12 stappen: lang2 ongeveer -12 langs en +6 dwars; lang4 -18 en +9 (de paren gemiddeld); glad 0 en 0
    assert med['lang4'][0] < med['lang2'][0] < -5 and med['lang4'][1] > med['lang2'][1] > 2, med
    assert abs(med['glad'][0]) < 2 and abs(med['glad'][1]) < 2, med
    _checks(ctx, out, 'afremmen en draaien')

    # 5. de waaier op een halve vlak regen. P (400, 300), B 40 km westelijker: de beweging gaat naar het oosten, links is
    # het noorden. Spreiding 4 km langs en 2 km dwars, dus de cirkel heeft straal 2 * wortel(8) = 5,66 km.
    pr, pc = np.array([400]), np.array([300])
    br, bc = np.array([[400.0]]), np.array([[260.0]])
    ur, uc, wr, wc, dist, has_dir = axes(pr, pc, br, bc)
    assert (ur[0, 0], uc[0, 0], wr[0, 0], wc[0, 0]) == (0.0, -1.0, -1.0, 0.0)
    sa, sc = np.array([[4.0]]), np.array([[2.0]])

    def seg(d, r=2.0):                       # deel van een cirkel met straal r voorbij een koorde op afstand d
        return (r * r * math.acos(d / r) - d * math.sqrt(r * r - d * d)) / (math.pi * r * r) if d < r else 0.0
    # a. regen ten noorden van rij 397 (evenwijdig aan de beweging, 3,5 km opzij van B): alleen de route op 2 keer de
    # spreiding naar links (rij 396) is nat; de ellips raakt het vanaf 1,75 spreiding, de cirkel vanaf 3,5 / 5,66 * 2.
    img = np.zeros((nk.NROWS, nk.NCOLS), F4)
    img[:397] = 2.0
    o = fan(img, nkm.sample, br, bc, ur, uc, wr, wc, sa, sc)
    print(f'regen opzij: waaier {o["xa_waaier_nat"][0, 0]:.3f} (1/17 = 0,059), afstand {o["xa_waaier_afstand"][0, 0]:.2f} (1,75), '
          f'ellips {o["xa_ellips_nat"][0, 0]:.3f} ({seg(1.75):.3f}), cirkel {o["xa_rond_nat"][0, 0]:.3f} ({seg(2 * 3.5 / math.sqrt(32)):.3f})')
    assert abs(o['xa_waaier_nat'][0, 0] - 1 / 17) < 1e-6 and o['xa_waaier_afstand'][0, 0] == 1.75
    assert abs(o['xa_ellips_nat'][0, 0] - seg(1.75)) < 0.02 and abs(o['xa_rond_nat'][0, 0] - seg(2 * 3.5 / math.sqrt(32))) < 0.03
    assert o['xa_rond_nat'][0, 0] > 2 * o['xa_ellips_nat'][0, 0]          # de cirkel reikt verder opzij dan de ellips
    # b. regen ten westen van kolom 254 (dwars op de beweging, 6,5 km achter B): alleen de snelste route (2 spreidingen
    # naar voren, kolom 252) is nat; de ellips raakt het vanaf 1,625 spreiding, de cirkel (5,66 km) helemaal niet.
    img = np.zeros((nk.NROWS, nk.NCOLS), F4)
    img[:, :254] = 2.0
    o = fan(img, nkm.sample, br, bc, ur, uc, wr, wc, sa, sc)
    print(f'regen erachter: waaier {o["xa_waaier_nat"][0, 0]:.3f} (0,059), afstand {o["xa_waaier_afstand"][0, 0]:.2f} (1,75), '
          f'ellips {o["xa_ellips_nat"][0, 0]:.3f} ({seg(1.625):.3f}), cirkel {o["xa_rond_nat"][0, 0]:.3f} (0)')
    assert abs(o['xa_waaier_nat'][0, 0] - 1 / 17) < 1e-6 and o['xa_waaier_afstand'][0, 0] == 1.75
    assert abs(o['xa_ellips_nat'][0, 0] - seg(1.625)) < 0.02 and o['xa_rond_nat'][0, 0] == 0
    # c. sterkte: de routes lopen over een helling van 0 tot 16 mm/u (oost-west); p50 is B, p90 de op een na sterkste
    img = np.zeros((nk.NROWS, nk.NCOLS), F4)
    img[:, 240:281] = np.linspace(16, 0, 41)[None, :]
    o = fan(img, nkm.sample, br, bc, ur, uc, wr, wc, sa, sc)
    expect = img[400, 260]
    print(f'helling: waaier p50 {o["xa_waaier_p50"][0, 0]:.2f} (bij B {expect:.2f}), p90 {o["xa_waaier_p90"][0, 0]:.2f}, '
          f'deel vanaf 1 mm/u {o["xa_waaier_mm1"][0, 0]:.2f}, geldig {o["xa_waaier_geldig"][0, 0]:.2f}')
    assert abs(o['xa_waaier_p50'][0, 0] - expect) < 1e-5 and o['xa_waaier_p90'][0, 0] > expect + 1
    # d. buiten het radarbereik: niet droog maar niet mee. Ten westen van B geen meting, B en kolom 261 droog, vanaf
    # kolom 262 regen. De routes liggen (afgerond) op kolom 252 tot 268: 6 vallen buiten, 5 op kolom 260 en 6 in de regen.
    img = np.full((nk.NROWS, nk.NCOLS), np.nan, F4)
    img[:, 260:] = 0.0
    img[:, 262:] = 3.0
    o = fan(img, nkm.sample, br, bc, ur, uc, wr, wc, sa, sc)
    print(f'halve waaier buiten bereik: geldig {o["xa_waaier_geldig"][0, 0]:.3f} (11/17 = 0,647), nat {o["xa_waaier_nat"][0, 0]:.3f} (6/11 = 0,545)')
    assert abs(o['xa_waaier_geldig'][0, 0] - 11 / 17) < 1e-6 and abs(o['xa_waaier_nat'][0, 0] - 6 / 11) < 1e-6
    img[:] = np.nan
    o = fan(img, nkm.sample, br, bc, ur, uc, wr, wc, sa, sc)
    assert np.isnan(o['xa_waaier_nat'][0, 0]) and np.isnan(o['xa_waaier_afstand'][0, 0]) and np.isnan(o['xa_rond_nat'][0, 0])

    # 6. aankomst: een strook regen 20 tot 26 km ten westen van P, B schuift 6 km per kwartier naar het westen
    leads = [15, 30, 45, 60, 75, 90, 105, 120]
    br8 = np.full((8, 1), 400.0)
    bc8 = 300.0 - 6.0 * np.arange(1, 9)[:, None]
    img = np.zeros((nk.NROWS, nk.NCOLS), F4)
    img[:, 274:281] = 2.0
    ur, uc, wr, wc, dist, has_dir = axes(pr, pc, br8, bc8)
    sa8 = np.maximum(SPEED_REL * dist, FLOOR_KM_MIN * np.array(leads)[:, None])
    o = fan(img, nkm.sample, br8, bc8, ur, uc, wr, wc, sa8, sa8)
    first, last = arrival(o['xa_waaier_nat'], leads)
    print(f'aankomst: B is nat na {[m for m, x in zip(leads, bc8[:, 0]) if 274 <= round(x) <= 280]} minuten, '
          f'een route na {[m for m, x in zip(leads, o["xa_waaier_nat"][:, 0]) if x > 0]}: eerste {first[0]:.0f}, laatste {last[0]:.0f}')
    assert first[0] < 60 and last[0] > 60 and first[0] >= 30 and last[0] <= 90
    first, last = arrival(np.zeros((8, 1)), leads)
    assert (first[0], last[0]) == (NO_FIRST, NO_LAST)

    # 7. de vensters: zonder beweging is de verplaatste regen het beeld zelf. Een lijn regen door P, langs de beweging
    # (oost-west): het gewone venster (13 x 13 na 60 minuten) ziet 1/13, het halve 1/7, het dubbele 1/25 en de rechthoek
    # (19 lang, 9 breed) 1/9. Dwars op de beweging (noord-zuid) ziet de rechthoek 1/19.
    disp = {n: np.zeros((2, nk.NROWS, nk.NCOLS), F4) for n in nkm.STEPS}
    br1, bc1 = np.full((8, 1), 400.0), 300.0 - 4.0 * np.arange(1, 9)[:, None]
    ur, uc, wr, wc, dist, has_dir = axes(pr, pc, br1, bc1)
    for line, want in (('langs', 1 / 9), ('dwars', 1 / 19)):
        img = np.zeros((nk.NROWS, nk.NCOLS), F4)
        if line == 'langs':
            img[400, :] = 2.0
        else:
            img[:, 300] = 2.0
        w = windows(img, disp, pr, pc, leads, nkm.STEPS, ur, uc, wr, wc, has_dir)
        ref = ndimage.uniform_filter((img >= nk.WET).astype(F4), 13, mode='constant')[400, 300]
        got = {k: float(w[f'{k}_nat'][3, 0]) for k in ('basis', 'half', 'dubbel', 'langs')}
        print(f'lijn {line} de beweging, na 60 minuten: ' + ', '.join(f'{k} {x:.3f}' for k, x in got.items()) + f' (venster_nat {ref:.3f})')
        assert abs(got['basis'] - ref) < 1e-6 and abs(got['basis'] - 1 / 13) < 1e-6 and abs(got['langs'] - want) < 1e-6
        if line == 'langs':
            assert abs(got['half'] - 1 / 7) < 1e-6 and abs(got['dubbel'] - 1 / 25) < 1e-6
    print('zelftest geslaagd')


def echt(stamps: list[str]) -> None:
    """Op echte uitgiften: de controles van de zelftest, de rekentijd, en hoe ver het bronpunt uit de losse vectoren
    (zonder uitsmeren over het hele beeld) van dat van nk.motion ligt."""
    import nowcast_kenmerken as nkm
    rad = nk.Radar()
    for s in stamps:
        t = int(dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc).timestamp())
        ctx, cols = _ctx(t, rad, nkm)
        if ctx is None:
            print(f'{s}: geen uitgifte')
            continue
        t1 = time.perf_counter()
        out = features(ctx)
        took = time.perf_counter() - t1
        _checks(ctx, out, s)
        # het gewone bronpunt, maar dan met de losse vectoren en de weging op de punten
        src = track(Field(*sparse_motion([ctx.past[3]] + [rad.mmh(t - k * nk.STEP) for k in (2, 1)] + [ctx.now], 1)), ctx.pr, ctx.pc, ctx.STEPS)
        gap = np.hypot(np.stack([src[n][0] for n in ctx.STEPS]) - ctx.br, np.stack([src[n][1] for n in ctx.STEPS]) - ctx.bc)
        print(f'{s}: {took:.2f} s ({features.timing[0]:.2f} s andere bewegingen, {features.timing[1]:.2f} s waaier en vensters); '
              f'bronpunt uit de losse vectoren tegen dat van nk.motion: mediaan {np.median(gap[-1]):.2f} km, hoogstens {gap[-1].max():.2f} km na 120 minuten')
        li = ctx.LEADS.index(120)
        for k in NAMES:
            v = out[k][li]
            print(f'   {k:28s} na 120 min: {np.nanpercentile(v, 10):8.2f} {np.nanpercentile(v, 50):8.2f} {np.nanpercentile(v, 90):8.2f}  NaN {np.isnan(v).mean():.2f}')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'zelftest':
        zelftest()
    elif len(sys.argv) > 2 and sys.argv[1] == 'echt':
        echt(sys.argv[2:])
    else:
        print(__doc__)
