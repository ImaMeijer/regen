"""Extra kenmerken uit het toernooi, richting C (17 december 2026): buienlijnen en HARMONIE langs de route.

    python backend/tools/nowcast_extra_c.py zelftest

Aan te zetten met REGEN_EXTRA=nowcast_extra_c (zie EXTRA in nowcast_kenmerken.py). Alle kenmerken per plek P en
aantal minuten vooruit L; B is het bronpunt en v de beweging (zie nowcast_kern.py). Drie groepen:

1. Kernen en het hele regengebied bewegen anders (experiment 5, licht). Twee bewegingen bij B:
   - het gebied: v gemiddeld over 20 km. (Een eigen schatting met kruiscorrelatie van het natte deel binnen 10 km, of
     van de afgevlakte log-sterkte, tussen t-30 en t in vakken van 64 en 96 km, is geprobeerd en weer weggehaald: op
     ±1.400 vakken per variant (15 uitgiften van 4 juli 2021 en 15 januari 2023) voorspelde v het natte deel een half
     uur later beter, in 68 tot 75 % van de vakken.)
   - de kernen: de felle kernen (vanaf 5 mm/u, minstens 4 cellen) op t-15, t-10, t-5 en t, van beeld tot beeld
     gekoppeld (de dichtstbijzijnde kern bij de plek waar v hem brengt, over en weer de beste, oppervlak hoogstens
     twee keer zo groot of klein). De snelheid van een kern is de verplaatsing van zijn zwaartepunt over 10 of 15
     minuten; bij B telt het gemiddelde van de kernen binnen 30 km (gewogen met oppervlak, hoogstens 50 km2, en duur).
   Daaruit: hoe de kernen afwijken van het gebied, langs en dwars op de beweging; de richting van de bui als lijn (uit
   de momenten, als hij minstens twee keer zo lang als breed is) en de snelheid van gebied en kernen loodrecht op die
   lijn; waar de felle regen voor P vandaan komt als hij met de kernen meegaat; en wanneer voor- en achterkant van de
   regen P passeren onder de beweging van het gebied, met het verschil in eindtijd als de regen met de kernen meegaat.
2. HARMONIE langs de route (experiment 3, licht). Op vijf punten van B naar P (fractie s = 0, 1/4, 1/2, 3/4, 1) het
   veld op het tijdstip waarop de regen daar langskomt, t + s maal L, uit de run van har.run_time(t). Velden: de
   neerslag in het uur (afgevlakt over 10 km, zoals h_regen_10), de samenkomst van de wind op 10 m (afgevlakt over 10
   en 25 km), het dauwpuntstekort op 2 m en de korrelhagel in de kolom. Ter controle dezelfde getallen langs de route
   20 km naar links en 20 km naar rechts verschoven (het gemiddelde van beide kanten).
3. Twee HARMONIE-runs naast elkaar: de neerslag op het doeltijdstip in de nieuwste run van 00, 06, 12 of 18 UTC min
   die in de run van 6 uur eerder, bij P en binnen 30 km. Waarom zo en niet anders: zie de uitleg bij SYN hieronder.

Welke tijden elk kenmerk gebruikt staat bij NAMES. Niets gebruikt de uitkomst of een radarbeeld na t."""
from __future__ import annotations

import math
import os
import sys

import numpy as np
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))
import nowcast_kern as nk  # noqa: E402

F4 = np.float32
STEP = nk.STEP

# ---- 1. kernen en gebied
CORE_MMH = 5.0          # een kern: aaneengesloten vanaf 5 mm/u, minstens 4 cellen (zoals nowcast_kenmerken.CORE_MMH)
CORE_MATCH = 5.0        # een kern mag in 5 minuten zoveel cellen (km) afwijken van waar v hem brengt
CORE_KM = 30.0          # kernen binnen zoveel km van B tellen mee
AREA_CELLS = 21         # het gebied: v gemiddeld over 21 x 21 cellen (20 km)
LINE_ELONG, LINE_AREA, LINE_KM = 2.0, 20, 10.0   # een lijn: bui minstens 2 x zo lang als breed, 20 km2, B hoogstens 10 km ervan
LINE_AREA_MAX = 5000      # groter is een heel regengebied, geen buienlijn (controle van 17 december 2026: een gebied van 35.577 km2 telde als lijn)
PROFILE = 36            # voor- en achterkant: tot 36 stappen (3 uur) vooruit gekeken
CENSORED = 5.0 * (PROFILE + 1)          # 185 minuten: "niet binnen 3 uur"

# ---- 2. HARMONIE langs de route
ROUTE_S = (0.0, 0.25, 0.5, 0.75, 1.0)
SIDE_KM = 20.0
ROUTE_MIN = 3           # minstens zoveel van de vijf punten met een waarde

# ---- 3. twee runs
# De herberekening (trainingsjaren) heeft alleen runs om 00, 06, 12 en 18 UTC met uur 1 tot en met 11. Voor 2026 (p1)
# zijn er runs van elk uur met uur 2 tot en met 6, en de runs om 00, 06, 12 en 18 UTC met uur 1 tot en met 11
# (nowcast_harmonie.p1_runs). De enige vergelijking die in beide reeksen hetzelfde is: de nieuwste run van 00, 06, 12 of
# 18 UTC die er op t was (S0, 2,5 tot 8,5 uur oud) tegen de run 6 uur eerder (S1), elk met uur 1 tot en met 11. S1 dekt
# het doeltijdstip alleen als dat hoogstens 11 uur na S1 ligt, dus als t + L hoogstens 5 uur na S0 ligt: bij uitgiften
# 2,5 uur na S0 voor alle L, 3,5 uur na S0 tot L = 90, 4,5 uur na S0 tot L = 30, later niet (NaN). Dat is in beide reeksen
# gelijk. In de herberekening is S0 de run waar alle h_-kenmerken uit komen; in 2026 komen die uit de run van elk uur.
SYN = 21600
AVAILABLE = 9000        # zoals nowcast_kenmerken.AVAILABLE: een run is 2,5 uur na zijn tijd bruikbaar

ROUTE_FIELDS = ['regen_max', 'regen_gem', 'samenkomst10_max', 'samenkomst25_gem', 'tdtekort_min', 'tdtekort_gem', 'korrelhagel_max']
NAMES = {
    # 1. radar t-15, t-10, t-5 en t; v (uit t-15 .. t)
    'xc_kern_langs_kmu': 'beweging van de kernen binnen 30 km van B min die van het gebied (v over 20 km), langs die beweging (km/u; positief: kernen lopen voor het gebied uit)',
    'xc_kern_dwars_kmu': 'idem, dwars erop (positief: naar rechts van de bewegingsrichting)',
    'xc_lijn_hoek_gr': 'hoek tussen de lange as van de bui bij B en de beweging van het gebied (0: beweegt langs de lijn, 90: de lijn schuift recht vooruit)',
    'xc_lijn_gebied_kmu': 'snelheid van het gebied loodrecht op de lijn, naar de kant waar de lijn heen schuift',
    'xc_lijn_kern_kmu': 'snelheid van de kernen loodrecht op de lijn min die van het gebied (positief: kernen lopen voor de lijn uit)',
    'xc_kern_bron_max3': 'hoogste sterkte (mm/u) binnen 3 km van P min L maal de beweging van de kernen: waar de felle regen vandaan komt als hij met de kernen meegaat',
    'xc_voor_gebied_min': 'minuten tot de voorkant van de regen P bereikt als de regen met het gebied rechtdoor schuift (0: nu nat; 185: niet binnen 3 uur)',
    'xc_achter_gebied_min': 'minuten tot de achterkant P passeert, idem (185: later dan 3 uur)',
    'xc_achter_verschil_min': 'achterkant als de regen met de kernen meegaat min die met het gebied (negatief: de kernen zijn eerder voorbij dan het gebied)',
    # 2. run har.run_time(t), op t + s L
    **{f'xc_route_{k}': f'HARMONIE langs de route B -> P, {k}' for k in ROUTE_FIELDS},
    **{f'xc_zij_{k}': f'HARMONIE langs de route 20 km links en rechts ervan, {k} (controle)' for k in ROUTE_FIELDS},
    # 3. runs S0 en S1, op t + L
    'xc_hrun_d_regen': 'neerslag in het uur van het doeltijdstip op P: run S0 min run S1 (mm)',
    'xc_hrun_d_regen_30': 'idem, gemiddeld binnen 30 km',
    'xc_hrun_d_nat_30': 'idem, het natte deel (vanaf 0,1 mm) binnen 30 km',
}

_KK = None


def _kk():
    """nowcast_kenmerken, pas als het nodig is (die module laadt deze via REGEN_EXTRA)."""
    global _KK
    if _KK is None:
        import nowcast_kenmerken
        _KK = nowcast_kenmerken
    return _KK


def _nan(ctx) -> np.ndarray:
    return np.full((ctx.n_l, ctx.n_p), np.nan, F4)


# ---------------------------------------------------------------- 1. kernen en het regengebied
def _cores(img: np.ndarray):
    """(zwaartepunten (n, 2) als (rij, kolom), oppervlak (n,)) van de kernen in een beeld, gewogen met de sterkte."""
    z = np.where(np.isfinite(img), img, 0).astype(F4)
    lab, n = ndimage.label(z >= CORE_MMH, structure=np.ones((3, 3), int))
    if not n:
        return np.zeros((0, 2)), np.zeros(0)
    m = lab > 0
    lb, w = lab[m], z[m].astype(np.float64)
    rr, cc = np.nonzero(m)
    area = np.bincount(lb, minlength=n + 1)[1:].astype(np.float64)
    sw = np.bincount(lb, weights=w, minlength=n + 1)[1:]
    cen = np.stack([np.bincount(lb, weights=w * rr, minlength=n + 1)[1:] / sw, np.bincount(lb, weights=w * cc, minlength=n + 1)[1:] / sw], 1)
    keep = area >= 4
    return cen[keep], area[keep]


def _link(old, new, v: np.ndarray) -> np.ndarray:
    """Voor elke kern in het nieuwe beeld de index van dezelfde kern in het beeld 5 minuten eerder, of -1."""
    (oc, oa), (nc, na_) = old, new
    if not len(oc) or not len(nc):
        return np.full(len(nc), -1)
    ri = np.clip(np.rint(oc[:, 0]).astype(int), 0, nk.NROWS - 1)
    ci = np.clip(np.rint(oc[:, 1]).astype(int), 0, nk.NCOLS - 1)
    pred = oc + np.stack([v[1, ri, ci], v[0, ri, ci]], 1)                  # waar v de oude kern heen brengt
    d = np.hypot(nc[:, None, 0] - pred[None, :, 0], nc[:, None, 1] - pred[None, :, 1])   # (nieuw, oud)
    j = d.argmin(1)
    back = d.argmin(0)
    k = np.arange(len(nc))
    ratio = na_ / oa[j]
    ok = (d[k, j] <= CORE_MATCH) & (back[j] == k) & (ratio >= 0.5) & (ratio <= 2.0)
    return np.where(ok, j, -1)


def core_tracks(frames: list[np.ndarray], v: np.ndarray):
    """De kernen in het laatste beeld met hun snelheid (cellen per stap, (oost, zuid)), alleen als ze minstens 2 stappen
    (10 minuten) terug te volgen zijn. frames: beelden om de 5 minuten, oudste eerst. Geeft (plek (n, 2) als (rij, kolom),
    snelheid (n, 2), gewicht (n,))."""
    cs = [_cores(f) for f in frames]
    links = [_link(cs[i], cs[i + 1], v) for i in range(len(frames) - 1)]
    pos = cs[-1][0]
    idx = np.arange(len(pos))
    start, steps = pos.copy(), np.zeros(len(pos), int)
    for i in range(len(frames) - 2, -1, -1):
        nxt = np.where(idx >= 0, links[i][np.maximum(idx, 0)] if len(links[i]) else -1, -1)
        alive = nxt >= 0
        start[alive] = cs[i][0][nxt[alive]]
        steps[alive] += 1
        idx = nxt
    ok = steps >= 2
    vel = (pos[ok] - start[ok]) / steps[ok, None]
    return pos[ok], vel[:, ::-1].copy(), np.minimum(cs[-1][1][ok], 50.0) * steps[ok]


def line_axes(img: np.ndarray):
    """Per cel de lange as (oost, zuid) van de bui (vanaf 0,5 mm/u, minstens 4 cellen) waar hij in of het dichtst bij
    ligt, als die bui een lijn is, en de afstand tot die bui (km). Geeft (as_oost, as_zuid, afstand), NaN zonder lijn."""
    z = np.where(np.isfinite(img), img, 0).astype(F4)
    lab, n = ndimage.label(z >= 0.5, structure=np.ones((3, 3), int))
    if n:
        size = np.bincount(lab.ravel(), minlength=n + 1)
        keep = size >= 4
        keep[0] = False
        lab, n = ndimage.label(keep[lab], structure=np.ones((3, 3), int))
    nan = np.full(img.shape, np.nan, F4)
    if not n:
        return nan, nan, nan
    m = lab > 0
    lb = lab[m]
    rr, cc = np.nonzero(m)
    a = np.bincount(lb, minlength=n + 1).astype(np.float64)
    a1 = np.maximum(a, 1)
    m_r, m_c = np.bincount(lb, weights=rr, minlength=n + 1) / a1, np.bincount(lb, weights=cc, minlength=n + 1) / a1
    v_r = np.bincount(lb, weights=rr * rr.astype(np.float64), minlength=n + 1) / a1 - m_r ** 2 + 1 / 12
    v_c = np.bincount(lb, weights=cc * cc.astype(np.float64), minlength=n + 1) / a1 - m_c ** 2 + 1 / 12
    cov = np.bincount(lb, weights=rr * cc.astype(np.float64), minlength=n + 1) / a1 - m_r * m_c
    half, det = (v_r + v_c) / 2, np.sqrt(np.maximum(((v_r - v_c) / 2) ** 2 + cov ** 2, 0))
    elong = np.sqrt((half + det) / np.maximum(half - det, 1 / 12))
    theta = 0.5 * np.arctan2(2 * cov, v_c - v_r)                    # hoek van de lange as vanaf het oosten, naar het zuiden
    line = (elong >= LINE_ELONG) & (a >= LINE_AREA) & (a <= LINE_AREA_MAX)
    line[0] = False
    ax_e = np.where(line, np.cos(theta), np.nan).astype(F4)
    ax_s = np.where(line, np.sin(theta), np.nan).astype(F4)
    dist, (ir, ic) = ndimage.distance_transform_edt(~m, return_indices=True)
    near = lab[ir, ic]
    return ax_e[near], ax_s[near], dist.astype(F4)


def _profile_times(wet: np.ndarray, pr, pc, u_e, u_s):
    """Voor- en achterkant van de regen op P als de regen van nu met (u_e, u_s) cellen per stap rechtdoor schuift: de
    regen op P na tau stappen is die van nu op P - u tau. wet: (rij, kolom) bool. Geeft (voor, achter) in minuten;
    voor = 185 en achter = NaN als er binnen 3 uur geen regen komt, achter = 185 als het na 3 uur nog regent, NaN als
    het pad buiten het beeld komt voordat het antwoord bekend is."""
    tau = np.arange(PROFILE + 1, dtype=F4)
    r = pr[..., None] - u_s[..., None] * tau
    c = pc[..., None] - u_e[..., None] * tau
    ok = np.isfinite(r) & np.isfinite(c)
    ri, ci = np.rint(np.where(ok, r, -1)).astype(int), np.rint(np.where(ok, c, -1)).astype(int)
    ok &= (ri >= 0) & (ri < nk.NROWS) & (ci >= 0) & (ci < nk.NCOLS)
    prof = np.where(ok, wet[np.clip(ri, 0, nk.NROWS - 1), np.clip(ci, 0, nk.NCOLS - 1)], False)
    n = PROFILE + 1
    big = n + 5
    k = np.arange(n)
    first_wet = np.where(prof.any(-1), np.argmax(prof, -1), big)
    first_bad = np.where((~ok).any(-1), np.argmax(~ok, -1), big)
    dry2 = ~prof[..., :-1] & ~prof[..., 1:] & ok[..., :-1] & ok[..., 1:]           # twee stappen droog: de regen is voorbij
    after = dry2 & (k[:-1] > first_wet[..., None])
    first_dry = np.where(after.any(-1), np.argmax(after, -1), big)
    front = np.where(first_wet < first_bad, 5.0 * first_wet, np.where(first_bad == big, CENSORED, np.nan))
    back = np.where(first_wet >= big, np.nan,
                    np.where(first_dry < big, np.where(first_dry < first_bad, 5.0 * first_dry, np.nan),
                             np.where(first_bad == big, CENSORED, np.nan)))
    back = np.where(first_wet < first_bad, back, np.nan)
    return front.astype(F4), back.astype(F4)


def lines(ctx) -> dict[str, np.ndarray]:
    out = {}
    br, bc, sample = ctx.br, ctx.bc, ctx.sample
    # het gebied: v gemiddeld over 20 km (21 x 21 cellen), bij B
    vg = np.stack([sample(ndimage.uniform_filter(ctx.v[k], AREA_CELLS, mode='nearest'), br, bc) for k in (0, 1)]).astype(np.float64)
    # de kernen binnen 30 km van B
    frames = [ctx.rad.mmh(ctx.t - k * STEP) for k in (3, 2, 1)] + [ctx.now]
    pos, cvel, cw = core_tracks(frames, ctx.v)
    core = np.full_like(vg, np.nan)
    ok = np.isfinite(br) & np.isfinite(bc)
    if len(pos) and ok.any():
        d2 = (br[ok][:, None] - pos[None, :, 0]) ** 2 + (bc[ok][:, None] - pos[None, :, 1]) ** 2
        w = np.where(d2 <= CORE_KM ** 2, 1.0, 0.0) * cw[None, :]
        tot = w.sum(1)
        core[:, ok] = np.where(tot[:, None] > 0, (w @ cvel) / np.maximum(tot, 1e-12)[:, None], np.nan).T
    # langs en dwars op de beweging van het gebied (rechts van de bewegingsrichting is (-zuid, oost) in (oost, zuid))
    speed = np.hypot(vg[0], vg[1])
    e = np.where(speed > 0.05, vg / np.maximum(speed, 1e-9), np.nan)
    nrm = np.stack([-e[1], e[0]])
    d_core = core - vg
    out['xc_kern_langs_kmu'] = (d_core * e).sum(0) * 12
    out['xc_kern_dwars_kmu'] = (d_core * nrm).sum(0) * 12
    # de lijn
    ax_e, ax_s, dist = line_axes(ctx.now)
    le, ls, ld = sample(ax_e, br, bc), sample(ax_s, br, bc), sample(dist, br, bc)
    has = np.isfinite(le) & (ld <= LINE_KM)
    le, ls = np.where(has, le, np.nan), np.where(has, ls, np.nan)
    out['xc_lijn_hoek_gr'] = np.degrees(np.arccos(np.clip(np.abs(le * e[0] + ls * e[1]), 0, 1)))
    ln = np.stack([-ls, le])                                         # loodrecht op de lijn,
    sgn = np.sign((ln * vg).sum(0))                                  # naar de kant waar de lijn heen schuift
    ln = ln * np.where(sgn == 0, 1.0, sgn)
    out['xc_lijn_gebied_kmu'] = (vg * ln).sum(0) * 12
    out['xc_lijn_kern_kmu'] = (d_core * ln).sum(0) * 12
    # waar de felle regen voor P vandaan komt als hij met de kernen meegaat, en voor- en achterkant op P
    steps = np.array(ctx.STEPS, np.float64)[:, None]
    pr = np.broadcast_to(ctx.pr, br.shape).astype(np.float64)
    pc = np.broadcast_to(ctx.pc, br.shape).astype(np.float64)
    out['xc_kern_bron_max3'] = sample(ctx.maps['max3'], pr - core[1] * steps, pc - core[0] * steps)
    wet = np.nan_to_num(ctx.maps['nat3']) >= 0.5
    front_g, back_g = _profile_times(wet, pr, pc, vg[0], vg[1])
    _, back_k = _profile_times(wet, pr, pc, core[0], core[1])
    out['xc_voor_gebied_min'] = front_g
    out['xc_achter_gebied_min'] = back_g
    out['xc_achter_verschil_min'] = back_k - back_g
    return {k: np.asarray(a, F4) for k, a in out.items()}


# ---------------------------------------------------------------- 2. HARMONIE langs de route
def _har_points(har, field: np.ndarray, r: np.ndarray, c: np.ndarray) -> np.ndarray:
    """Een HARMONIE-veld op radarposities (kommagetallen, elke vorm); buiten beeld of uitsnede NaN."""
    ok = np.isfinite(r) & np.isfinite(c)
    ri, ci = np.rint(np.where(ok, r, -1)).astype(int), np.rint(np.where(ok, c, -1)).astype(int)
    ok &= (ri >= 0) & (ri < nk.NROWS) & (ci >= 0) & (ci < nk.NCOLS)
    out = np.full(r.shape, np.nan, F4)
    out[ok] = har.at(ri[ok], ci[ok], field)
    return out


def route(ctx) -> dict[str, np.ndarray]:
    kk = _kk()
    out = {f'xc_{w}_{k}': _nan(ctx) for w in ('route', 'zij') for k in ROUTE_FIELDS}
    har = ctx.har
    run_t = har.run_time(ctx.t)
    loaded = har.load(run_t)
    if loaded is None or har.geo is None:
        return out
    meta, d = loaded
    g = har.geo
    cache: dict = {}
    h0 = (ctx.t - run_t) / 3600.0

    def inst(H: int):
        """De momentvelden op heel uur H (lineair, dus tussen twee uren gewoon lineair te mengen)."""
        key = ('inst', H)
        if key not in cache:
            u, vv = kk.hour_fields(meta, d, cache, 'nu', 'wind_u_10m', H), kk.hour_fields(meta, d, cache, 'nu', 'wind_v_10m', H)
            t2, td = kk.hour_fields(meta, d, cache, 'nu', 'temperatuur_2m', H), kk.hour_fields(meta, d, cache, 'nu', 'dauwpunt_2m', H)
            gr = kk.hour_fields(meta, d, cache, 'nu', 'korrelhagel_kolom', H)
            fields = {}
            if u is not None and vv is not None:     # samenkomst per uur (1/u), zoals h_samenkomst_10
                conv = (-(np.gradient(u, g['dx'], axis=1) + np.gradient(vv, g['dy'], axis=0)) * 3600).astype(F4)
                fields['samenkomst10'] = ndimage.uniform_filter(conv, 11, mode='nearest')
                fields['samenkomst25'] = ndimage.uniform_filter(conv, 25, mode='nearest')
            if t2 is not None and td is not None:
                fields['tdtekort'] = (t2 - td).astype(F4)
            if gr is not None:
                fields['korrelhagel'] = gr
            cache[key] = fields
        return cache[key]

    def rain(H: int):
        key = ('regen', H)
        if key not in cache:
            r = kk.hour_fields(meta, d, cache, 'som', 'neerslag_som', H)
            cache[key] = None if r is None else ndimage.uniform_filter(r, 11, mode='nearest')
        return cache[key]

    # de punten: X(s) = B + s (P - B) op t + s L, en dezelfde punten 20 km links en rechts
    S = np.array(ROUTE_S)[:, None, None]
    br, bc = ctx.br.astype(np.float64), ctx.bc.astype(np.float64)
    pr = np.broadcast_to(ctx.pr, br.shape).astype(np.float64)
    pc = np.broadcast_to(ctx.pc, br.shape).astype(np.float64)
    xr, xc = br[None] + S * (pr - br)[None], bc[None] + S * (pc - bc)[None]
    hh = np.broadcast_to(h0 + S * np.array(ctx.LEADS, np.float64)[None, :, None] / 60.0, xr.shape)
    dr, dc = pr - br, pc - bc
    length = np.hypot(dr, dc)
    vr, vc = ctx.v[1][ctx.pr, ctx.pc], ctx.v[0][ctx.pr, ctx.pc]       # v op P, (zuid, oost)
    vlen = np.hypot(vr, vc)
    fr = np.where(length >= 2, dr / np.maximum(length, 1e-9), np.where(vlen > 0.05, vr / np.maximum(vlen, 1e-9), 0.0))
    fc = np.where(length >= 2, dc / np.maximum(length, 1e-9), np.where(vlen > 0.05, vc / np.maximum(vlen, 1e-9), 1.0))
    side_r, side_c = fc * SIDE_KM, -fr * SIDE_KM                    # loodrecht op de route
    routes = {'route': (xr, xc), 'rechts': (xr + side_r, xc + side_c), 'links': (xr - side_r, xc - side_c)}   # namen omgedraaid na de controle; alleen het gemiddelde telt

    lo = np.floor(hh).astype(int)
    hi = np.ceil(hh).astype(int)
    wgt = hh - lo
    hc = np.maximum(hi, 1)
    vals = {w: {k: np.full(xr.shape, np.nan, F4) for k in ('regen', 'samenkomst10', 'samenkomst25', 'tdtekort', 'korrelhagel')} for w in routes}
    for H in np.unique(hc):
        f = rain(int(H))
        if f is None:
            continue
        sel = hc == H
        for w, (rr, cc) in routes.items():
            vals[w]['regen'][sel] = _har_points(har, f, rr[sel], cc[sel])
    for H in np.unique(lo):
        sel = lo == H
        a, b_ = inst(int(H)), inst(int(H) + 1)
        for name in ('samenkomst10', 'samenkomst25', 'tdtekort', 'korrelhagel'):
            if name not in a:
                continue
            for w, (rr, cc) in routes.items():
                va = _har_points(har, a[name], rr[sel], cc[sel])
                exact = wgt[sel] == 0
                if name in b_:
                    vb_ = _har_points(har, b_[name], rr[sel], cc[sel])
                    vals[w][name][sel] = np.where(exact, va, (1 - wgt[sel]) * va + wgt[sel] * vb_)
                else:
                    vals[w][name][sel] = np.where(exact, va, np.nan)

    def stats(x: dict) -> dict:
        def red(fn, arr):
            n = np.isfinite(arr).sum(0)
            with np.errstate(all='ignore'), __import__('warnings').catch_warnings():
                __import__('warnings').simplefilter('ignore')
                r = fn(arr, axis=0)
            return np.where(n >= ROUTE_MIN, r, np.nan).astype(F4)
        return {'regen_max': red(np.nanmax, x['regen']), 'regen_gem': red(np.nanmean, x['regen']),
                'samenkomst10_max': red(np.nanmax, x['samenkomst10']), 'samenkomst25_gem': red(np.nanmean, x['samenkomst25']),
                'tdtekort_min': red(np.nanmin, x['tdtekort']), 'tdtekort_gem': red(np.nanmean, x['tdtekort']),
                'korrelhagel_max': red(np.nanmax, x['korrelhagel'])}
    on, left, right = stats(vals['route']), stats(vals['links']), stats(vals['rechts'])
    for k in ROUTE_FIELDS:
        out[f'xc_route_{k}'] = on[k]
        both = np.stack([left[k], right[k]])
        with np.errstate(all='ignore'), __import__('warnings').catch_warnings():
            __import__('warnings').simplefilter('ignore')
            out[f'xc_zij_{k}'] = np.nanmean(both, 0).astype(F4)
    return out


# ---------------------------------------------------------------- 3. twee runs naast elkaar
_RUNS: dict = {}


def _rain_hour(har, run_t: int, hour: int):
    """(neerslag in het uur dat op `hour` eindigt, gemiddelde binnen 30 km, natte deel binnen 30 km) uit run run_t, of
    None. Bewaard per run, zodat de runs van 00, 06, 12 en 18 UTC maar één keer gelezen worden."""
    key = (har.series, run_t, hour)
    if key not in _RUNS:
        loaded = har.load(run_t)
        res = None
        if loaded is not None:
            r = _kk().hour_fields(loaded[0], loaded[1], {}, 'som', 'neerslag_som', hour)
            if r is not None:
                res = (r, ndimage.uniform_filter(r, 31, mode='nearest'), ndimage.uniform_filter((r >= nk.WET).astype(F4), 31, mode='nearest'))
        _RUNS[key] = res
    return _RUNS[key]


def synoptic_runs(t: int) -> tuple[int, int]:
    """(S0, S1): de nieuwste run van 00, 06, 12 of 18 UTC die er op t was, en die van 6 uur eerder."""
    s0 = ((t - AVAILABLE) // SYN) * SYN
    return s0, s0 - SYN


def runs(ctx) -> dict[str, np.ndarray]:
    out = {n: _nan(ctx) for n in ('xc_hrun_d_regen', 'xc_hrun_d_regen_30', 'xc_hrun_d_nat_30')}
    har = ctx.har
    s0, s1 = synoptic_runs(ctx.t)
    for key in [k for k in _RUNS if k[0] != har.series or k[1] not in (s0, s1)]:
        del _RUNS[key]
    for li, lead in enumerate(ctx.LEADS):
        hc0 = int(math.ceil((ctx.t + lead * 60 - s0) / 3600.0))
        hc1 = hc0 + SYN // 3600
        if hc1 > 11:            # S1 heeft hoogstens uur 11, in beide reeksen
            continue
        a, b = _rain_hour(har, s0, hc0), _rain_hour(har, s1, hc1)
        if a is None or b is None or har.geo is None:
            continue
        P = lambda f: har.at(ctx.pr, ctx.pc, f)  # noqa: E731
        out['xc_hrun_d_regen'][li] = P(a[0]) - P(b[0])
        out['xc_hrun_d_regen_30'][li] = P(a[1]) - P(b[1])
        out['xc_hrun_d_nat_30'][li] = P(a[2]) - P(b[2])
    return out


def features(ctx) -> dict[str, np.ndarray]:
    out = {}
    out.update(lines(ctx))
    out.update(route(ctx))       # eerst de route: die gebruikt de run die harmonie_features al las
    # De twee runs (xc_hrun_*) doen niet mee: in de herberekening komen h_regen en run S0 uit dezelfde run, zodat het model
    # S1 kan terugrekenen; in 2026 niet (controle van 17 december 2026). runs() blijft staan voor de zelftest.
    return {n: out[n] for n in NAMES if not n.startswith('xc_hrun')}


# ---------------------------------------------------------------- proeven
def make_ctx(t: int, rad, har, points=None, prev_v=None, n_near: int = 40, n_dry: int = 10, eth=None, st=None):
    """Dezelfde ctx als het aansluitpunt in nowcast_kenmerken.issue_rows maakt (voor de zelftest en losse proeven, zonder
    REGEN_EXTRA). Geeft (ctx, uitkomst y) of None."""
    import types
    kk = _kk()
    res = kk.issue_rows(t, rad, har, prev_v, n_near, n_dry, points=points, eth=eth, st=st)
    if res is None:
        return None
    f, cols, v, extra = res
    now, past = extra['now'], extra['past']
    pr, pc = cols['rij'][0].astype(int), cols['kolom'][0].astype(int)
    ctx = types.SimpleNamespace(t=t, rad=rad, har=har, eth=eth, st=st, pr=pr, pc=pc, br=extra['br'], bc=extra['bc'], disp=extra['disp'],
                                v=v, prev_v=prev_v, now=now, past=past, maps=kk.stat_maps(now), maps_b={k: kk.stat_maps(past[k]) for k in kk.BACK},
                                obj=kk.object_maps(now, True)[0], obj_b={k: kk.object_maps(past[k], False)[0] for k in kk.BACK},
                                core=kk.object_maps(now, True, kk.CORE_MMH)[0], core_b={k: kk.object_maps(past[k], False, kk.CORE_MMH)[0] for k in kk.BACK},
                                LEADS=kk.LEADS, STEPS=kk.STEPS, BACK=kk.BACK, n_l=len(kk.LEADS), n_p=len(pr), sample=kk.sample, f=f)
    return ctx, cols


class _Line:
    """Verzonnen buienlijnen voor de zelftest: drie banden lichte regen (1,5 mm/u) van 25 km breed en 61 km lang
    (noord-zuid), die met `band` cellen per stap naar het oosten schuiven, met kleine felle kernen (10 mm/u) in vijf banen die
    met `cores` cellen per stap oostwaarts door de band lopen: ze ontstaan aan de westkant en verdwijnen aan de oostkant.
    Met band == cores bewegen de kernen gewoon mee."""
    LINES = ((200, 250), (400, 330), (600, 230))         # midden van elke band (rij, kolom) op t0

    def __init__(self, t0: int, band: float, cores: float):
        self.t0, self.band, self.cores = t0, band, cores
        self.yy, self.xx = np.mgrid[0:nk.NROWS, 0:nk.NCOLS].astype(F4)

    def usable(self, t):
        return True

    def centre(self, t: int, k: int) -> tuple[float, float]:
        r0, c0 = self.LINES[k]
        return r0, c0 + self.band * (t - self.t0) / STEP

    def mmh(self, t):
        n = (t - self.t0) / STEP
        a = np.zeros((nk.NROWS, nk.NCOLS), F4)
        rel = self.cores - self.band
        for k in range(len(self.LINES)):
            r0, cx = self.centre(t, k)
            inside = (np.abs(self.xx - cx) <= 12) & (np.abs(self.yy - r0) <= 30)
            a[inside] = 1.5
            for lane in range(5):
                rk = r0 + (lane - 2) * 12
                if rel <= 0:
                    xs = [cx - 6, cx + 6]
                else:                       # een kern leeft van 8 km achter het midden tot 8 km ervoor
                    life = 16.0 / rel
                    period = life                   # een nieuwe kern zodra de vorige verdwijnt: 16 km uit elkaar
                    phase = (lane * 0.37 % 1.0) * period
                    j = np.arange(math.floor((n - life - phase) / period), math.floor((n - phase) / period) + 1)
                    born = phase + j * period
                    age = n - born
                    xs = [cx - 8 + rel * g for g in age if 0 <= g <= life]
                for x in xs:
                    a += np.where(inside, 10.0 * np.exp(-((self.yy - rk) ** 2 + (self.xx - x) ** 2) / (2 * 1.5 ** 2)), 0).astype(F4)
        return a


def _synthetic_ctx(src, har, t: int, points, v_east: float, v_south: float = 0.0):
    """Een ctx zoals in nowcast_kenmerken, maar met een vaste beweging v in plaats van die uit pysteps, zodat bekend
    is wat elk kenmerk moet zijn."""
    import types
    kk = _kk()
    now = src.mmh(t)
    past = {k: src.mmh(t - k * STEP) for k in kk.BACK}
    v = np.zeros((2, nk.NROWS, nk.NCOLS), F4)
    v[0], v[1] = v_east, v_south
    disp = nk.displacements(v, kk.STEPS)
    pr, pc = np.asarray(points[0]), np.asarray(points[1])
    br = np.stack([pr + disp[n][1, pr, pc] for n in kk.STEPS]).astype(F4)
    bc = np.stack([pc + disp[n][0, pr, pc] for n in kk.STEPS]).astype(F4)
    return types.SimpleNamespace(t=t, rad=src, har=har, eth=None, st=None, pr=pr, pc=pc, br=br, bc=bc, disp=disp, v=v, prev_v=None,
                                 now=now, past=past, maps=kk.stat_maps(now), maps_b={k: kk.stat_maps(past[k]) for k in kk.BACK},
                                 LEADS=kk.LEADS, STEPS=kk.STEPS, BACK=kk.BACK, n_l=len(kk.LEADS), n_p=len(pr), sample=kk.sample, f={})


def _fake_harmonie(series: str, runs_: dict):
    """Een Harmonie met verzonnen runs: runs_ = {run_t: (uren, {veld: functie(uur, j, i) -> waarde})}; alles op het
    rooster van de echte uitsnede. Sommen (neerslag_som) worden opgeteld uit de waarde per uur."""
    kk = _kk()
    crop = {'lat0': 49.396, 'lon0': 1.131, 'dlat': 0.018, 'dlon': 0.029}
    nj, ni = 307, 288
    jj, ii = np.mgrid[0:nj, 0:ni].astype(np.float64)

    class Fake(kk.Harmonie):
        def load(self, run_t):
            if run_t not in runs_:
                return None
            if run_t not in self.cache:
                hours, fields = runs_[run_t]
                d = {'land': np.ones((nj, ni), F4), 'hoogte': np.zeros((nj, ni), F4)}
                for name, fn in fields.items():
                    a = np.stack([np.broadcast_to(fn(h, jj, ii), (nj, ni)) for h in hours]).astype(F4)
                    if name == 'neerslag_som':      # per uur opgegeven: optellen vanaf uur 1 (zoals een som vanaf de start)
                        first = fn(hours[0] - 1, jj, ii) * (hours[0] - 1) if hours[0] > 1 else 0
                        a = np.cumsum(a, 0) + first
                    d[name] = a.astype(F4)
                self.cache[run_t] = ({'uitsnede': crop, 'uren': list(hours)}, d)
                if self.geo is None:
                    self._geo(*self.cache[run_t])
            return self.cache[run_t]
    return Fake(series)


def zelftest() -> None:
    """Op verzonnen regen en verzonnen HARMONIE: betekent elk kenmerk wat de naam zegt?"""
    kk = _kk()
    t0 = 1_625_400_000                       # 4 juli 2021 12:00 UTC, een run van de herberekening
    t = t0 + AVAILABLE                       # 14:30: de run van 12 UTC is net 2,5 uur oud
    li60 = kk.LEADS.index(60)

    # ---- 1. kernen en gebied
    def points(src):
        rr, cc = [], []
        for k in range(len(src.LINES)):
            r0, cx = src.centre(t, k)
            for dr in (-20, -10, 0, 10, 20):
                for dc in range(-10, 61, 5):
                    rr.append(int(r0 + dr))
                    cc.append(int(round(cx + dc)))
        return np.array(rr), np.array(cc)
    har0 = _fake_harmonie('herberekening', {})
    for band, cores, v_e, label in ((2.0, 2.0, 2.0, 'band en kernen samen 24 km/u oost, v ook'),
                                    (1.0, 3.0, 1.0, 'band en v 12 km/u oost, kernen 36 km/u die aan de westkant ontstaan')):
        src = _Line(t0, band, cores)
        pts = points(src)
        ctx = _synthetic_ctx(src, har0, t, pts, v_e)
        out = lines(ctx)
        cx = np.array([src.centre(t, k)[1] for k in range(3)])
        r0 = np.array([src.LINES[k][0] for k in range(3)])
        k_of = np.argmin(np.abs(pts[0][:, None] - r0[None]), 1)
        rel_p = pts[1] - cx[k_of]                                    # plek ten opzichte van het midden van zijn band
        rel_b = ctx.bc - cx[k_of][None]
        in_b = (np.abs(rel_b) <= 10) & (np.abs(ctx.br - r0[k_of][None]) <= 20)
        got = {n: float(np.nanmedian(out[n][in_b])) for n in ('xc_kern_langs_kmu', 'xc_kern_dwars_kmu', 'xc_lijn_hoek_gr', 'xc_lijn_gebied_kmu', 'xc_lijn_kern_kmu')}
        known = {n: float(np.isfinite(out[n][in_b]).mean()) for n in ('xc_kern_langs_kmu', 'xc_lijn_hoek_gr')}
        spread = float(np.nanpercentile(np.abs(out['xc_kern_langs_kmu'][in_b] - got['xc_kern_langs_kmu']), 90))
        print(f'{label}: bij B in een band (mediaan): kernen min gebied {got["xc_kern_langs_kmu"]:+.1f} km/u langs (90 % binnen {spread:.1f}), '
              f'{got["xc_kern_dwars_kmu"]:+.1f} dwars; lijn {got["xc_lijn_hoek_gr"]:.0f} graden, gebied {got["xc_lijn_gebied_kmu"]:.1f} en kernen min gebied '
              f'{got["xc_lijn_kern_kmu"]:+.1f} km/u loodrecht op de lijn (bekend: kernen {100 * known["xc_kern_langs_kmu"]:.0f} %, lijn {100 * known["xc_lijn_hoek_gr"]:.0f} %)')
        want_core = (cores - v_e) * 12
        assert abs(got['xc_kern_langs_kmu'] - want_core) < 3 and abs(got['xc_kern_dwars_kmu']) < 3 and spread < 5, got
        assert got['xc_lijn_hoek_gr'] > 80 and abs(got['xc_lijn_gebied_kmu'] - v_e * 12) < 1 and abs(got['xc_lijn_kern_kmu'] - want_core) < 3, got
        assert min(known.values()) > 0.9, known
        # voor- en achterkant op plekken in de band, nu: de eerste droge stap is waar P - u tau 13 cellen achter het midden ligt
        inside = (np.abs(rel_p) <= 10) & (np.abs(pts[0] - r0[k_of]) <= 20)
        exp_g = 5 * np.ceil((rel_p[inside] + 13) / v_e)
        exp_k = 5 * np.ceil((rel_p[inside] + 13) / cores)
        err_g = np.abs(out['xc_achter_gebied_min'][0][inside] - exp_g)
        err_d = np.abs(out['xc_achter_verschil_min'][0][inside] - (exp_k - exp_g))
        print(f'   achterkant voorbij P met het gebied: verwacht {np.median(exp_g):.0f} min (mediaan), afwijking hoogstens {np.nanmax(err_g):.0f} min; '
              f'met de kernen min met het gebied: verwacht {np.median(exp_k - exp_g):.0f} min, afwijking hoogstens {np.nanmax(err_d):.0f} min; '
              f'voorkant {np.nanmax(out["xc_voor_gebied_min"][0][inside]):.0f} min (nu al nat)')
        assert np.nanmax(err_g) <= 0.5 and np.nanmax(err_d) <= 10 and np.nanmax(out['xc_voor_gebied_min'][0][inside]) == 0
        # waar de felle regen vandaan komt, over een uur: plekken zo ver oostelijk dat de kernen er dan zijn (4 km in de band)
        east = (np.abs(rel_p - (12 * cores + 4)) <= 2) & (np.abs(pts[0] - r0[k_of]) <= 20)
        alt, vb = out['xc_kern_bron_max3'][li60][east], ctx.sample(ctx.maps['max3'], ctx.br, ctx.bc)[li60][east]
        print(f'   plekken {12 * cores + 4:.0f} km ten oosten van de band, over een uur: hoogste sterkte binnen 3 km van het bronpunt van v {np.mean(vb):.1f} mm/u, '
              f'als de regen met de kernen meegaat {np.mean(alt):.1f} mm/u')
        if cores == v_e:
            assert np.max(np.abs(alt - vb)) <= 0.5 and np.min(alt) >= 1.5
        else:
            assert np.max(vb) == 0 and np.min(alt) >= 1.5
    # dezelfde band met de beweging uit pysteps (zoals in het echt): alleen ter informatie
    src = _Line(t0, 1.0, 3.0)
    res = make_ctx(t, src, har0, points=points(src))
    if res is not None:
        ctx = res[0]
        wet = np.nan_to_num(ctx.now) >= 0.5
        out = lines(ctx)
        print(f'   (ter informatie: pysteps geeft bij deze band {np.median(ctx.v[0][wet]) * 12:.0f} km/u oost, tussen de band (12) en de kernen (36); '
              f'kernen min gebied dan {np.nanmedian(out["xc_kern_langs_kmu"]):+.0f} km/u)')

    # ---- 2. HARMONIE langs de route: een vaste beweging van 36 km/u naar het oosten, de run 2,5 uur oud
    run = t0
    src = _Line(t0, 3.0, 3.0)
    P = (np.array([400, 380, 420]), np.array([420, 400, 440]))
    har_probe = _fake_harmonie('herberekening', {run: (list(range(1, 12)), {})})
    har_probe.load(run)
    g = har_probe.geo
    M = (P[0][0], P[1][0] - 36)                              # het midden van de route over 2 uur, voor de eerste plek
    mj, mi = g['j'][M], g['i'][M]
    dy, dx = g['dy'] / 1000, g['dx'] / 1000
    alpha = 1e-5

    def graupel(h, jj, ii):                                  # een schijf van 7 km bij M, alleen op uur 3 en 4
        return np.where(np.hypot((jj - mj) * dy, (ii - mi) * dx) <= 7.0, 1.0 if h in (3, 4) else 0.0, 0.0)
    fields = {'neerslag_som': lambda h, jj, ii: np.full(jj.shape, float(h)),           # in uur h valt h mm
              'wind_u_10m': lambda h, jj, ii: -alpha * (ii - 144) * g['dx'], 'wind_v_10m': lambda h, jj, ii: np.zeros(jj.shape),
              'temperatuur_2m': lambda h, jj, ii: np.full(jj.shape, 285.15 + h), 'dauwpunt_2m': lambda h, jj, ii: np.full(jj.shape, 283.15),
              'korrelhagel_kolom': graupel}
    har = _fake_harmonie('herberekening', {run: (list(range(1, 12)), fields)})
    ctx = _synthetic_ctx(src, har, t, P, 3.0)
    out = route(ctx)
    h0 = 2.5
    S = np.array(ROUTE_S)
    L = np.array(kk.LEADS, float)
    hs = h0 + S[None, :] * L[:, None] / 60                   # (minuten, s)
    exp_max, exp_gem = np.ceil(hs).max(1), np.ceil(hs).mean(1)
    assert np.allclose(out['xc_route_regen_max'][:, 0], exp_max, atol=1e-3) and np.allclose(out['xc_route_regen_gem'][:, 0], exp_gem, atol=1e-3)
    assert np.allclose(out['xc_zij_regen_gem'][:, 0], exp_gem, atol=1e-3)
    assert np.allclose(out['xc_route_tdtekort_min'][:, 0], 2 + h0, atol=1e-3) and np.allclose(out['xc_route_tdtekort_gem'][:, 0], 2 + hs.mean(1), atol=1e-3)
    conv = alpha * 3600
    assert np.allclose(out['xc_route_samenkomst10_max'], conv, rtol=1e-3) and np.allclose(out['xc_route_samenkomst25_gem'], conv, rtol=1e-3)
    print(f'route, tijd: neerslag per uur (uur h: h mm) langs de route hoogstens {", ".join(f"{x:.0f}" for x in out["xc_route_regen_max"][:, 0])} '
          f'en gemiddeld {", ".join(f"{x:.2f}" for x in out["xc_route_regen_gem"][:, 0])} (15..120 min, precies zoals verwacht); '
          f'dauwpuntstekort 2 + uur: laagste {out["xc_route_tdtekort_min"][0, 0]:.2f}; samenkomst {out["xc_route_samenkomst10_max"][0, 0]:.4f} per uur (verwacht {conv:.4f})')
    # plek: de route komt op het juiste moment langs de schijf (uur 3 en 4, lineair ertussen)
    A = lambda h: np.interp(h, [2, 3, 4, 5], [0, 1, 1, 0])   # noqa: E731
    exp_gr = []
    for lead in kk.LEADS:
        best = 0.0
        for s in ROUTE_S:
            x_back = 36 * lead / 60 * (1 - s)               # zoveel km west van P
            if abs(x_back - 36) <= 7.0:
                best = max(best, float(A(h0 + s * lead / 60)))
        exp_gr.append(best)
    got_gr = out['xc_route_korrelhagel_max'][:, 0]
    print(f'route, plek en tijd: korrelhagel op een schijf 36 km west van P (alleen uur 3 en 4): langs de route {", ".join(f"{x:.2f}" for x in got_gr)}, '
          f'verwacht {", ".join(f"{x:.2f}" for x in exp_gr)}; 20 km opzij {np.nanmax(out["xc_zij_korrelhagel_max"][:, 0]):.2f}')
    assert np.allclose(got_gr, exp_gr, atol=0.02) and np.nanmax(out['xc_zij_korrelhagel_max'][:, 0]) < 0.01

    # ---- 3. twee runs: S0 geeft 1 mm per uur, S1 0,05 mm per uur (droog)
    def rate(x):
        return {'neerslag_som': lambda h, jj, ii: np.full(jj.shape, x)}
    s0, s1 = t0, t0 - SYN
    results = {}
    for series in ('herberekening', 'p1'):
        runs_ = {s0: (list(range(1, 12)), rate(1.0)), s1: (list(range(1, 12)), rate(0.05))}
        if series == 'p1':                   # de runs van elk uur, met uur 2 tot en met 6 en een andere neerslag
            for k in range(1, 6):
                runs_[s0 + k * 3600] = (list(range(2, 7)), rate(7.0))
        har = _fake_harmonie(series, runs_)
        for off in (2.5, 3.5, 4.5, 5.5):
            tt = int(s0 + off * 3600)
            assert synoptic_runs(tt) == (s0, s1)
            ctx = _synthetic_ctx(src, har, tt, P, 3.0)
            _RUNS.clear()
            results[(series, off)] = runs(ctx)['xc_hrun_d_regen'][:, 0]
    for off in (2.5, 3.5, 4.5, 5.5):
        a, b = results[('herberekening', off)], results[('p1', off)]
        assert np.array_equal(np.isnan(a), np.isnan(b)) and np.allclose(a[np.isfinite(a)], 0.95, atol=1e-3) and np.allclose(b[np.isfinite(b)], 0.95, atol=1e-3)
        want = np.array([off + lead / 60 <= 5 for lead in kk.LEADS])
        assert np.array_equal(np.isfinite(a), want), (off, a)
        print(f'twee runs, uitgifte {off:.1f} uur na S0: S0 min S1 = {", ".join("-" if np.isnan(x) else f"{x:.2f}" for x in a)} '
              f'(herberekening en p1 gelijk; de runs van elk uur in p1 tellen niet mee)')
    # ---- lekken: welke radarbeelden en runs vraagt features() op? (de ctx zelf is al klaar, zoals in issue_rows)
    class Watch:
        def __init__(self, inner):
            self.inner, self.times = inner, []

        def __getattr__(self, name):
            return getattr(self.inner, name)

        def mmh(self, tt):
            self.times.append(tt)
            return self.inner.mmh(tt)

    for series in ('herberekening', 'p1'):
        runs_ = {r: (list(range(1, 12)) if r % SYN == 0 else list(range(2, 7)), fields) for r in range(t0 - 2 * SYN, t0 + SYN, 3600)}
        har = _fake_harmonie(series, runs_)
        asked = []
        load = har.load
        har.load = lambda r, _l=load: (asked.append(r), _l(r))[1]
        _RUNS.clear()
        tt = t + 3600                        # een uur later: in p1 is de nieuwste run dan een run van elk uur, niet S0
        ctx = _synthetic_ctx(_Line(t0, 1.0, 3.0), har, tt, P, 1.0)
        ctx.rad = Watch(ctx.rad)
        out = features(ctx)
        assert ctx.rad.times and max(ctx.rad.times) <= tt and max(asked) <= har.run_time(tt) and set(out) == {n for n in NAMES if not n.startswith('xc_hrun')}
        print(f'lekken ({series}): features() vroeg naast het beeld van t (uit ctx) de radarbeelden op van {(tt - min(ctx.rad.times)) // 60} tot '
              f'{(tt - max(ctx.rad.times)) // 60} minuten voor t, en de runs van {", ".join(sorted({f"{(tt - r) / 3600:.1f}" for r in asked}))} uur '
              f'voor t (de nieuwste die er was: {(tt - har.run_time(tt)) / 3600:.1f} uur oud); {len(out)} kenmerken')
    print('zelftest geslaagd')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'zelftest':
        zelftest()
    else:
        print(__doc__)
