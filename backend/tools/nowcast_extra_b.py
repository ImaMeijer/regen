"""Extra kenmerken uit het toernooi, richting b (17 december 2026): groei en afname.

    python backend/tools/nowcast_extra_b.py zelftest

Waarom. Bij regen vanaf 1 mm/u zit 88 % van het vals alarm waar het bronpunt al nat is: de regen komt aan, maar zwakker
of sterker dan verwacht. De kenmerken van versie 2 kijken naar hetzelfde stukje lucht eerder (meebewegend), niet naar
wat er op vaste plekken gebeurt, en volgen geen buien. Deze module voegt vijf groepen toe (experiment 4 en 1 uit het
rapport met acht experimenten):

1. xb_groei<m>_...: groei en afname op vaste plekken. Het beeld van m minuten geleden, verplaatst naar nu, naast het
   beeld van nu: log(nu + 0,1) min log(verplaatst + 0,1), alleen waar een van beide nat is, gemiddeld over vakken van
   5 x 5 en 15 x 15 km. Die kaart bij P, het gemiddelde en het minimum langs de route naar P, en hoeveel natte cellen
   meetelden. Positief: de regen werd daar sterker of groter.
2. xb_vp<m>_...: hoe goed verplaatsen net werkte, binnen 10 en 40 km van B: dezelfde verplaatsing van m minuten geleden
   tegen het beeld van nu. Fout in het natte oppervlak, fout in de sterkte, de samenhang van de beelden, en de
   verschuiving die de samenhang het hoogst maakt, met die samenhang (na 30 minuten gezocht tot 5 km, na 60 minuten tot
   10 km). Positief: nu natter of sterker dan verplaatst.
3. xb_spoor_..., xb_samensmelten_..., xb_splitsen_...: de bui waar B in of bij ligt (binnen 10 km), echt gevolgd. Op
   15, 30, 60, 120 en 180 minuten terug de bui die na verplaatsen het meest overlapt: hoe lang hij te volgen is, hoe
   zijn oppervlak en hoogste sterkte veranderden, en welk deel samensmolt of zich afsplitste.
4. ..._m180: de regen binnen 10 km en de bui bij hetzelfde stukje lucht 180 minuten geleden.
5. xb_hoogte_...: de hoogste echotop binnen 10 km, 60 minuten geleden (meebewegend), en de grootste stijging per
   kwartier in het laatste uur.

Tijden. Alleen wat er op t bekend was: radarbeelden van t, t-15, t-30, t-60, t-120 en t-180 minuten (beeld t-180 kan op
de vorige radardag liggen), de hoogte van de buien van t-45 en t-60 minuten, de beweging van nu (ctx.v, uit de beelden
van t-15 tot t) en de kenmerken van versie 2 die daar al uit volgen. Nooit een beeld na t; de uitkomst wordt niet
gelezen.

De beweging van nu wordt ook voor het verleden gebruikt (zoals de meebewegende kenmerken van versie 2 en
verplaatsen_raak dat doen): de verplaatsing van 15 tot 60 minuten geleden is dus niet precies de verwachting die toen
gemaakt was. Dat scheelt rekentijd (geen tweede pysteps) en is genoeg zolang de beweging in een uur weinig verandert;
waar ze wel verandert, ziet het model dat als een slechte verplaatsing (lage samenhang, verschuiving)."""
from __future__ import annotations

import math
import os
import sys
import types
import warnings

import numpy as np
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nowcast_kern as nk  # noqa: E402

F4 = np.float32
GROWTH_BACK = (3, 6, 12)              # stappen terug: 15, 30 en 60 minuten
GROWTH_BOX = (5, 15)                  # vakken van 5 x 5 en 15 x 15 km
VP_WINDOWS = ((10, 21), (40, 81))     # (km, breedte in cellen): binnen 10 en 40 km van B, zoals WINDOWS in nowcast_kenmerken
# Verschuiven alleen na 30 en 60 minuten: na 15 minuten is de fout meestal kleiner dan het rooster van 2 km. Na 30 minuten
# binnen 5 km, na 60 minuten binnen 10 km. Op 4 juli 2021 (vier uitgiften, natte plekken, venster van 40 km, gezocht tot
# 14 km) was de mediaan van de beste verschuiving na 30 minuten 0 tot 4,5 km en na 60 minuten 4,5 tot 10 km; binnen 5 km
# zoeken gaf na 60 minuten op de drie proefdagen meestal de rand (mediaan 4,5 km).
SHIFT_KM = {6: 5.0, 12: 10.0}
VAR_MIN = 0.01                        # minder spreiding in een venster: structuurloos, geen samenhang (zie _corr)
OBJECT_MMH = 0.5                      # een bui zoals in nowcast_kenmerken: vanaf 0,5 mm/u, minstens 4 cellen
TRACK_BACK = (3, 6, 12, 24, 36)       # stappen terug waarop de bui gezocht wordt: 15, 30, 60, 120, 180 minuten
NEAR_KM = 10.0                        # B hoort bij een bui als hij erin ligt of er hoogstens zo ver buiten
LONG = 36                             # 180 minuten
TRACK_NAMES = ['xb_spoor_min', 'xb_spoor_opp_m30', 'xb_spoor_opp_m60', 'xb_spoor_max_m30', 'xb_spoor_max_m60',
               'xb_samensmelten_m30', 'xb_splitsen_m30', 'xb_samensmelten_m60', 'xb_splitsen_m60']


def _shifts(km: float) -> list[tuple[int, int]]:
    """Verschuivingen (rijen, kolommen) op het rooster van 2 km tot en met km, de kleinste eerst (bij gelijke samenhang
    wint de kleinste): 21 binnen 5 km, 81 binnen 10 km."""
    r = int(km // 2)
    return sorted(((dy, dx) for dy in range(-r, r + 1) for dx in range(-r, r + 1) if 4 * (dy * dy + dx * dx) <= km * km),
                  key=lambda s: s[0] ** 2 + s[1] ** 2)


SHIFTS = {k: _shifts(km) for k, km in SHIFT_KM.items()}


def _box(a: np.ndarray, size: int) -> np.ndarray:
    return ndimage.uniform_filter(a, size, mode='constant')


def _lg(z: np.ndarray) -> np.ndarray:
    """log(z + 0,1) min log(0,1): droog is 0, zodat de rand van het beeld (nullen) droog is."""
    return np.log1p(F4(10) * z).astype(F4)


def _route(at_p: np.ndarray, at_b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Gemiddelde en minimum langs de route naar P, per aantal minuten vooruit (NaN telt niet mee). De regen die na n
    stappen op P is, is na j stappen bij het bronpunt van n - j stappen; de bronpunten van de kortere tijden vooruit
    liggen dus op zijn route, een kwartier uit elkaar (bij een beweging die niet verandert precies, en dat is wat
    nk.displacements aanneemt). De route voor minuten[i] is P en de bronpunten 0 tot en met i."""
    s = np.concatenate([np.asarray(at_p, F4)[None], at_b])
    ok = np.isfinite(s)
    cnt = np.cumsum(ok, 0)[1:]
    tot = np.cumsum(np.where(ok, s, 0), 0)[1:]
    mean = np.where(cnt > 0, tot / np.maximum(cnt, 1), np.nan).astype(F4)
    return mean, np.fmin.accumulate(s, 0)[1:].astype(F4)


# ---------------------------------------------------------------- 1. groei en afname op vaste plekken
def _growth(ctx, moved: dict, out: dict) -> None:
    S = lambda m: ctx.sample(m, ctx.br, ctx.bc)  # noqa: E731
    pr, pc = ctx.pr, ctx.pc
    o_ok = np.isfinite(ctx.now)
    for k in GROWTH_BACK:
        ok = o_ok & np.isfinite(moved[k])
        oz, az = np.where(ok, ctx.now, 0).astype(F4), np.where(ok, moved[k], 0).astype(F4)
        m = ok & ((oz >= nk.WET) | (az >= nk.WET))
        g = np.where(m, _lg(oz) - _lg(az), 0).astype(F4)
        mf = m.astype(F4)
        name = f'xb_groei{k * 5}'
        for size in GROWTH_BOX:
            den = _box(mf, size)
            has = den > 0.5 / size ** 2                   # minstens een halve cel: afrondfouten van het filter niet meetellen
            gb = np.where(has, _box(g, size) / np.where(has, den, 1), np.nan).astype(F4)
            out[f'{name}_p{size}'] = gb[pr, pc]
            if size == 15:
                out[f'{name}_route'], out[f'{name}_route_min'] = _route(gb[pr, pc], S(gb))
                n = np.where(has, den * size * size, 0).astype(F4)
                out[f'{name}_n_p'] = n[pr, pc]
                out[f'{name}_n_route'] = _route(n[pr, pc], S(n))[0]


# ---------------------------------------------------------------- 2. hoe goed werkte verplaatsen net
def _blocks2(a: np.ndarray) -> np.ndarray:
    """Gemiddelde over vakken van 2 x 2 km (de laatste rij valt weg)."""
    h, w = a.shape[0] // 2 * 2, a.shape[1] // 2 * 2
    return a[:h, :w].reshape(h // 2, 2, w // 2, 2).mean((1, 3)).astype(F4)


def _corr(a2: np.ndarray, b2: np.ndarray, w2: int, r2: np.ndarray, c2: np.ndarray, shifts) -> np.ndarray:
    """Samenhang (Pearson) van a2 en b2 in een venster van w2 x w2 rond (r2, c2), met b2 verschoven over elke
    verschuiving (dy, dx): b2(x + s) tegen a2(x). (verschuivingen, minuten, plekken); NaN als een van beide in het
    venster vrijwel geen spreiding heeft (droog of overal even nat)."""
    ma, mb = _box(a2, w2), _box(b2, w2)
    va, vb = _box(a2 * a2, w2) - ma * ma, _box(b2 * b2, w2) - mb * mb
    smp = lambda m, dr, dc: np.where(np.isfinite(r2), m[np.clip(np.nan_to_num(r2).astype(int) + dr, 0, m.shape[0] - 1),  # noqa: E731
                                                       np.clip(np.nan_to_num(c2).astype(int) + dc, 0, m.shape[1] - 1)], np.nan)
    ma_p, va_p = smp(ma, 0, 0), smp(va, 0, 0)
    pad = max(max(abs(dy), abs(dx)) for dy, dx in shifts)
    bp = np.pad(b2, pad)                                # buiten het beeld droog (0), net als _box
    h, w = a2.shape
    out = []
    for dy, dx in shifts:
        bs = bp[pad + dy:pad + dy + h, pad + dx:pad + dx + w]
        mab = smp(_box(a2 * bs, w2), 0, 0)
        mb_p, vb_p = smp(mb, dy, dx), smp(vb, dy, dx)
        ok = (va_p > VAR_MIN) & (vb_p > VAR_MIN)
        out.append(np.where(ok, (mab - ma_p * mb_p) / np.sqrt(np.where(ok, va_p * vb_p, 1)), np.nan))
    return np.stack(out).astype(F4)


def _advection_skill(ctx, moved: dict, out: dict) -> None:
    S = lambda m: ctx.sample(m, ctx.br, ctx.bc)  # noqa: E731
    o_ok = np.isfinite(ctx.now)
    inside = np.isfinite(ctx.br) & np.isfinite(ctx.bc) & (ctx.br >= 0) & (ctx.br <= nk.NROWS - 1) & (ctx.bc >= 0) & (ctx.bc <= nk.NCOLS - 1)
    # het rooster van 2 km: cel i heeft het midden van de cellen 2i en 2i + 1 van 1 km
    r2 = np.where(inside, np.rint((ctx.br - 0.5) / 2), np.nan)
    c2 = np.where(inside, np.rint((ctx.bc - 0.5) / 2), np.nan)
    for k in GROWTH_BACK:
        minutes = k * 5
        ok = o_ok & np.isfinite(moved[k])                 # alleen cellen met een meting in beide
        oz, az = np.where(ok, ctx.now, 0).astype(F4), np.where(ok, moved[k], 0).astype(F4)
        wo, wa = (oz >= nk.WET).astype(F4), (az >= nk.WET).astype(F4)
        lo, la = np.log(np.maximum(oz, nk.WET)) * wo, np.log(np.maximum(az, nk.WET)) * wa
        for km, size in VP_WINDOWS:
            cells = size * size
            no, na = S(_box(wo, size)) * cells, S(_box(wa, size)) * cells          # natte cellen in het venster
            so, sa = S(_box(lo, size)) * cells, S(_box(la, size)) * cells          # som van de log-sterkte daarvan
            name = f'xb_vp{minutes}'
            out[f'{name}_opp_{km}'] = np.where(no + na >= 0.5, np.log((no + 1) / (na + 1)), np.nan).astype(F4)
            both = (no >= 0.5) & (na >= 0.5)
            out[f'{name}_sterkte_{km}'] = np.where(both, so / np.where(both, no, 1) - sa / np.where(both, na, 1), np.nan).astype(F4)
        a2, b2 = _blocks2(_lg(oz)), _blocks2(_lg(az))
        for km, size in VP_WINDOWS:
            w2 = (size + 1) // 2                          # 11 en 41 cellen van 2 km
            shifts = SHIFTS.get(k, [(0, 0)])
            c = _corr(a2, b2, w2, r2, c2, shifts)
            out[f'xb_vp{minutes}_samenhang_{km}'] = c[0]
            if k in SHIFTS:
                with warnings.catch_warnings():
                    warnings.simplefilter('ignore', RuntimeWarning)
                    best = np.nanmax(c, 0)
                any_ok = np.isfinite(c).any(0)
                which = np.argmax(np.where(np.isfinite(c), c, -np.inf), 0)     # bij gelijke waarden de eerste: de kleinste
                dist = np.array([2.0 * math.hypot(dy, dx) for dy, dx in shifts], F4)
                out[f'xb_vp{minutes}_schuif_km_{km}'] = np.where(any_ok, dist[which], np.nan).astype(F4)
                out[f'xb_vp{minutes}_samenhang_best_{km}'] = np.where(any_ok, best, np.nan).astype(F4)


# ---------------------------------------------------------------- 3. buien volgen
def _objects(img: np.ndarray):
    """(labels, aantal, oppervlak, hoogste sterkte) van de buien zoals object_maps in nowcast_kenmerken ze maakt."""
    z = np.where(np.isfinite(img), img, 0).astype(F4)
    lab, n = ndimage.label(z >= OBJECT_MMH, structure=np.ones((3, 3), int))
    if n:
        keep = np.bincount(lab.ravel(), minlength=n + 1) >= 4
        keep[0] = False
        new = (np.cumsum(keep) * keep).astype(np.int32)
        lab, n = new[lab], int(keep.sum())
    area = np.bincount(lab.ravel(), minlength=n + 1).astype(np.float64)
    peak = np.asarray(ndimage.maximum(z, lab, index=np.arange(n + 1)), np.float64) if n else np.zeros(1)
    return lab, n, area, peak


def _nearest(lab: np.ndarray):
    """Per cel het label van de dichtstbijzijnde bui en de afstand (km) tot die bui (0 erin)."""
    dist, (ir, ic) = ndimage.distance_transform_edt(lab == 0, return_indices=True)
    return lab[ir, ic], dist.astype(F4)


def _match(lab0, n0, area0, moved, n_k, area_k):
    """Buien van nu tegen de verplaatste buien van toen. Een paar telt als de overlap minstens een tiende van de kleinste
    van de twee is (en minstens één cel). Per bui van nu: de bui van toen met de grootste overlap (best_j), of er een is
    (gevonden), en twee aandelen. Samensmelten: het deel van de overlap van deze bui dat niet van die grootste voorganger
    komt (0 = één voorganger, 0,5 = twee even grote). Splitsen: het deel van de overlap van die voorganger dat naar andere
    buien van nu ging (0 = alleen naar deze bui, 0,5 = in twee gelijke delen). Aandelen, geen aantallen: een frontale band
    valt uiteen in veel kleine buien, en een aantal zegt dan vooral hoe groot de bui is; kleine stukjes tellen in een
    aandeel weinig mee."""
    best_j, found = np.zeros(n0 + 1, np.int64), np.zeros(n0 + 1, bool)
    merge, split = np.full(n0 + 1, np.nan, F4), np.full(n0 + 1, np.nan, F4)
    both = (lab0 > 0) & (moved > 0)
    if n_k == 0 or not both.any():
        return best_j, found, merge, split
    code = lab0[both].astype(np.int64) * (n_k + 1) + moved[both]
    u, cnt = np.unique(code, return_counts=True)
    i, j = u // (n_k + 1), u % (n_k + 1)
    keep = cnt >= np.maximum(1, 0.1 * np.minimum(area0[i], area_k[j]))
    i, j, cnt = i[keep], j[keep], cnt[keep].astype(np.float64)
    if not len(i):
        return best_j, found, merge, split
    o = np.lexsort((-cnt, i))
    first = np.r_[True, np.diff(i[o]) != 0]
    bi, bj, bc = i[o][first], j[o][first], cnt[o][first]
    best_j[bi], found[bi] = bj, True
    to_i, from_j = np.bincount(i, weights=cnt, minlength=n0 + 1), np.bincount(j, weights=cnt, minlength=n_k + 1)
    merge[bi] = 1 - bc / to_i[bi]
    split[bi] = 1 - bc / from_j[bj]
    return best_j, found, merge, split


def _track(ctx, images: dict, disp: dict, objs: dict, out: dict) -> None:
    lab0, n0, area0, peak0 = objs[0]
    if n0 == 0:
        for name in TRACK_NAMES:
            out[name] = np.full((ctx.n_l, ctx.n_p), np.nan, F4)
        return
    per = {name: np.full(n0 + 1, np.nan, F4) for name in TRACK_NAMES}
    alive, spoor = np.ones(n0 + 1, bool), np.zeros(n0 + 1, F4)
    for k in TRACK_BACK:
        if images.get(k) is None:                 # 180 minuten terug ontbreekt: het spoor stopt bij 120
            break
        lab_k, n_k, area_k, peak_k = objs[k]
        moved = np.rint(np.nan_to_num(nk.warp(lab_k.astype(F4), disp[k], cval=0.0, order=0))).astype(np.int64)
        best_j, found, merge, split = _match(lab0, n0, area0, moved, n_k, area_k)
        alive &= found
        spoor = np.where(alive, F4(k * 5), spoor)
        if k in (6, 12):
            m = k * 5
            per[f'xb_spoor_opp_m{m}'] = np.where(found, np.log((area0 + 10) / (area_k[best_j] + 10)), np.nan).astype(F4)
            per[f'xb_spoor_max_m{m}'] = np.where(found, np.log((peak0 + 1) / (peak_k[best_j] + 1)), np.nan).astype(F4)
            per[f'xb_samensmelten_m{m}'], per[f'xb_splitsen_m{m}'] = merge, split
    per['xb_spoor_min'] = spoor
    near, dist = _nearest(lab0)
    idx, d_b = ctx.sample(near.astype(F4), ctx.br, ctx.bc), ctx.sample(dist, ctx.br, ctx.bc)
    use = np.isfinite(idx) & (d_b <= NEAR_KM)
    ii = np.where(use, idx, 0).astype(int)
    for name in TRACK_NAMES:
        a = per[name]
        a[0] = np.nan
        out[name] = np.where(use, a[ii], np.nan).astype(F4)


# ---------------------------------------------------------------- 4. een langere geschiedenis
def _long(ctx, images: dict, disp: dict, objs: dict, out: dict) -> None:
    names = ('xb_r_gem10_m180', 'xb_bui_opp_km2_m180', 'xb_d_gem10_m180', 'xb_groei_opp_m180')
    img = images.get(LONG)
    if img is None:
        for name in names:
            out[name] = np.full((ctx.n_l, ctx.n_p), np.nan, F4)
        return
    d = disp[LONG]
    b3r, b3c = ctx.br + ctx.sample(d[1], ctx.br, ctx.bc), ctx.bc + ctx.sample(d[0], ctx.br, ctx.bc)
    z = np.where(np.isfinite(img), img, 0).astype(F4)
    out['xb_r_gem10_m180'] = ctx.sample(_box(z, 21), b3r, b3c)             # zoals r_gem10_m120
    lab, n, area, _ = objs[LONG]
    opp = area[_nearest(lab)[0]].astype(F4) if n else np.zeros(img.shape, F4)
    out['xb_bui_opp_km2_m180'] = ctx.sample(opp, b3r, b3c)                 # zoals bui_opp_km2_m120
    out['xb_d_gem10_m180'] = (ctx.f['r_gem10'] - out['xb_r_gem10_m180']).astype(F4)
    out['xb_groei_opp_m180'] = np.log((ctx.f['bui_opp_km2'] + 10) / (out['xb_bui_opp_km2_m180'] + 10)).astype(F4)


# ---------------------------------------------------------------- 5. groei in de hoogte
def _height(ctx, out: dict) -> None:
    f = ctx.f
    h0, h15, h30 = f['hoogte_max10_km'], f['hoogte_max10_m15'], f['hoogte_max10_m30']
    near_ok = np.isfinite(h0)                     # zoals in versie 2: alleen waar de hoogte rond B nu te zien is
    then = {}
    for k in (9, 12):
        hk = ctx.eth.km(ctx.t - k * nk.STEP) if ctx.eth is not None else None
        if hk is None:
            then[k] = np.full((ctx.n_l, ctx.n_p), np.nan, F4)
            continue
        d = ctx.disp[k]
        b2r, b2c = ctx.br + ctx.sample(d[1], ctx.br, ctx.bc), ctx.bc + ctx.sample(d[0], ctx.br, ctx.bc)
        mx = ndimage.maximum_filter(np.where(np.isfinite(hk), hk, 0).astype(F4), 21, mode='constant')
        then[k] = np.where(near_ok, ctx.sample(mx, b2r, b2c), np.nan).astype(F4)
    out['xb_hoogte_max10_m60'] = then[12]
    out['xb_d_hoogte_max10_m60'] = (h0 - then[12]).astype(F4)
    # alle vier de kwartieren moeten bekend zijn: met een ontbrekend beeld is het maximum over minder kwartieren een ander
    # getal (controle van 17 december 2026), dus dan onbekend
    rises = np.stack([h0 - h15, h15 - h30, h30 - then[9], then[9] - then[12]])
    out['xb_hoogte_stijging_max'] = np.where(np.isfinite(rises).all(0), np.max(np.nan_to_num(rises), 0), np.nan).astype(F4)


# ---------------------------------------------------------------- samen
def features(ctx) -> dict[str, np.ndarray]:
    out: dict[str, np.ndarray] = {}
    # de beelden van 15, 30 en 60 minuten geleden, verplaatst naar nu met de beweging van nu (zoals verplaatsen_raak)
    moved = {k: nk.warp(ctx.past[k], ctx.disp[k]) for k in GROWTH_BACK}
    _growth(ctx, moved, out)
    _advection_skill(ctx, moved, out)
    # beelden voor het volgen: nu, 15 ... 120 minuten (al in ctx) en 180 minuten (kan op de vorige radardag liggen)
    t_long = ctx.t - LONG * nk.STEP
    images = {0: ctx.now, **{k: ctx.past[k] for k in TRACK_BACK if k in ctx.past}}
    images[LONG] = ctx.rad.mmh(t_long) if ctx.rad.usable(t_long) else None
    disp = {k: ctx.disp[k] for k in TRACK_BACK if k in ctx.disp}
    if images[LONG] is not None:
        # 36 stappen terug: eerst 12, dan vanaf daar 24 (de beweging verandert niet, zoals in nk.displacements)
        d12, d24 = ctx.disp[12], ctx.disp[24]
        disp[LONG] = (d12 + np.stack([nk.warp(d24[0], d12), nk.warp(d24[1], d12)])).astype(F4)
    objs = {k: _objects(img) for k, img in images.items() if img is not None}
    _track(ctx, images, disp, objs, out)
    _long(ctx, images, disp, objs, out)
    _height(ctx, out)
    return out


# ---------------------------------------------------------------- zelftest
class _Regen:
    """Verzonnen regen: veertig vlekken die met een vaste snelheid v schuiven (cellen per stap: oost, zuid). De sterkte
    gaat maal exp(tempo x stappen sinds t0) (groei in de tijd, overal) en maal exp(zone x kolommen voorbij kolom 300, tot
    hoogstens kolom 420) (groei op een vaste plek: de regen wordt sterker terwijl hij door die strook trekt)."""

    def __init__(self, t0: int, v=(2.0, -1.0), tempo: float = 0.0, zone: float = 0.0):
        rng = np.random.default_rng(7)
        self.t0, self.v, self.tempo = t0, v, tempo
        self.blobs = [(rng.uniform(200, 560), rng.uniform(150, 550), rng.uniform(5, 14), rng.uniform(4, 12)) for _ in range(40)]
        self.yy, self.xx = np.mgrid[0:nk.NROWS, 0:nk.NCOLS].astype(F4)
        self.mult = np.exp(zone * np.clip(self.xx - 300, 0, 120)).astype(F4)
        self.cache = {}

    def usable(self, t):
        return True

    def mmh(self, t):
        if t not in self.cache:
            n = (t - self.t0) / nk.STEP
            a = np.zeros((nk.NROWS, nk.NCOLS), F4)
            for r, c, size, amp in self.blobs:
                rr, cc = r + self.v[1] * n, c + self.v[0] * n
                r0, r1 = max(0, int(rr - 4 * size)), min(nk.NROWS, int(rr + 4 * size) + 2)
                c0, c1 = max(0, int(cc - 4 * size)), min(nk.NCOLS, int(cc + 4 * size) + 2)
                if r0 < r1 and c0 < c1:
                    a[r0:r1, c0:c1] += amp * np.exp(-((self.yy[r0:r1, c0:c1] - rr) ** 2 + (self.xx[r0:r1, c0:c1] - cc) ** 2) / (2 * size * size))
            a *= F4(math.exp(self.tempo * n)) * self.mult
            a[a < 0.05] = 0
            self.cache[t] = a
        return self.cache[t].copy()


class _Hoogte:
    """Verzonnen hoogte van de buien: overal waar het vanaf 0,5 mm/u regent even hoog, met een hoogte die in het uur
    voor t0 stijgt van 3,0 naar 5,6 km, het meest (2 km) tussen 45 en 30 minuten ervoor."""

    def __init__(self, rad, t0: int):
        self.rad, self.t0 = rad, t0

    def km(self, t):
        n = (t - self.t0) / nk.STEP
        h = float(np.interp(n, [-12, -9, -6, -3, 0], [3.0, 3.2, 5.2, 5.4, 5.6]))
        return np.where(self.rad.mmh(t) >= 0.5, h, 0).astype(F4)


class _Samen:
    """Stilstaande vlekken: twee die in het laatste half uur samengroeien, één die in twee uiteenvalt, één die gelijk
    blijft en één die er pas sinds 10 minuten is."""

    def __init__(self, t0: int):
        self.t0 = t0
        self.yy, self.xx = np.mgrid[0:nk.NROWS, 0:nk.NCOLS].astype(F4)

    def usable(self, t):
        return True

    def mmh(self, t):
        n = (t - self.t0) / nk.STEP
        grow, shrink = 6 + 0.5 * max(0.0, n + 6), 9 - 0.5 * max(0.0, n + 6)       # tot een half uur geleden 6 en 9, nu 9 en 6
        blobs = [(380, 300, grow), (380, 332, grow), (250, 450, shrink), (250, 482, shrink), (480, 420, 7)]
        if n >= -2:
            blobs.append((300, 200, 6))
        a = np.zeros((nk.NROWS, nk.NCOLS), F4)
        for r, c, s in blobs:
            a += 5 * np.exp(-((self.yy - r) ** 2 + (self.xx - c) ** 2) / (2 * s * s))
        a[a < 0.05] = 0
        return a


class _Wacht:
    """Laat alleen beelden tot en met t door: features mag niets na het moment van uitgifte vragen."""

    def __init__(self, src, t: int):
        self.src, self.t = src, t

    def _check(self, t):
        assert t <= self.t, f'beeld van {(t - self.t) // 60} minuten na de uitgifte gevraagd'

    def usable(self, t):
        self._check(t)
        return self.src.usable(t)

    def mmh(self, t):
        self._check(t)
        return self.src.mmh(t)

    def km(self, t):
        self._check(t)
        return self.src.km(t)


def _ctx(rad, t: int, pts, eth=None, v=None):
    """Een ctx zoals issue_rows hem maakt (de kenmerken van versie 2 komen uit issue_rows zelf). Met v een eigen
    beweging in plaats van die uit pysteps."""
    import nowcast_kenmerken as nkm
    f, _, v_ps, _ = nkm.issue_rows(t, rad, nkm.Harmonie(), None, 0, 0, points=pts, eth=eth)
    v = v_ps if v is None else np.asarray(v, F4)
    disp = nk.displacements(v, nkm.STEPS)
    pr, pc = np.asarray(pts[0]), np.asarray(pts[1])
    br = np.stack([pr + disp[n][1, pr, pc] for n in nkm.STEPS]).astype(F4)
    bc = np.stack([pc + disp[n][0, pr, pc] for n in nkm.STEPS]).astype(F4)
    return types.SimpleNamespace(t=t, rad=_Wacht(rad, t), har=None, eth=_Wacht(eth, t) if eth is not None else None, st=None,
                                 pr=pr, pc=pc, br=br, bc=bc, disp=disp, v=v, prev_v=None,
                                 now=rad.mmh(t), past={k: rad.mmh(t - k * nk.STEP) for k in nkm.BACK}, LEADS=nkm.LEADS,
                                 STEPS=nkm.STEPS, BACK=nkm.BACK, n_l=len(nkm.LEADS), n_p=len(pr), sample=nkm.sample, f=f)


def _med(a, sel=None) -> float:
    a = np.asarray(a, np.float64)
    if sel is not None:
        a = np.broadcast_to(a, sel.shape)[sel]
    a = a[np.isfinite(a)]
    return float(np.median(a)) if len(a) else float('nan')


def zelftest() -> None:
    """Op verzonnen regen: betekent elk kenmerk wat de kop zegt?"""
    import time
    t0 = 1_625_400_000
    rr, cc = np.meshgrid(np.arange(250, 520, 15), np.arange(200, 500, 15), indexing='ij')
    pts = (rr.ravel(), cc.ravel())
    li60, li120 = 3, 7                              # minuten[3] = 60, minuten[7] = 120
    np.seterr(all='ignore')

    # A. alleen schuiven, en de hoogte stijgt in het uur ervoor
    rad = _Regen(t0)
    ctx = _ctx(rad, t0, pts, eth=_Hoogte(rad, t0))
    tic = time.perf_counter()
    x = features(ctx)
    took = time.perf_counter() - tic
    rain = ctx.f['r_gem10'] >= 0.5
    print(f'A. alleen schuiven ({len(x)} kenmerken, {took:.2f} s voor {ctx.n_p} plekken; radar en hoogte bewaakt: geen beeld na t gevraagd):')
    vals = {n: _med(x[n], rain) for n in ('xb_groei15_p15', 'xb_groei60_p15', 'xb_groei60_route', 'xb_vp60_opp_10', 'xb_vp60_sterkte_10',
                                          'xb_vp60_samenhang_10', 'xb_vp60_samenhang_40', 'xb_vp60_schuif_km_10', 'xb_spoor_min',
                                          'xb_spoor_opp_m60', 'xb_spoor_max_m60', 'xb_samensmelten_m60', 'xb_splitsen_m60', 'xb_groei_opp_m180')}
    for n, val in vals.items():
        print(f'   {n:24s} {val:+.3f}')
    ratio180 = _med(x['xb_r_gem10_m180'] / ctx.f['r_gem10'], rain)
    print(f'   regen binnen 10 km 180 minuten geleden gedeeld door nu: {ratio180:.3f} (verwacht 1)')
    assert all(abs(vals[n]) < 0.05 for n in ('xb_groei15_p15', 'xb_groei60_p15', 'xb_groei60_route', 'xb_vp60_opp_10', 'xb_vp60_sterkte_10',
                                             'xb_spoor_opp_m60', 'xb_spoor_max_m60', 'xb_groei_opp_m180')), vals
    assert vals['xb_vp60_samenhang_10'] > 0.95 and vals['xb_vp60_samenhang_40'] > 0.95 and vals['xb_vp60_schuif_km_10'] == 0
    assert vals['xb_spoor_min'] == 180 and vals['xb_samensmelten_m60'] == 0 and vals['xb_splitsen_m60'] == 0
    assert abs(ratio180 - 1) < 0.05
    h = {n: _med(x[n], rain) for n in ('xb_hoogte_max10_m60', 'xb_d_hoogte_max10_m60', 'xb_hoogte_stijging_max')}
    print(f'   hoogte: een uur geleden {h["xb_hoogte_max10_m60"]:.2f} km (opgelegd 3,0), gestegen {h["xb_d_hoogte_max10_m60"]:.2f} km '
          f'(2,6), grootste stijging per kwartier {h["xb_hoogte_stijging_max"]:.2f} km (2,0, tussen 45 en 30 minuten geleden)')
    assert abs(h['xb_hoogte_max10_m60'] - 3.0) < 0.05 and abs(h['xb_d_hoogte_max10_m60'] - 2.6) < 0.05 and abs(h['xb_hoogte_stijging_max'] - 2.0) < 0.05

    # D. dezelfde regen, maar met een beweging die 30 % te traag is: verplaatsen zit er na een half uur 4,0 km naast en
    # na een uur 8,0 km (0,3 x 2,24 km per stap)
    v_true = np.zeros((2, nk.NROWS, nk.NCOLS), F4)
    v_true[0], v_true[1] = 2.0, -1.0
    ctx_d = _ctx(rad, t0, pts, v=0.7 * v_true)
    xd = features(ctx_d)
    rain_d = ctx_d.f['r_gem10'] >= 0.5
    d = {n: _med(xd[n], rain_d) for n in ('xb_vp30_schuif_km_10', 'xb_vp60_schuif_km_10', 'xb_vp60_schuif_km_40', 'xb_vp60_samenhang_10',
                                          'xb_vp60_samenhang_best_10', 'xb_vp60_opp_40', 'xb_vp60_sterkte_40')}
    gain = _med(xd['xb_vp60_samenhang_best_10'] - xd['xb_vp60_samenhang_10'], rain_d)
    noise5, noise15 = _med(np.abs(xd['xb_groei60_p5']), rain_d), _med(np.abs(xd['xb_groei60_p15']), rain_d)
    print(f'D. beweging 30 % te traag: beste verschuiving na 30 minuten {d["xb_vp30_schuif_km_10"]:.1f} km (fout 4,0 km), na 60 minuten '
          f'{d["xb_vp60_schuif_km_10"]:.1f} en {d["xb_vp60_schuif_km_40"]:.1f} km (fout 8,0 km; op het rooster 7,2 of 8,9); samenhang '
          f'{d["xb_vp60_samenhang_10"]:.3f}, na verschuiven {d["xb_vp60_samenhang_best_10"]:.3f} (+{gain:.3f}); fout in oppervlak '
          f'{d["xb_vp60_opp_40"]:+.3f} en sterkte {d["xb_vp60_sterkte_40"]:+.3f}. Let op: de groei op vaste plekken na 60 minuten is dan '
          f'ruis van de plaatsingsfout, |groei| {noise5:.2f} in vakken van 5 km en {noise15:.2f} in vakken van 15 km (in B is echte groei 0,29)')
    assert 4.0 <= d['xb_vp30_schuif_km_10'] <= 4.5 and 7.0 <= d['xb_vp60_schuif_km_10'] <= 9.0 and 7.0 <= d['xb_vp60_schuif_km_40'] <= 9.0
    assert gain > 0.03 and abs(d['xb_vp60_opp_40']) < 0.05 and abs(d['xb_vp60_sterkte_40']) < 0.05

    # B. groei op een vaste plek: de regen wordt sterker terwijl hij door de strook van kolom 300 tot 420 trekt
    beta = 0.015                                     # per kolom; de regen schuift 2 kolommen per stap, dus 0,36 in een uur
    rad_b = _Regen(t0, zone=beta)
    ctx_b = _ctx(rad_b, t0, pts)
    xb = features(ctx_b)
    col = np.broadcast_to(ctx_b.pc, (ctx_b.n_l, ctx_b.n_p))
    in_zone, before, after = (col >= 335) & (col <= 410), col <= 285, col >= 470
    g = {(n, w): _med(xb[n], s) for n in ('xb_groei15_p15', 'xb_groei60_p15') for w, s in (('in', in_zone), ('voor', before), ('na', after))}
    # P net voorbij de strook (kolom 455 en 470; na 60 minuten groei tot kolom 444): de route van 120 minuten (48 kolommen)
    # loopt door het einde van de strook, P zelf niet
    past_zone = (col >= 450) & (col <= 475)
    p_after = _med(xb['xb_groei60_p15'], past_zone)
    route_after = _med(xb['xb_groei60_route'][li120], past_zone[li120])
    min_after = _med(xb['xb_groei60_route_min'][li120], past_zone[li120])
    sterkte_zone = _med(xb['xb_vp60_sterkte_10'], (ctx_b.bc >= 335) & (ctx_b.bc <= 410))
    print(f'B. groei op een vaste plek (0,36 in een uur in de strook): groei na 15 min bij P in de strook {g["xb_groei15_p15", "in"]:+.3f}, '
          f'na 60 min {g["xb_groei60_p15", "in"]:+.3f}; ervoor {g["xb_groei60_p15", "voor"]:+.3f}, erna {g["xb_groei60_p15", "na"]:+.3f}. '
          f'P net voorbij de strook, 120 minuten vooruit: bij P {p_after:+.3f}, langs de route {route_after:+.3f} (minimum {min_after:+.3f}); '
          f'sterkte tegen verplaatst bij B in de strook {sterkte_zone:+.3f}')
    assert g['xb_groei60_p15', 'in'] > 0.2 and g['xb_groei15_p15', 'in'] > 0.05 and g['xb_groei60_p15', 'in'] > 2.5 * g['xb_groei15_p15', 'in']
    assert abs(g['xb_groei60_p15', 'voor']) < 0.03 and abs(g['xb_groei60_p15', 'na']) < 0.03 and abs(p_after) < 0.03
    assert route_after > 0.08 and min_after < route_after and sterkte_zone > 0.1

    # C. groei in de tijd, overal: 2 % per stap (0,24 in een uur, 0,72 in drie uur)
    rad_c = _Regen(t0, tempo=0.02)
    ctx_c = _ctx(rad_c, t0, pts)
    xc = features(ctx_c)
    rain_c = ctx_c.f['r_gem10'] >= 0.5
    c = {n: _med(xc[n], rain_c) for n in ('xb_groei15_p15', 'xb_groei60_p15', 'xb_vp60_opp_40', 'xb_vp60_sterkte_10', 'xb_vp60_samenhang_10',
                                          'xb_spoor_opp_m60', 'xb_spoor_max_m60', 'xb_groei_opp_m180')}
    ratio_c = _med(xc['xb_r_gem10_m180'] / ctx_c.f['r_gem10'], rain_c)
    print(f'C. overal 2 % groei per stap: groei bij P na 15 min {c["xb_groei15_p15"]:+.3f}, na 60 min {c["xb_groei60_p15"]:+.3f}; tegen '
          f'verplaatst oppervlak {c["xb_vp60_opp_40"]:+.3f}, sterkte {c["xb_vp60_sterkte_10"]:+.3f}, samenhang {c["xb_vp60_samenhang_10"]:.2f}; '
          f'de gevolgde bui: oppervlak {c["xb_spoor_opp_m60"]:+.3f}, hoogste sterkte {c["xb_spoor_max_m60"]:+.3f}; 180 minuten geleden '
          f'{ratio_c:.2f} van nu (verwacht {math.exp(-0.72):.2f}), oppervlak {c["xb_groei_opp_m180"]:+.3f}')
    assert c['xb_groei60_p15'] > 0.15 and c['xb_groei15_p15'] > 0.03 and c['xb_groei60_p15'] > 2.5 * c['xb_groei15_p15']
    assert c['xb_vp60_opp_40'] > 0 and c['xb_vp60_sterkte_10'] > 0.1 and c['xb_vp60_samenhang_10'] > 0.9
    assert c['xb_spoor_opp_m60'] > 0 and c['xb_spoor_max_m60'] > 0.1 and c['xb_groei_opp_m180'] > 0 and abs(ratio_c - math.exp(-0.72)) < 0.08

    # E. buien volgen: samensmelten, splitsen, gelijk blijven, nieuw (stilstaand, dus B = P)
    places = {'samengesmolten': (380, 316), 'gesplitst links': (250, 450), 'gesplitst rechts': (250, 482), 'gelijk': (480, 420), 'nieuw': (300, 200)}
    pts_e = (np.array([p[0] for p in places.values()]), np.array([p[1] for p in places.values()]))
    rad_e = _Samen(t0)
    xe = features(_ctx(rad_e, t0, pts_e, v=np.zeros((2, nk.NROWS, nk.NCOLS), F4)))
    print('E. buien volgen (spoor in minuten; deel samengesmolten en afgesplitst na 30 en 60 minuten; oppervlak tegen een half uur geleden):')
    got = {}
    for i, name in enumerate(places):
        got[name] = [float(xe[n][0, i]) for n in ('xb_spoor_min', 'xb_samensmelten_m30', 'xb_splitsen_m30', 'xb_samensmelten_m60',
                                                  'xb_splitsen_m60', 'xb_spoor_opp_m30')]
        print(f'   {name:18s} spoor {got[name][0]:3.0f}, samengesmolten {got[name][1]:.2f} en {got[name][3]:.2f}, afgesplitst '
              f'{got[name][2]:.2f} en {got[name][4]:.2f}, oppervlak {got[name][5]:+.2f}')
    close = lambda a, b: all(abs(p - q) < 0.02 for p, q in zip(a, b))  # noqa: E731
    assert close(got['samengesmolten'][:5], (180, 0.5, 0, 0.5, 0)) and got['samengesmolten'][5] > 0.3
    for side in ('gesplitst links', 'gesplitst rechts'):
        assert close(got[side][:5], (180, 0, 0.5, 0, 0.5)) and got[side][5] < -0.3
    assert close(got['gelijk'][:5], (180, 0, 0, 0, 0)) and abs(got['gelijk'][5]) < 0.01
    assert got['nieuw'][0] == 0 and all(math.isnan(a) for a in got['nieuw'][1:])
    print('zelftest geslaagd')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'zelftest':
        zelftest()
    else:
        print(__doc__)
