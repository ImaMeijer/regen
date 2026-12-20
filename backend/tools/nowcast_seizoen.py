"""Is het model in het ene seizoen te nat en in het andere te droog? Uitgezocht na de toets van 20 december 2026.

De toets haalde één eis niet: bij 1 mm/u verwachtte het model 1,33 keer zo vaak regen als er viel (de grens is 1,25).
Met de drempels van het leren was dat 1,11 geweest, en op de kiesdagen van januari tot en met mei 0,78. De vraag voor
de tweede poging: is dat verschil een vast patroon van het seizoen, of de gewone schommeling van een half jaar?

    zet REGEN_KENMERKEN_VERSIE=v3 en REGEN_EXTRA=nowcast_extra_a,nowcast_extra_b, dan vanuit backend:
    python -I tools/nowcast_seizoen.py jaren [--deel 0.25]   # de trainingsjaren: elk jaar met het model dat dat jaar niet zag
    python -I tools/nowcast_seizoen.py stand                 # de tabellen: trainingsjaren en 2026 naast elkaar

`jaren` bewaart per rij de kans van het model (<data>/onderzoek/fasec/seizoen_jaren.npz); `stand` leest dat en de
109 dagen van 2026 (stations2026_ronde4.npz: kiezen, toets.npz: de toets van 20 december, sindsdien gewone kiesdagen) en
schrijft seizoen.txt. Verwacht/gemeten is steeds na 60 tot 120 minuten. Hier wordt niets gekozen op nieuwe dagen (vanaf
12 december 2026): die blijven dicht."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nowcast_fasec as fc  # noqa: E402
import nowcast_kenmerken as kk  # noqa: E402

THR = (0.1, 1.0)
SEED = 20261220
PERIODS = {'jan-mei': (1, 2, 3, 4, 5), 'jun-sep': (6, 7, 8, 9), 'okt-dec': (10, 11, 12)}
HALVES = {'winter (okt-mrt)': (10, 11, 12, 1, 2, 3), 'zomer (apr-sep)': (4, 5, 6, 7, 8, 9)}


def jaren(frac: float) -> None:
    if kk.VERSION != 'v3' or [m.__name__ for m in kk.EXTRA] != ['nowcast_extra_a', 'nowcast_extra_b']:
        raise SystemExit('zet REGEN_KENMERKEN_VERSIE=v3 en REGEN_EXTRA=nowcast_extra_a,nowcast_extra_b')
    out = {k: [] for k in ('dag', 'lead', 'w', 'y', 'p0_1', 'p1_0', 'c0_1', 'c1_0', 'v_nat', 'v_mm1', 'cv0_1', 'cv1_0')}
    for year in fc.YEARS:
        t0 = time.time()
        X, names, m = fc.load(fc.days_of(year), frac, keep=fc.RONDE4['finale']['kies'])
        boosters, meta = fc.load_final(f'r4_finale_zonder_{year}')
        if names != meta['namen']:
            raise SystemExit(f'{year}: de kolommen zijn niet die van het model')
        lead = m['minuten'].astype(np.int16)
        out['dag'].append(m['dag'])
        out['lead'].append(lead)
        out['w'].append(m['gewicht'].astype(np.float32))
        out['y'].append(m['y'].astype(np.float32))
        out['v_nat'].append(X[:, names.index('venster_nat')].copy())
        out['v_mm1'].append(X[:, names.index('venster_mm1')].copy())
        for thr in THR:
            k = str(thr).replace('.', '_')
            out['p' + k].append(boosters[thr].predict(X).astype(np.float32))
            # de drempel per rij: die van het model dat dit jaar niet zag (afgesteld op elke tiende dag van de andere twee)
            out['c' + k].append(np.array([meta['drempels'][str(thr)][str(int(L))] for L in lead], np.float32))
            out['cv' + k].append(np.array([meta['venster'][str(thr)][str(int(L))] for L in lead], np.float32))
        print(f'{year}: {len(lead)} rijen van {len(np.unique(m["dag"]))} dagen in {time.time() - t0:.0f} s', flush=True)
        del X
    path = os.path.join(fc.out_dir(), 'seizoen_jaren.npz')
    np.savez_compressed(path, **{k: np.concatenate(v) for k, v in out.items()})
    print('geschreven:', path)


# ---------------------------------------------------------------- tellen
def tel(fcst, ob, w):
    return np.array([(w * (fcst & ob)).sum(), (w * (~fcst & ob)).sum(), (w * (fcst & ~ob)).sum()])


def bias(c) -> float:
    return float((c[0] + c[2]) / max(c[0] + c[1], 1e-12))


def per_day(days, day, fcst, ob, w) -> np.ndarray:
    """(dag, 3): treffers, missers en vals alarm per dag (voor de bootstrap over hele dagen)."""
    idx = np.searchsorted(days, day)
    out = np.zeros((len(days), 3))
    for j, part in enumerate((fcst & ob, ~fcst & ob, fcst & ~ob)):
        out[:, j] = np.bincount(idx, weights=w * part, minlength=len(days))
    return out


def interval(pd: np.ndarray, n: int = 2000) -> tuple[float, float]:
    """90 %-interval van verwacht/gemeten, bootstrap over hele dagen."""
    rng = np.random.default_rng(SEED)
    pick = rng.integers(0, len(pd), (n, len(pd)))
    s = pd[pick].sum(1)
    b = (s[:, 0] + s[:, 2]) / np.maximum(s[:, 0] + s[:, 1], 1e-12)
    return float(np.percentile(b, 5)), float(np.percentile(b, 95))


def line(label: str, pd: np.ndarray) -> str:
    c = pd.sum(0)
    if c[0] + c[1] <= 0:
        return f'  {label:28s} geen regen'
    lo, hi = interval(pd)
    return f'  {label:28s} {len(pd):4d} dagen  CSI {fc.csi(c):5.3f}  verwacht/gemeten {bias(c):4.2f} [{lo:4.2f} {hi:4.2f}]'


def month_of(days: np.ndarray) -> np.ndarray:
    return np.array([int(str(d).replace('-', '')[4:6]) for d in days])


def tables(title: str, days: np.ndarray, pd: np.ndarray, years: dict | None = None) -> list[str]:
    """Per maand, per deel van het jaar, en (met years) per jaar en deel: zo zie je de schommeling van jaar tot jaar."""
    mon = month_of(days)
    out = [title, line('alles', pd)]
    for name, months in list(PERIODS.items()) + list(HALVES.items()):
        sel = np.isin(mon, months)
        if sel.any():
            out.append(line(name, pd[sel]))
    out.append('  per maand: ' + '  '.join(f'{m}: {bias(pd[mon == m].sum(0)):.2f}' for m in range(1, 13) if (mon == m).any()
                                           and pd[mon == m].sum(0)[:2].sum() > 0))
    if years:
        for y, (lo, hi) in years.items():
            iso = np.array([str(d).replace('-', '') for d in days])
            in_year = (iso >= lo) & (iso <= hi)
            out.append(f'  {y}: ' + ', '.join(f'{name} {bias(pd[in_year & np.isin(mon, months)].sum(0)):.2f}'
                                              for name, months in PERIODS.items() if (in_year & np.isin(mon, months)).any()))
    return out


BAND = (0.8, 1.25)


def windows(title: str, days: np.ndarray, pd: np.ndarray) -> list[str]:
    """Hoe vaak valt verwacht/gemeten buiten de band van de lat als je een tijdvak van N dagen achter elkaar neemt? De
    dagen zijn hier alle dagen op volgorde (een enkele ontbreekt); elke 7 dagen begint een nieuw tijdvak."""
    out = [f'  {title}:']
    for n in (60, 93, 120, 180, 365):
        b = np.array([bias(pd[i:i + n].sum(0)) for i in range(0, len(days) - n + 1, 7)])
        out.append(f'    {n:3d} dagen: laagste {b.min():.2f}, hoogste {b.max():.2f}, buiten {BAND[0]} tot {BAND[1]}: '
                   f'{100 * float(((b < BAND[0]) | (b > BAND[1])).mean()):.0f} % van {len(b)} tijdvakken')
    return out


def draws(title: str, pd: np.ndarray, n_boot: int = 2000) -> list[str]:
    """Hetzelfde voor 2026, waar de dagen een steekproef zijn: N dagen trekken met terugleggen."""
    rng = np.random.default_rng(SEED)
    out = [f'  {title}:']
    for n in (59, 93, 120, 180):
        s = pd[rng.integers(0, len(pd), (n_boot, n))].sum(1)
        b = (s[:, 0] + s[:, 2]) / np.maximum(s[:, 0] + s[:, 1], 1e-12)
        out.append(f'    {n:3d} dagen: 90 % tussen {np.percentile(b, 5):.2f} en {np.percentile(b, 95):.2f}, buiten {BAND[0]} tot {BAND[1]}: '
                   f'{100 * float(((b < BAND[0]) | (b > BAND[1])).mean()):.0f} %')
    return out


def cut_for(score, ob, w, lead) -> dict:
    """De drempel per minuten vooruit waarbij evenveel nat verwacht wordt als er nat was (zoals bij het leren)."""
    return {int(L): fc.bias_cut(score[lead == L], ob[lead == L], w[lead == L]) for L in kk.LEADS}


def apply(score, cuts: dict, lead) -> np.ndarray:
    return score >= np.array([cuts[int(L)] for L in lead], np.float32)


def stand() -> None:
    out = ['Is het model per seizoen te nat of te droog? Verwacht/gemeten na 60 tot 120 minuten, met een 90 %-interval',
           '(bootstrap over hele dagen). 1,00 = evenveel keer regen verwacht als er viel; de lat vroeg 0,8 tot 1,25.', '']
    # ---- de trainingsjaren, elk jaar met het model dat dat jaar niet zag
    z = np.load(os.path.join(fc.out_dir(), 'seizoen_jaren.npz'))
    day, lead, w, y = z['dag'], z['lead'], z['w'].astype(np.float64), z['y']
    late = (lead >= fc.LATE[0]) & (lead <= fc.LATE[1])
    days = np.unique(day)
    mon_row = (day // 100) % 100
    out.append(f'TRAININGSJAREN (oktober 2020 tot en met september 2023, {len(days)} dagen, {int(late.sum())} rijen na 60-120 min).')
    out.append('Elk jaar met het model dat dat jaar niet zag, en de drempels van dat model.')
    keep = {}
    for thr in THR:
        k = str(thr).replace('.', '_')
        ob = y >= thr
        p = z['p' + k]
        fcst = p >= z['c' + k]
        pd = per_day(days, day[late], fcst[late], ob[late], w[late])
        out += tables(f'{thr} mm/u, model, drempels van het leren:', days, pd, fc.YEARS)
        # hoe goed kloppen de kansen zelf, per deel van het jaar: gemiddelde kans tegen hoe vaak het regende
        out.append('  de kansen van het model zelf (gemiddelde kans / hoe vaak het regende): ' + ', '.join(
            f'{name} {float((w * p)[late & np.isin(mon_row, months)].sum() / max((w * ob)[late & np.isin(mon_row, months)].sum(), 1e-12)):.2f}'
            for name, months in PERIODS.items()))
        out += windows(f'{thr} mm/u, model: elk tijdvak van zoveel dagen achter elkaar (elke week een nieuw begin)', days, pd)
        v = z['v_nat' if thr < 1 else 'v_mm1']
        pdv = per_day(days, day[late], (v >= z['cv' + k])[late], ob[late], w[late])
        out += tables(f'{thr} mm/u, venster, drempels van het leren:', days, pdv)
        # een drempel per halfjaar, kruislings over de jaren: afgesteld op twee jaren, geteld op het derde
        fc_half = np.zeros(len(y), bool)
        for year, (lo, hi) in fc.YEARS.items():
            test = (day >= int(lo)) & (day <= int(hi))
            for months in HALVES.values():
                s = np.isin(mon_row, months)
                cuts = cut_for(p[~test & s], ob[~test & s], w[~test & s], lead[~test & s])
                fc_half[test & s] = apply(p[test & s], cuts, lead[test & s])
        pdh = per_day(days, day[late], fc_half[late], ob[late], w[late])
        out += tables(f'{thr} mm/u, model, een drempel per halfjaar (afgesteld op de twee andere jaren):', days, pdh, fc.YEARS)
        out.append('')
        keep[thr] = (p, ob, lead, w, mon_row)
    # ---- 2026: de 109 dagen
    parts = [np.load(os.path.join(fc.out_dir(), n)) for n in ('stations2026_ronde4.npz', 'toets.npz')]
    cat = lambda key: np.concatenate([q[key] for q in parts])  # noqa: E731
    dag, L = cat('dag'), cat('L')
    good = np.isfinite(cat('ob')) & np.isfinite(cat('knmi')) & np.isfinite(cat('gemidd')) & np.isfinite(cat('verplaatst'))
    w2 = good.astype(np.float64)
    late2 = (L >= fc.LATE[0]) & (L <= fc.LATE[1])
    days2 = np.unique(dag)
    idx2 = np.searchsorted(days2, dag)
    mon2 = month_of(dag)
    meta = json.load(open(os.path.join(fc.out_dir(), 'model_r4_finale.json'), encoding='utf-8'))
    kies = json.load(open(os.path.join(fc.out_dir(), 'drempels_2026_ronde4.json'), encoding='utf-8'))
    out.append(f'2026 ({len(days2)} dagen van de steekproef: 50 van januari tot en met mei, 59 van juni tot en met 11 december; 52 stations).')

    def pd2(fcst, ob):
        o = np.zeros((len(days2), 3))
        for j, part in enumerate((fcst & ob, ~fcst & ob, fcst & ~ob)):
            o[:, j] = np.bincount(idx2[late2], weights=(w2 * part)[late2].sum(1), minlength=len(days2))
        return o

    for thr in THR:
        ob = np.nan_to_num(cat('ob'), nan=-1) >= thr
        p = cat(f'p{thr}_finale'.replace('.', '_'))
        col = lambda d: np.array([d[str(int(x))] for x in L], np.float32)[:, None]  # noqa: E731
        schemes = {'drempels van het leren': p >= col(meta['drempels'][str(thr)]),
                   'drempels afgesteld op januari tot en met mei 2026 (die van de toets)': p >= col(kies['finale'][str(thr)])}
        # een drempel per halfjaar uit de trainingsjaren (alle drie samen), toegepast op 2026
        pj, obj, leadj, wj, monj = keep[thr]
        f_half = np.zeros(p.shape, bool)
        for months in HALVES.values():
            s = np.isin(monj, months)
            cuts = cut_for(pj[s], obj[s], wj[s], leadj[s])
            rows = np.isin(mon2, months)
            f_half[rows] = p[rows] >= np.array([cuts[int(x)] for x in L[rows]], np.float32)[:, None]
        schemes['een drempel per halfjaar uit de trainingsjaren'] = f_half
        # afgesteld op 2026 zelf, kruislings: de ene helft van de dagen (om en om) stelt af voor de andere
        f_x = np.zeros(p.shape, bool)
        half = np.isin(dag, days2[::2])
        for a, b in ((half, ~half), (~half, half)):
            cuts = {int(x): fc.bias_cut(p[a & (L == x)].ravel(), ob[a & (L == x)].ravel(), w2[a & (L == x)].ravel()) for x in kk.LEADS}
            f_x[b] = p[b] >= np.array([cuts[int(x)] for x in L[b]], np.float32)[:, None]
        schemes['afgesteld op heel 2026 (kruislings over halve dagen)'] = f_x
        for name, fcst in schemes.items():
            out += tables(f'{thr} mm/u, model, {name}:', days2, pd2(fcst, ob))
        out += draws(f'{thr} mm/u, model, drempels van het leren: zoveel dagen getrokken uit de 109 (2000 keer)',
                     pd2(schemes['drempels van het leren'], ob))
        toets = np.isin(days2, np.unique(parts[1]['dag']))
        lo, hi = interval(pd2(schemes['drempels afgesteld op januari tot en met mei 2026 (die van de toets)'], ob)[toets])
        out.append(f'  de toets van 20 december (59 dagen, drempels van januari tot en met mei): interval van verwacht/gemeten [{lo:.2f} {hi:.2f}]')
        out.append('  de kansen van het model zelf (gemiddelde kans / hoe vaak het regende): ' + ', '.join(
            f'{name} {float((w2 * p)[late2 & np.isin(mon2, months)].sum() / max((w2 * ob)[late2 & np.isin(mon2, months)].sum(), 1e-12)):.2f}'
            for name, months in PERIODS.items()))
        out.append(f'  verwacht/gemeten per minuten vooruit, drempels van het leren ({", ".join(map(str, kk.LEADS))}): ' + ' '.join(
            f'{bias(tel(schemes["drempels van het leren"][L == x].ravel(), ob[L == x].ravel(), w2[L == x].ravel())):.2f}' for x in kk.LEADS))
        out.append('')
    text = '\n'.join(out)
    print(text)
    with open(os.path.join(fc.out_dir(), 'seizoen.txt'), 'w', encoding='utf-8') as fh:
        fh.write(text + '\n')


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('wat', choices=['jaren', 'stand'])
    ap.add_argument('--deel', type=float, default=0.25, help='jaren: het deel van de rijen per dag')
    a = ap.parse_args()
    if a.wat == 'jaren':
        jaren(a.deel)
    else:
        stand()


if __name__ == '__main__':
    main()
