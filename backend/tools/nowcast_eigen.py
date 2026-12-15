"""Onze eigen "alleen verplaatsen" en twee eenvoudige meetlatten op dezelfde meetlat als meet_nowcast.py (fase B).

    python backend/tools/nowcast_eigen.py reken [dagen ...]     # alle steekproefdagen (leren, kiezen) waarvan de radar er is
    python backend/tools/nowcast_eigen.py score [--deel keuze]

Waarom. Het model gaat bovenop onze eigen verplaatsing werken (nowcast_kern.py). Die moet daarom even goed zijn als
de radarverwachting van het KNMI, anders rekenen we straks winst uit tegen een zwakkere basis. En twee eenvoudige
methoden laten zien hoeveel er te winnen valt zonder iets te leren:

- eigen:   het radarbeeld van de uitgifte, verplaatst met de beweging uit de laatste vier beelden.
- kring:   regen als in een venster rond de plek minstens 30, 40 of 50 % van de cellen van de verplaatste regen nat is.
           Het venster groeit met de tijd vooruit (halve breedte 1 km per 10 minuten). Dit is wat een verwachting doet
           die weet dat de bui een paar kilometer verderop kan vallen.
- rek:     het natte gebied van de verplaatste regen opgerekt met 1, 2 of 3 km na twee uur (naar rato eerder). De
           radarverwachting verwacht na twee uur te weinig regen; dit vult dat aan zonder verder iets te weten.

Alles wordt per uitgifte vergeleken met dezelfde gemeten beelden, op dezelfde 52 stations en dezelfde kaart als in
meet_nowcast.py, en de gemeten waarden uit het archief worden naast die van de steekproef gelegd (ze moeten gelijk
zijn: dat toetst de tijden en het rooster van het archief). De toetsperiode doet niet mee."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import glob
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.ndimage import maximum_filter, uniform_filter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))
import meet_nowcast as mn  # noqa: E402
import nowcast_archief as na  # noqa: E402
import nowcast_kern as nk  # noqa: E402

UTC = dt.timezone.utc
KRING = (0.3, 0.4, 0.5)
REK = (1, 2, 3)
METHODS = ['eigen'] + [f'kring{int(p * 100)}' for p in KRING] + [f'rek{c}' for c in REK]
THR = mn.THRESHOLDS
STEPS = [m // 5 for m in mn.LEADS]


def out_dir() -> str:
    return os.path.join(mn.settings().data_dir, 'onderzoek', 'nowcast-eigen')


def sample_days() -> list[dict]:
    with open(mn.SAMPLE, encoding='utf-8', newline='') as fh:
        return [r for r in csv.DictReader(fh) if r['deel'] in ('leer', 'keuze')]


def variants(fc: np.ndarray, lead: int) -> np.ndarray:
    """(methode, drempel, rij, kolom) uint8: 1 nat, 0 droog, 255 geen verwachting. fc in mm/u op het radarrooster."""
    good = np.isfinite(fc)
    out = np.full((len(METHODS), len(THR)) + fc.shape, 255, np.uint8)
    half = max(1, round(lead / 10))
    for ti, thr in enumerate(THR):
        wet = ((fc >= thr) & good).astype(np.float32)
        out[0, ti] = np.where(good, wet, 255)
        frac = uniform_filter(wet, size=2 * half + 1, mode='constant')
        for k, p in enumerate(KRING):
            out[1 + k, ti] = np.where(good, frac >= p, 255)
        for k, c in enumerate(REK):
            r = round(c * lead / 120)
            grown = maximum_filter(wet, size=2 * r + 1, mode='constant') if r else wet
            out[1 + len(KRING) + k, ti] = np.where(good, grown >= 0.5, 255)
    return out


def fss_bin(bf: np.ndarray, bo: np.ndarray) -> np.ndarray:
    out = np.zeros((len(mn.SCALES), 3))
    for s, n in enumerate(mn.SCALES):
        pf, po = mn.box_mean(bf, n), mn.box_mean(bo, n)
        out[s] = ((pf - po) ** 2).sum(), (pf ** 2).sum(), (po ** 2).sum()
    return out


def reken_dag(day_iso: str) -> str:
    day = dt.date.fromisoformat(day_iso)
    target = os.path.join(out_dir(), day_iso + '.npz')
    sample_path = os.path.join(mn.out_dir(), day_iso + '.npz')
    if os.path.exists(target):
        return f'{day_iso}: is er al'
    if not os.path.exists(sample_path) or not na.day_done(day):
        return f'{day_iso}: steekproef of radar ontbreekt'
    t_start = time.time()
    with np.load(sample_path) as z:
        issues, ok_sample = z['issues'], z['ok']
    rad = nk.Radar(keep=2)
    sts = mn.stations()
    common = mn.Common(mn.BLEND_LAT, mn.BLEND_LON, nk.radar_grid())
    cells = [common.cell(s[2], s[3]) for s in sts]
    jj, ii = np.array([c[0] for c in cells]), np.array([c[1] for c in cells])
    n_i, n_l, n_s, n_m, n_t = len(issues), len(mn.LEADS), len(sts), len(METHODS), len(THR)
    nan = lambda *shape: np.full(shape, np.nan, np.float32)  # noqa: E731
    o_pt, e_pt, e_box = nan(n_i, n_l, n_s), nan(n_i, n_l, n_s), nan(n_i, n_l, n_s)
    v_pt = np.full((n_i, n_m, n_t, n_l, n_s), 255, np.uint8)
    fss = np.full((n_i, n_m, len(mn.MAP_LEADS), n_t, len(mn.SCALES), 3), np.nan)
    area = np.full((n_i, n_m + 1, len(mn.MAP_LEADS), n_t), np.nan)
    ok = np.zeros(n_i, bool)
    speed, seconds, blind = nan(n_i), nan(n_i), nan(n_i, n_l)

    def box3(field):
        return np.array([np.nanmax(field[j - 1:j + 2, i - 1:i + 2]) if np.isfinite(field[j - 1:j + 2, i - 1:i + 2]).any() else np.nan
                         for j, i in cells], np.float32)

    for k, issue in enumerate(issues):
        t = int(issue)
        if not ok_sample[k] or not all(rad.usable(t - s * nk.STEP) for s in range(4)):
            continue
        t0 = time.time()
        imgs = [rad.mmh(t - s * nk.STEP) for s in (3, 2, 1, 0)]
        v = nk.motion(imgs)
        disp = nk.displacements(v, STEPS)
        wet_now = imgs[-1] >= nk.WET
        speed[k] = float(np.median(np.hypot(v[0], v[1])[wet_now])) if wet_now.any() else 0.0
        seconds[k] = time.time() - t0
        for li, lead in enumerate(mn.LEADS):
            truth = rad.mmh(t + lead * 60)
            if truth is None:
                continue
            ob = common.from_radar(truth)
            fc_r = nk.warp(imgs[-1], disp[STEPS[li]])
            fc = common.from_radar(fc_r)
            o_pt[k, li], e_pt[k, li], e_box[k, li] = ob[jj, ii], fc[jj, ii], box3(fc)
            valid = np.isfinite(ob)
            blind[k, li] = float((~np.isfinite(fc) & valid).sum() / max(valid.sum(), 1))
            var = variants(fc_r, lead)
            var_c = np.where(common.inside, var[..., common.rows, common.cols], 255)
            v_pt[k, :, :, li] = var_c[..., jj, ii]
            if lead in mn.MAP_LEADS:
                mi = mn.MAP_LEADS.index(lead)
                for ti, thr in enumerate(THR):
                    bo = ((ob >= thr) & valid).astype(np.float64)
                    area[k, -1, mi, ti] = bo.sum()
                    for m in range(n_m):
                        bf = ((var_c[m, ti] == 1) & valid).astype(np.float64)
                        fss[k, m, mi, ti] = fss_bin(bf, bo)
                        area[k, m, mi, ti] = bf.sum()
        ok[k] = True
    if not ok.any():
        return f'{day_iso}: geen enkele uitgifte bruikbaar'
    os.makedirs(out_dir(), exist_ok=True)
    np.savez_compressed(target + '.part.npz', issues=issues, ok=ok, leads=np.array(mn.LEADS), methods=np.array(METHODS),
                        o_pt=o_pt, e_pt=e_pt, e_box=e_box, v_pt=v_pt, fss=fss, area=area, speed=speed, seconds=seconds, blind=blind,
                        map_leads=np.array(mn.MAP_LEADS), thresholds=np.array(THR), scales=np.array(mn.SCALES))
    os.replace(target + '.part.npz', target)
    return f'{day_iso}: {int(ok.sum())} uitgiften in {time.time() - t_start:.0f} s (beweging en verplaatsing {np.nanmean(seconds):.1f} s per uitgifte)'


def reken(days: list[str], workers: int) -> None:
    if not days:
        days = [r['dag'] for r in sample_days() if na.day_done(dt.date.fromisoformat(r['dag']))
                and os.path.exists(os.path.join(mn.out_dir(), r['dag'] + '.npz'))]
    allowed = {r['dag'] for r in sample_days()}
    days = [d for d in days if d in allowed]
    print(f'{len(days)} dagen', flush=True)
    with ProcessPoolExecutor(workers) as ex:
        for line in ex.map(reken_dag, days):
            print(line, flush=True)


def counts(f_wet, o_wet, good):
    return np.array([(f_wet & o_wet & good).sum(), (~f_wet & o_wet & good).sum(), (f_wet & ~o_wet & good).sum()], float)


def fmt(c) -> str:
    h, m, f = c
    csi = h / (h + m + f) if h + m + f else float('nan')
    pod = h / (h + m) if h + m else float('nan')
    far = f / (h + f) if h + f else float('nan')
    bias = (h + f) / (h + m) if h + m else float('nan')
    return f'{csi:5.2f} {pod:5.2f} {far:5.2f} {bias:5.2f}'


def score(part: str | None, n_boot: int = 2000) -> None:
    rows = {r['dag']: r for r in sample_days()}
    days = []
    for p in sorted(glob.glob(os.path.join(out_dir(), '*.npz'))):
        day = os.path.basename(p)[:10]
        if day not in rows or (part and rows[day]['deel'] != part):
            continue
        days.append((day, np.load(p), np.load(os.path.join(mn.out_dir(), day + '.npz'))))
    if not days:
        sys.exit('geen dagen')
    leads = days[0][1]['leads']
    names = ['blijft', 'radar', 'gemidd'] + METHODS
    kinds = {k: sum(rows[d]['soort'] == k for d, _, _ in days) for k in ('buiig', 'aaneengesloten', 'droog')}
    print(f'{len(days)} dagen ({part or "leren en kiezen"}; {kinds}), {sum(int(e["ok"].sum()) for _, e, _ in days)} uitgiften')
    # 1. de gemeten waarden: archief tegen steekproef
    diff = same = both = only_a = only_s = 0
    for _, e, s in days:
        a, b = e['o_pt'][e['ok']], s['o_pt'][e['ok']]
        fa, fb = np.isfinite(a), np.isfinite(b)
        both += int((fa & fb).sum()); only_a += int((fa & ~fb).sum()); only_s += int((~fa & fb).sum())
        diff += int((np.abs(a - b)[fa & fb] > 0.011).sum()); same += int((np.abs(a - b)[fa & fb] <= 0.011).sum())
    print(f'gemeten op de stations, archief tegen steekproef: {same} gelijk, {diff} verschillend, {only_a} alleen in het archief, {only_s} alleen in de steekproef')
    # 2. op de stations
    per_day = {}
    for ti, thr in ((0, 0.1), (1, 1.0)):
        print(f'\nOp de stations, drempel {thr} mm/u: CSI, trefkans, vals-alarmdeel, verwacht/gemeten (alleen waar elke methode een verwachting heeft)')
        print('  minuten  ' + ''.join(f'{n:<25}' for n in names))
        for bi, (lo, hi) in enumerate(mn.BUCKETS):
            sel = (leads >= lo) & (leads <= hi)
            tot = np.zeros((len(names), 3))
            for day, e, s in days:
                k = e['ok']
                ob = s['o_pt'][k][:, sel]
                f_knmi, mean = s['f_pt'][k][:, sel], np.nanmean(s['b_pt'][k], 1)[:, sel]
                now = np.repeat(s['p_pt'][k][:, None], sel.sum(), 1)
                own = e['e_pt'][k][:, sel]
                var = e['v_pt'][k][:, :, ti][:, :, sel]          # (uitgifte, methode, minuten, station)
                good = np.isfinite(ob) & np.isfinite(f_knmi) & np.isfinite(own) & np.isfinite(mean) & np.isfinite(now) & (var != 255).all(1)
                o_wet = ob >= thr
                c = [counts(now >= thr, o_wet, good), counts(f_knmi >= thr, o_wet, good), counts(mean >= thr, o_wet, good)]
                c += [counts(var[:, m] == 1, o_wet, good) for m in range(len(METHODS))]
                per_day[(ti, bi, day)] = np.array(c)
                tot += np.array(c)
            print(f'  {lo:3d}-{hi:3d}  ' + ''.join(fmt(c) + '   ' for c in tot))
    # 3. onzekerheid: eigen en de varianten tegen de radarverwachting van het KNMI
    rng = np.random.default_rng(20261215)
    day_names = [d for d, _, _ in days]
    pick = rng.integers(0, len(day_names), (n_boot, len(day_names)))
    csi = lambda c: c[..., 0] / np.maximum(c[..., 0] + c[..., 1] + c[..., 2], 1)  # noqa: E731
    for ti, thr in ((0, 0.1), (1, 1.0)):
        print(f'\nCSI bij {thr} mm/u: verschil met de radarverwachting van het KNMI, met 90 %-interval (bootstrap over {len(day_names)} dagen)')
        print('  minuten   radar  ' + ''.join(f'{n:<24}' for n in names[2:]))
        for bi, (lo, hi) in enumerate(mn.BUCKETS):
            stack = np.stack([per_day[(ti, bi, d)] for d in day_names])      # (dag, methode, 3)
            boot = stack[pick].sum(1)                                        # (trekking, methode, 3)
            base = csi(stack.sum(0))
            line = f'  {lo:3d}-{hi:3d}   {base[1]:5.2f}  '
            for m in range(2, len(names)):
                dlt = csi(boot[:, m]) - csi(boot[:, 1])
                line += f'{base[m] - base[1]:+5.2f} [{np.percentile(dlt, 5):+5.2f} {np.percentile(dlt, 95):+5.2f}]   '
            print(line)
    # 4. op de kaart: FSS op 5 km en nat oppervlak, radarverwachting van het KNMI tegen de eigen methoden
    ml = days[0][1]['map_leads']
    print('\nOp de kaart: FSS op 5 km bij 0,1 en 1 mm/u, en nat oppervlak (verwacht / gemeten) bij 0,1, 1 en 5 mm/u')
    print('  minuten  ' + ''.join(f'{n:<34}' for n in ['radar (KNMI)', 'gemidd (KNMI)'] + METHODS))
    for mi, lead in enumerate(ml):
        f_s = np.nansum(np.concatenate([s['fss'][e['ok']] for _, e, s in days]), 0)     # (methode, minuten, drempel, schaal, 3)
        a_s = np.nansum(np.concatenate([s['area'][e['ok']] for _, e, s in days]), 0)
        f_e = np.nansum(np.concatenate([e['fss'][e['ok']] for _, e, s in days]), 0)
        a_e = np.nansum(np.concatenate([e['area'][e['ok']] for _, e, s in days]), 0)
        val = lambda t3: 1 - t3[0] / (t3[1] + t3[2]) if t3[1] + t3[2] else float('nan')  # noqa: E731
        line = f'  {int(lead):6d}   '
        for m in (1, 3):
            line += f'{val(f_s[m, mi, 0, 1]):4.2f} {val(f_s[m, mi, 1, 1]):4.2f} | ' + ' '.join(f'{a_s[m, mi, t] / a_s[-1, mi, t]:4.2f}' for t in range(3)) + '        '
        for m in range(len(METHODS)):
            line += f'{val(f_e[m, mi, 0, 1]):4.2f} {val(f_e[m, mi, 1, 1]):4.2f} | ' + ' '.join(f'{a_e[m, mi, t] / a_e[-1, mi, t]:4.2f}' for t in range(3)) + '        '
        print(line)
    sp = np.concatenate([e['speed'][e['ok']] for _, e, _ in days]); se = np.concatenate([e['seconds'][e['ok']] for _, e, _ in days])
    bl = np.concatenate([e['blind'][e['ok']] for _, e, _ in days])
    print(f'\nbeweging: mediaan {np.nanmedian(sp) * 12:.0f} km/u; rekentijd beweging en verplaatsing {np.nanmean(se):.1f} s per uitgifte; '
          f'deel van de kaart zonder eigen verwachting (bron buiten het radarbereik) na 60 en 120 min: {np.nanmean(bl[:, 11]) * 100:.1f} % en {np.nanmean(bl[:, 23]) * 100:.1f} %')


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('wat', choices=['reken', 'score'])
    ap.add_argument('dagen', nargs='*')
    ap.add_argument('--processen', type=int, default=5)
    ap.add_argument('--deel', choices=['leer', 'keuze'])
    a = ap.parse_args()
    if a.wat == 'reken':
        reken(a.dagen, a.processen)
    else:
        score(a.deel)


if __name__ == '__main__':
    main()
