"""Fase C (besloten 16 december 2026): het model op een plek, eerlijk gemeten.

    python backend/tools/nowcast_fasec.py kruis [--deel 0.35]          # stap 3 en 4: steeds een jaar apart, met groepen weggelaten
    python backend/tools/nowcast_fasec.py eind                         # het model op alle drie de jaren, voor kaart en 2026
    python backend/tools/nowcast_fasec.py kaart [--dagen 20]           # stap 5: de kaart van het model op het jaar dat het niet zag
    python backend/tools/nowcast_fasec.py stations2026                 # stap 6: de kiesdagen van 2026, naast het KNMI
    python backend/tools/nowcast_fasec.py drempel2026                  # de drempels opnieuw afstellen op de kiesdagen van 2026

De afspraken (verificatie/nowcast.md, "Besluiten voor fase C"):
- Leren op drie jaren radar en herberekende HARMONIE: J1 oktober 2020 tot en met september 2021, J2 en J3 de jaren erna.
  Instellingen kiezen door steeds één jaar apart te houden. Binnen de twee leerjaren gaat elke tiende dag apart om te
  bepalen hoeveel bomen genoeg is en waar de drempel komt: zo dat er evenveel regen verwacht wordt als er valt.
- De meetlatten: alleen verplaatsen, en het venster (het natte deel van de verplaatste regen rond de plek), afgesteld op
  dezelfde manier als het model, met de vaste varianten van 30 en 40 % ernaast.
- Geslaagd: na 60 tot 120 minuten minstens 0,02 hoger dan het afgestelde venster (CSI, 90 %-interval boven 0) bij 0,1
  en 1 mm/u, en een kaart die niet vager is dan alleen verplaatsen (FSS op 5 km niet lager, oppervlak boven 5 mm/u
  niet kleiner).
- De uitkomst is de radar zonder ruis (y); de toetsperiode van de steekproef (vanaf juni 2026) blijft dicht.

Alle tellingen zijn gewogen met het gewicht van de rij (hoeveel plekken van het rooster ze vertegenwoordigt).
Uitkomsten naar <data>/onderzoek/fasec/ (modellen, tabellen) en naar het scherm."""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import re
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))
import nowcast_kenmerken as kk  # noqa: E402
import nowcast_kern as nk  # noqa: E402

UTC = dt.timezone.utc
YEARS = {'J1': ('20201001', '20210930'), 'J2': ('20211001', '20220930'), 'J3': ('20221001', '20230930')}
THRESHOLDS = [0.1, 1.0, 5.0]
LATE = (60, 120)                     # het tijdvak van de maat voor geslaagd
SEED = 20261216
PARAMS = {
    'A': dict(num_leaves=63, min_child_samples=500, learning_rate=0.08),
    'B': dict(num_leaves=255, min_child_samples=2000, learning_rate=0.08),
}
COMMON = dict(subsample=0.7, subsample_freq=1, colsample_bytree=0.7, reg_lambda=5.0, n_estimators=3000, verbose=-1, n_jobs=8)


def out_dir() -> str:
    d = os.path.join(kk.nh.settings().data_dir, 'onderzoek', 'fasec')
    os.makedirs(d, exist_ok=True)
    return d


def earlier(n: str) -> bool:
    return re.search(r'_m(15|30|60|120)$', n) is not None


GROUPS = [
    ('radar: de regen nu, rond bronpunt en plek', lambda n: n in ('minuten', 'bron_afstand_km') or (n.startswith(('r_', 'p_', 'venster_')) and not earlier(n))),
    ('+ de bui en de kern', lambda n: n.startswith(('bui_', 'kern_', 'buien_', 'kernen_', 'nl_')) and not earlier(n) and n != 'bui_leeftijd_min'),
    ('+ hoe de bui veranderde', lambda n: (earlier(n) and not n.startswith(('h_', 'hoogte', 'd_hoogte', 'verplaatsen'))) or n.startswith(('dd_', 'groei_')) or n == 'bui_leeftijd_min'),
    ('+ beweging', lambda n: n.startswith(('bew_', 'verplaatsen_'))),
    ('+ hoogte van de bui', lambda n: n.startswith(('hoogte_', 'hoog_', 'd_hoogte')) and n != 'hoogte_m'),
    ('+ tijd en plek', lambda n: n in ('zon_uur_sin', 'zon_uur_cos', 'dag_sin', 'dag_cos', 'land', 'kust_km', 'hoogte_m')),
    ('+ stations', lambda n: n.startswith('st_')),
    ('+ HARMONIE: regen', lambda n: n.startswith(('h_regen', 'h_nat', 'h_leeftijd'))),
    ('+ HARMONIE: de lucht', lambda n: n.startswith('h_')),
]


# ---------------------------------------------------------------- gegevens
def days_of(year: str) -> list[str]:
    lo, hi = YEARS[year]
    return sorted(os.path.basename(p)[:8] for p in glob.glob(os.path.join(kk.out_dir(), '*.npz'))
                  if '.part.' not in p and lo <= os.path.basename(p)[:8] <= hi)   # een halve dag van een gestopte rekenaar telt niet


def load(days: list[str], frac: float, seed: int = SEED):
    """(X, namen, kolommen) van deze dagen, met per dag een vaste willekeurige fractie van de rijen."""
    xs, cols, names = [], {k: [] for k in kk.META + ('dag',)}, None
    for d in days:
        with np.load(os.path.join(kk.out_dir(), d + '.npz')) as z:
            n = len(z['t'])
            take = np.random.default_rng([seed, int(d)]).random(n) < frac if frac < 1 else np.ones(n, bool)
            names = [str(x) for x in z['namen']]
            xs.append(z['X'][take])
            for k in kk.META:
                cols[k].append(z[k][take] if k in z.files else np.zeros(int(take.sum()), np.int8))
            cols['dag'].append(np.full(int(take.sum()), int(d), np.int32))
    return np.concatenate(xs), names, {k: np.concatenate(v) for k, v in cols.items()}


def split_calib(day: np.ndarray) -> np.ndarray:
    """Elke tiende dag (op volgorde) apart voor het aantal bomen en de drempel."""
    uniq = np.unique(day)
    return np.isin(day, uniq[5::10])


# ---------------------------------------------------------------- tellen
def counts(fc: np.ndarray, ob: np.ndarray, w: np.ndarray) -> np.ndarray:
    return np.array([(w * (fc & ob)).sum(), (w * (~fc & ob)).sum(), (w * (fc & ~ob)).sum()])


def csi(c) -> float:
    return float(c[0] / max(c[0] + c[1] + c[2], 1e-12))


def fmt(c) -> str:
    h, m, f = c
    return f'{csi(c):5.3f} {h / max(h + m, 1e-12):5.2f} {f / max(h + f, 1e-12):5.2f} {(h + f) / max(h + m, 1e-12):5.2f}'


def bias_cut(score: np.ndarray, ob: np.ndarray, w: np.ndarray) -> float:
    """De drempel waarbij gewogen evenveel rijen nat verwacht worden als er nat waren."""
    ok = np.isfinite(score)
    score, ob, w = score[ok], ob[ok], w[ok]
    order = np.argsort(-score, kind='stable')
    cum = np.cumsum(w[order])
    k = int(np.searchsorted(cum, (w * ob).sum()))
    return float(score[order[min(k, len(order) - 1)]])


def score_table(methods: dict, cuts: dict, y: np.ndarray, w: np.ndarray, lead: np.ndarray, day: np.ndarray, thr: float):
    """Per methode: tellingen per minuten vooruit, en per dag over het late tijdvak (voor de bootstrap)."""
    ob = y >= thr
    late = (lead >= LATE[0]) & (lead <= LATE[1])
    days = np.unique(day)
    out = {}
    for name, score in methods.items():
        per_lead = {}
        fc = np.zeros(len(y), bool)
        for L in kk.LEADS:
            s = lead == L
            fc[s] = np.nan_to_num(score[s], nan=-1e9) >= cuts[name][L]
            per_lead[L] = counts(fc[s], ob[s], w[s])
        per_day = np.stack([counts(fc[late & (day == d)], ob[late & (day == d)], w[late & (day == d)]) for d in days])
        out[name] = (per_lead, per_day)
    return out


def boot_diff(per_day_a: np.ndarray, per_day_b: np.ndarray, n: int = 2000) -> tuple[float, float, float]:
    rng = np.random.default_rng(SEED)
    pick = rng.integers(0, len(per_day_a), (n, len(per_day_a)))
    a, b = per_day_a[pick].sum(1), per_day_b[pick].sum(1)
    d = a[:, 0] / a.sum(1) - b[:, 0] / b.sum(1)
    base = csi(per_day_a.sum(0)) - csi(per_day_b.sum(0))
    return base, float(np.percentile(d, 5)), float(np.percentile(d, 95))


def baselines(X, names, m, thr: float):
    col = lambda n: X[:, names.index(n)]  # noqa: E731
    v = col('venster_nat' if thr < 1 else 'venster_mm1')
    if thr >= 5:        # voor 5 mm/u is er geen venstergetal; het natte deel vanaf 1 mm/u is de dichtstbijzijnde maat
        v = col('venster_mm1')
    return {'alleen verplaatsen': col('r_bron'), 'venster (afgesteld)': v, 'venster 30 %': v, 'venster 40 %': v}


def fixed_cuts(thr: float) -> dict:
    return {'alleen verplaatsen': {L: thr for L in kk.LEADS}, 'venster 30 %': {L: 0.3 for L in kk.LEADS}, 'venster 40 %': {L: 0.4 for L in kk.LEADS}}


# ---------------------------------------------------------------- leren
def fit(Xa, ya, wa, calib, params: dict, cols: list[int]):
    import lightgbm as lgb
    model = lgb.LGBMClassifier(**COMMON, **params)
    model.fit(Xa[~calib][:, cols], ya[~calib], sample_weight=wa[~calib], eval_set=[(Xa[calib][:, cols], ya[calib])],
              eval_sample_weight=[wa[calib]], callbacks=[lgb.early_stopping(50, verbose=False)])
    return model


def predict(model, X, cols) -> np.ndarray:
    return model.booster_.predict(X[:, cols], num_iteration=model.best_iteration_)


def kruis(frac: float, groups: bool) -> None:
    """Stap 3 en 4. Per jaar apart: leren op de andere twee, scoren op dit jaar."""
    from sklearn.metrics import log_loss
    report = []
    log = lambda s='': (print(s, flush=True), report.append(s))  # noqa: E731
    all_days = {y: days_of(y) for y in YEARS}
    log(f'Fase C, kruisvalidatie ({dt.datetime.now():%d-%m-%Y %H:%M}). Dagen per jaar: ' + ', '.join(f'{y} {len(d)}' for y, d in all_days.items())
        + f'; per dag {100 * frac:.0f} % van de rijen.')
    results = {}       # (drempel, groep of instelling, jaar) -> score_table
    choice = {}
    for thr in (0.1, 1.0):
        loss = {k: [] for k in PARAMS}
        for year in YEARS:
            train_days = [d for y, ds in all_days.items() if y != year for d in ds]
            Xa, names, ma = load(train_days, frac)
            Xb, _, mb = load(all_days[year], frac)
            ya, yb = ma['y'] >= thr, mb['y'] >= thr
            wa, wb = ma['gewicht'].astype(np.float64), mb['gewicht'].astype(np.float64)
            calib = split_calib(ma['dag'])
            every = list(range(len(names)))
            base_a, base_b = baselines(Xa, names, ma, thr), baselines(Xb, names, mb, thr)
            cuts = fixed_cuts(thr)
            cuts['venster (afgesteld)'] = {L: bias_cut(base_a['venster (afgesteld)'][calib & (ma['minuten'] == L)], ya[calib & (ma['minuten'] == L)],
                                                      wa[calib & (ma['minuten'] == L)]) for L in kk.LEADS}
            methods = dict(base_b)
            for key, params in PARAMS.items():
                t0 = time.time()
                model = fit(Xa, ya, wa, calib, params, every)
                pa, pb = predict(model, Xa, every), predict(model, Xb, every)
                loss[key].append(log_loss(yb, np.clip(pb, 1e-6, 1 - 1e-6), sample_weight=wb))
                name = f'model {key}'
                cuts[name] = {L: bias_cut(pa[calib & (ma['minuten'] == L)], ya[calib & (ma['minuten'] == L)], wa[calib & (ma['minuten'] == L)]) for L in kk.LEADS}
                methods[name] = pb
                log(f'  {thr} mm/u, {year} apart, instelling {key}: {model.best_iteration_} bomen in {time.time() - t0:.0f} s, logloss {loss[key][-1]:.5f}')
                if key == 'A':
                    gain = model.booster_.feature_importance(importance_type='gain')
                    np.save(os.path.join(out_dir(), f'belang_{thr}_{year}.npy'), gain)
                    with open(os.path.join(out_dir(), 'namen.json'), 'w', encoding='utf-8') as fh:
                        json.dump(names, fh)
            results[(thr, 'alles', year)] = score_table(methods, cuts, yb, wb, mb['minuten'], mb['dag'], thr)
            del Xa, Xb
        choice[thr] = min(loss, key=lambda k: np.mean(loss[k]))
        log(f'  {thr} mm/u: gekozen instelling {choice[thr]} (gemiddelde logloss ' + ', '.join(f'{k} {np.mean(v):.5f}' for k, v in loss.items()) + ')')
    with open(os.path.join(out_dir(), 'instelling.json'), 'w', encoding='utf-8') as fh:
        json.dump({str(k): v for k, v in choice.items()}, fh)
    log()
    summarize(results, choice, log)
    if groups:
        ablation(all_days, min(frac, 0.2), choice, log)     # minder rijen: negen modellen per jaar en drempel
    with open(os.path.join(out_dir(), 'kruis.txt'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(report) + '\n')


def summarize(results, choice, log) -> None:
    for thr in (0.1, 1.0):
        chosen = f'model {choice[thr]}'
        log(f'=== {thr} mm/u: CSI trefkans vals-alarm verwacht/gemeten, per jaar dat het model niet zag ===')
        for year in YEARS:
            tab = results[(thr, 'alles', year)]
            log(f'  {year}, minuten vooruit: ' + ' '.join(f'{L:>6d}' for L in kk.LEADS) + f'   | {LATE[0]} tot {LATE[1]} min samen')
            for name, (per_lead, per_day) in tab.items():
                log(f'    {name:20s}' + ' '.join(f'{csi(per_lead[L]):6.3f}' for L in kk.LEADS) + f'   | {fmt(per_day.sum(0))}')
        log(f'  Alle drie de jaren samen, {LATE[0]} tot {LATE[1]} min: verschil in CSI met het afgestelde venster [90 %, bootstrap over dagen]')
        stack = {name: np.concatenate([results[(thr, 'alles', y)][name][1] for y in YEARS]) for name in results[(thr, 'alles', 'J1')]}
        for name in stack:
            b, lo, hi = boot_diff(stack[name], stack['venster (afgesteld)'])
            log(f'    {name:20s} CSI {csi(stack[name].sum(0)):.3f}   verschil {b:+.3f} [{lo:+.3f} {hi:+.3f}]' + ('   <- gekozen' if name == chosen else ''))
        log()


def ablation(all_days, frac, choice, log) -> None:
    """Stap 4: welke groepen ertoe doen. Per groep erbij een model met de gekozen instelling, steeds een jaar apart."""
    log('=== Stap 4: groepen kenmerken erbij, steeds een jaar apart; CSI 60 tot 120 min, en het verschil met het venster [90 %] ===')
    for thr in (0.1, 1.0):
        per_group = {label: [] for label, _ in GROUPS}
        vens = []
        for year in YEARS:
            train_days = [d for y, ds in all_days.items() if y != year for d in ds]
            Xa, names, ma = load(train_days, frac)
            Xb, _, mb = load(all_days[year], frac)
            ya, yb = ma['y'] >= thr, mb['y'] >= thr
            wa, wb = ma['gewicht'].astype(np.float64), mb['gewicht'].astype(np.float64)
            calib = split_calib(ma['dag'])
            base_a, base_b = baselines(Xa, names, ma, thr), baselines(Xb, names, mb, thr)
            cuts = {'venster (afgesteld)': {L: bias_cut(base_a['venster (afgesteld)'][calib & (ma['minuten'] == L)], ya[calib & (ma['minuten'] == L)],
                                                        wa[calib & (ma['minuten'] == L)]) for L in kk.LEADS}}
            methods = {'venster (afgesteld)': base_b['venster (afgesteld)']}
            used: list[int] = []
            for label, belongs in GROUPS:
                add = [i for i, n in enumerate(names) if belongs(n) and i not in used]
                used = used + add if label.startswith('+') else [i for i, n in enumerate(names) if belongs(n)]
                model = fit(Xa, ya, wa, calib, PARAMS[choice[thr]], used)
                pa, pb = predict(model, Xa, used), predict(model, Xb, used)
                cuts[label] = {L: bias_cut(pa[calib & (ma['minuten'] == L)], ya[calib & (ma['minuten'] == L)], wa[calib & (ma['minuten'] == L)]) for L in kk.LEADS}
                methods[label] = pb
                print(f'  {thr} mm/u, {year} apart: {label} ({len(used)} kenmerken, {model.best_iteration_} bomen)', flush=True)
            tab = score_table(methods, cuts, yb, wb, mb['minuten'], mb['dag'], thr)
            vens.append(tab['venster (afgesteld)'][1])
            for label, _ in GROUPS:
                per_group[label].append(tab[label][1])
            del Xa, Xb
        v = np.concatenate(vens)
        log(f'  {thr} mm/u: venster (afgesteld) CSI {csi(v.sum(0)):.3f}')
        prev = None
        for label, _ in GROUPS:
            g = np.concatenate(per_group[label])
            b, lo, hi = boot_diff(g, v)
            step = '' if prev is None else f'   stap erbij {boot_diff(g, prev)[0]:+.3f} [{boot_diff(g, prev)[1]:+.3f} {boot_diff(g, prev)[2]:+.3f}]'
            log(f'    {label:42s} CSI {csi(g.sum(0)):.3f}   tegen venster {b:+.3f} [{lo:+.3f} {hi:+.3f}]{step}')
            prev = g
        log()


# ---------------------------------------------------------------- eindmodellen
def model_path(tag: str, thr: float) -> str:
    return os.path.join(out_dir(), f'model_{tag}_{thr}.txt')


def train_final(frac: float, tag: str, years: list[str], only: list[float] | None = None, force: str | None = None) -> None:
    """Een model per drempel op deze jaren, met de drempel per minuten vooruit; tag 'eind' = alle drie, 'zonder_J1' enz."""
    import lightgbm as lgb  # noqa: F401
    choice = json.load(open(os.path.join(out_dir(), 'instelling.json'), encoding='utf-8')) if os.path.exists(os.path.join(out_dir(), 'instelling.json')) else {}
    days = [d for y in years for d in days_of(y)]
    X, names, m = load(days, frac)
    calib = split_calib(m['dag'])
    old = os.path.join(out_dir(), f'model_{tag}.json')
    meta = json.load(open(old, encoding='utf-8')) if only and os.path.exists(old) else {'drempels': {}, 'venster': {}, 'instelling': {}}
    meta.update({'jaren': years, 'dagen': len(days), 'rijen': int(len(X)), 'namen': names})
    meta.setdefault('instelling', {})
    for thr in only or THRESHOLDS:
        y, w = m['y'] >= thr, m['gewicht'].astype(np.float64)
        key = force or choice.get(str(thr), choice.get('1.0', 'A'))
        meta['instelling'][str(thr)] = key
        model = fit(X, y, w, calib, PARAMS[key], list(range(len(names))))
        p = predict(model, X, list(range(len(names))))
        model.booster_.save_model(model_path(tag, thr), num_iteration=model.best_iteration_)
        meta['drempels'][str(thr)] = {str(L): bias_cut(p[calib & (m['minuten'] == L)], y[calib & (m['minuten'] == L)], w[calib & (m['minuten'] == L)]) for L in kk.LEADS}
        v = baselines(X, names, m, thr)['venster (afgesteld)']
        meta['venster'][str(thr)] = {str(L): bias_cut(v[calib & (m['minuten'] == L)], y[calib & (m['minuten'] == L)], w[calib & (m['minuten'] == L)]) for L in kk.LEADS}
        print(f'{tag}: {thr} mm/u, instelling {key}, {model.best_iteration_} bomen', flush=True)
    with open(os.path.join(out_dir(), f'model_{tag}.json'), 'w', encoding='utf-8') as fh:
        json.dump(meta, fh)


def load_final(tag: str):
    import lightgbm as lgb
    meta = json.load(open(os.path.join(out_dir(), f'model_{tag}.json'), encoding='utf-8'))
    return {thr: lgb.Booster(model_file=model_path(tag, thr)) for thr in THRESHOLDS}, meta


# ---------------------------------------------------------------- stap 5: de kaart
def map_issue(args):
    """De kaart van het model voor één uitgifte op alle cellen in Nederland, naast alleen verplaatsen en het venster."""
    t, tag, series = args
    from nowcast_eigen import fss_bin   # noqa: E402
    boosters, meta = load_final(tag)
    rad, har, eth, st = nk.Radar(keep=2), kk.Harmonie(series), nk.Hoogte(keep=2), kk.Stations()
    nl = nk.netherlands()
    rr, cc = np.nonzero(nl)
    res = kk.issue_rows(t, rad, har, None, 0, 0, points=(rr, cc), eth=eth, st=st)
    if res is None:
        return None
    f, cols, _, _ = res
    names = meta['namen']
    X = np.stack([f[n].ravel() for n in names], 1).astype(np.float32)
    lead = cols['minuten'].ravel()
    y = cols['y'].ravel()
    out = {}
    for L in (30, 60, 90, 120):
        s = lead == L
        truth = np.full(nl.shape, np.nan, np.float32)
        truth[rr, cc] = y[s]
        valid = np.isfinite(truth)
        if valid.sum() < 0.8 * nl.sum():
            continue
        fields = {'verplaatst': None, 'venster': None, 'model': None}
        row = {}
        for thr in THRESHOLDS:
            ob = (np.nan_to_num(truth) >= thr) & valid
            moved = np.zeros(nl.shape, bool)
            moved[rr, cc] = np.nan_to_num(f['r_bron'].ravel()[s]) >= thr
            vv = f['venster_nat' if thr < 1 else 'venster_mm1'].ravel()[s]
            win = np.zeros(nl.shape, bool)
            win[rr, cc] = np.nan_to_num(vv, nan=-1) >= meta['venster'][str(thr)][str(L)]
            p = boosters[thr].predict(X[s])
            mod = np.zeros(nl.shape, bool)
            mod[rr, cc] = p >= meta['drempels'][str(thr)][str(L)]
            # voor 5 mm/u bestaat geen venstergetal: daar alleen verplaatsen en het model
            for name, fc in (('verplaatst', moved), ('venster', win), ('model', mod)) if thr < 5 else (('verplaatst', moved), ('model', mod)):
                fc = fc & valid
                row[(name, thr)] = (fss_bin(fc.astype(np.float64), ob.astype(np.float64)), float(fc.sum()))
            row[('gemeten', thr)] = (None, float(ob.sum()))
        out[L] = row
    return t, out


def kaart(n_days: int, workers: int, tag_of_year: dict) -> None:
    """Stap 5: per jaar de kaart van het model dat dat jaar niet zag, op de natste dagen, elke drie uur."""
    from concurrent.futures import ProcessPoolExecutor
    jobs = []
    for year in YEARS:
        days = days_of(year)
        wet = []
        for d in days:
            with np.load(os.path.join(kk.out_dir(), d + '.npz')) as z:
                wet.append((float(np.average(z['y'] >= 0.1, weights=z['gewicht'])), d))
        rng = np.random.default_rng(SEED)
        chosen = sorted(d for _, d in sorted(wet, reverse=True)[:3 * n_days])
        chosen = sorted(rng.choice(chosen, n_days, replace=False))       # uit de natste dagen, willekeurig
        for d in chosen:
            day = dt.datetime.strptime(d, '%Y%m%d').date()
            for k in range(0, 24, 3):
                jobs.append((kk.day_issues(day)[k], tag_of_year[year], 'herberekening'))
    print(f'{len(jobs)} uitgiften', flush=True)
    sums = {}
    done = 0
    with ProcessPoolExecutor(workers) as ex:
        for res in ex.map(map_issue, jobs, chunksize=2):
            if res is None:
                continue
            done += 1
            for L, row in res[1].items():
                for key, (fss, area) in row.items():
                    s = sums.setdefault((L,) + key, [np.zeros((4, 3)), 0.0])
                    if fss is not None:
                        s[0] += fss
                    s[1] += area
    lines = [f'Fase C, stap 5: de kaart ({done} uitgiften in Nederland, elke drie uur op {n_days} natte dagen per jaar; per jaar het model dat dat jaar niet zag)',
             'FSS per schaal (1, 5, 15, 45 km) en nat oppervlak gedeeld door gemeten']
    for thr in THRESHOLDS:
        lines.append(f'  {thr} mm/u')
        for L in (30, 60, 90, 120):
            if (L, 'gemeten', thr) not in sums:
                continue
            g = sums[(L, 'gemeten', thr)][1]
            parts = []
            for name in ('verplaatst', 'venster', 'model') if thr < 5 else ('verplaatst', 'model'):
                fs, area = sums[(L, name, thr)]
                val = 1 - fs[:, 0] / np.maximum(fs[:, 1] + fs[:, 2], 1e-12)
                parts.append(f'{name} FSS ' + '/'.join(f'{v:.2f}' for v in val) + f' opp {area / max(g, 1):.2f}')
            lines.append(f'    {L:3d} min: ' + ' | '.join(parts))
    text = '\n'.join(lines)
    print(text)
    with open(os.path.join(out_dir(), 'kaart.txt'), 'w', encoding='utf-8') as fh:
        fh.write(text + '\n')


# ---------------------------------------------------------------- stap 6: 2026 naast het KNMI
def stations_day(args):
    day_iso, tag = args
    import meet_nowcast as mn
    boosters, meta = load_final(tag)
    s = np.load(os.path.join(mn.out_dir(), day_iso + '.npz'))
    common = mn.Common(mn.BLEND_LAT, mn.BLEND_LON, nk.radar_grid())
    cells = [common.cell(float(a), float(b)) for a, b in zip(s['station_lat'], s['station_lon'])]
    pr = np.array([common.rows[j, i] for j, i in cells])
    pc = np.array([common.cols[j, i] for j, i in cells])
    rad, har, eth, st = nk.Radar(keep=2), kk.Harmonie('p1'), nk.Hoogte(keep=2), kk.Stations()
    sl = list(s['leads'])
    li_s = [sl.index(L) for L in kk.LEADS]
    rows = []
    for k, t in enumerate(s['issues']):
        if not s['ok'][k]:
            continue
        res = kk.issue_rows(int(t), rad, har, None, 0, 0, points=(pr, pc), eth=eth, st=st)
        if res is None:
            continue
        f, cols, _, _ = res
        X = np.stack([f[n].ravel() for n in meta['namen']], 1).astype(np.float32)
        lead = cols['minuten'].ravel()
        pred = {thr: boosters[thr].predict(X) for thr in (0.1, 1.0)}
        ob = s['o_pt'][k][li_s]                       # (minuten, station): de radar zoals de steekproef hem mat
        knmi = s['f_pt'][k][li_s]
        mean = np.nanmean(s['b_pt'][k], 0)[li_s]
        member = s['b_pt'][k][0][li_s]
        for li, L in enumerate(kk.LEADS):
            sel = lead == L
            row = {'dag': day_iso, 't': int(t), 'L': L, 'ob': ob[li], 'knmi': knmi[li], 'gemidd': mean[li], 'lid': member[li],
                   'verplaatst': f['r_bron'].ravel()[sel], 'venster_nat': f['venster_nat'].ravel()[sel], 'venster_mm1': f['venster_mm1'].ravel()[sel],
                   'p0.1': pred[0.1][sel], 'p1.0': pred[1.0][sel]}
            rows.append(row)
    return rows


def stations2026(tag: str, workers: int) -> None:
    """Stap 6: de 50 kiesdagen van 2026 (januari tot en met mei), op de 52 stations van de steekproef, naast de nowcast en
    de menging van het KNMI. De HARMONIE is hier de run van elk uur; het model leerde op de herberekening."""
    import csv
    from concurrent.futures import ProcessPoolExecutor
    import meet_nowcast as mn
    sample = [r for r in csv.DictReader(open(mn.SAMPLE, encoding='utf-8')) if r['deel'] == 'keuze']
    assert all(r['dag'] < '2026-06-01' for r in sample)
    days = [r['dag'] for r in sample if os.path.exists(os.path.join(mn.out_dir(), r['dag'] + '.npz'))]
    soort = {r['dag']: r['soort'] for r in sample}
    _, meta = load_final(tag)
    rows = []
    with ProcessPoolExecutor(workers) as ex:
        for part in ex.map(stations_day, [(d, tag) for d in days]):
            rows += part
            print(f'  {len(rows)} rijen', flush=True)
    keys = ('ob', 'knmi', 'gemidd', 'lid', 'verplaatst', 'venster_nat', 'venster_mm1', 'p0.1', 'p1.0')
    np.savez_compressed(os.path.join(out_dir(), 'stations2026.npz'), dag=np.array([r['dag'] for r in rows]), t=np.array([r['t'] for r in rows]),
                        L=np.array([r['L'] for r in rows]), **{k.replace('.', '_'): np.stack([r[k] for r in rows]).astype(np.float32) for k in keys})
    lines = [f'Fase C, stap 6: de kiesdagen van 2026 ({len(days)} dagen) op de stations van de steekproef. Waarheid: de radar zoals de steekproef hem mat (zonder opschonen).']
    for thr in (0.1, 1.0):
        lines.append(f'  {thr} mm/u: CSI per minuten vooruit; daarna {LATE[0]} tot {LATE[1]} min samen (CSI trefkans vals-alarm verwacht/gemeten) en het verschil met het afgestelde venster [90 %]')
        names = ['KNMI-nowcast', 'KNMI-menging, gemiddelde', 'KNMI-menging, één lid', 'alleen verplaatsen', 'venster (afgesteld)', 'model']
        per_lead = {n: {L: np.zeros(3) for L in kk.LEADS} for n in names}
        per_day = {n: {} for n in names}
        for r in rows:
            ob = np.nan_to_num(r['ob'], nan=-1) >= thr
            good = np.isfinite(r['ob']) & np.isfinite(r['knmi']) & np.isfinite(r['gemidd']) & np.isfinite(r['verplaatst'])
            vv = r['venster_nat' if thr < 1 else 'venster_mm1']
            fc = {'KNMI-nowcast': r['knmi'] >= thr, 'KNMI-menging, gemiddelde': r['gemidd'] >= thr, 'KNMI-menging, één lid': r['lid'] >= thr,
                  'alleen verplaatsen': np.nan_to_num(r['verplaatst']) >= thr,
                  'venster (afgesteld)': np.nan_to_num(vv, nan=-1) >= meta['venster'][str(thr)][str(r['L'])],
                  'model': r[f'p{thr}'] >= meta['drempels'][str(thr)][str(r['L'])]}
            w = good.astype(np.float64)
            for n in names:
                c = counts(fc[n], ob, w)
                per_lead[n][r['L']] += c
                if LATE[0] <= r['L'] <= LATE[1]:
                    per_day[n][r['dag']] = per_day[n].get(r['dag'], np.zeros(3)) + c
        order = sorted(per_day['model'])
        for n in names:
            pdn = np.stack([per_day[n][d] for d in order])
            b, lo, hi = boot_diff(pdn, np.stack([per_day['venster (afgesteld)'][d] for d in order]))
            lines.append(f'    {n:26s}' + ' '.join(f'{csi(per_lead[n][L]):6.3f}' for L in kk.LEADS) + f'   | {fmt(pdn.sum(0))} | {b:+.3f} [{lo:+.3f} {hi:+.3f}]')
        for kind in ('buiig', 'aaneengesloten'):
            sel = [d for d in order if soort[d] == kind]
            if not sel:
                continue
            lines.append(f'      {kind} ({len(sel)} dagen), {LATE[0]} tot {LATE[1]} min: ' + ', '.join(
                f'{n} {csi(np.stack([per_day[n][d] for d in sel]).sum(0)):.3f}' for n in names))
    text = '\n'.join(lines)
    print(text)
    with open(os.path.join(out_dir(), 'stations2026.txt'), 'w', encoding='utf-8') as fh:
        fh.write(text + '\n')


def drempel2026() -> None:
    """De drempels van het model en van het venster opnieuw afstellen op de kiesdagen van 2026 (stations), zo dat er
    evenveel regen verwacht wordt als er viel. Het model zelf verandert niet. Om te zien of dat niet toevallig goed
    uitpakt: afstellen op de even dagen en kijken op de oneven, en omgekeerd."""
    z = np.load(os.path.join(out_dir(), 'stations2026.npz'))
    _, meta = load_final('eind')
    dag, lead = z['dag'], z['L']
    days = np.unique(dag)
    half = np.isin(dag, days[::2])
    good = np.isfinite(z['ob']) & np.isfinite(z['knmi']) & np.isfinite(z['gemidd']) & np.isfinite(z['verplaatst'])
    late = (lead >= LATE[0]) & (lead <= LATE[1])
    new = {'model': {}, 'venster': {}}
    lines = [f'Drempels opnieuw afgesteld op de {len(days)} kiesdagen van 2026 (stations). CSI en verwacht/gemeten na {LATE[0]} tot {LATE[1]} min.']
    for thr in (0.1, 1.0):
        ob = np.nan_to_num(z['ob'], nan=-1) >= thr
        score = {'model': z[f'p{thr}'.replace('.', '_')], 'venster': np.nan_to_num(z['venster_nat' if thr < 1 else 'venster_mm1'], nan=-1)}
        old = {'model': meta['drempels'][str(thr)], 'venster': meta['venster'][str(thr)]}
        for name in ('model', 'venster'):
            def cuts(sel):
                return {L: bias_cut(score[name][sel & (lead == L)].ravel(), ob[sel & (lead == L)].ravel(), good[sel & (lead == L)].ravel().astype(np.float64)) for L in kk.LEADS}
            def tally(cut, sel):
                c = np.zeros(3)
                for L in kk.LEADS:
                    if LATE[0] <= L <= LATE[1]:
                        m = sel & (lead == L)
                        c += counts((score[name][m] >= cut[L]).ravel(), ob[m].ravel(), good[m].ravel().astype(np.float64))
                return c
            everything = np.ones(len(dag), bool)
            before = tally({L: old[name][str(L)] for L in kk.LEADS}, everything)
            cross = tally(cuts(half), ~half) + tally(cuts(~half), half)
            new[name][str(thr)] = {str(L): v for L, v in cuts(everything).items()}
            lines.append(f'  {thr} mm/u, {name:8s}: oude drempel {fmt(before)} | afgesteld op de ene helft van de dagen, gescoord op de andere {fmt(cross)}')
            lines.append('      drempel per minuten vooruit, oud -> nieuw: ' + ', '.join(f'{L}: {old[name][str(L)]:.2f} -> {new[name][str(thr)][str(L)]:.2f}' for L in kk.LEADS))
    with open(os.path.join(out_dir(), 'drempels_2026.json'), 'w', encoding='utf-8') as fh:
        json.dump(new, fh)
    text = '\n'.join(lines)
    print(text)
    with open(os.path.join(out_dir(), 'drempel2026.txt'), 'w', encoding='utf-8') as fh:
        fh.write(text + '\n')


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('wat', choices=['kruis', 'eind', 'kaart', 'stations2026', 'drempel2026'])
    ap.add_argument('--deel', type=float, default=0.35, help='deel van de rijen per dag om van te leren')
    ap.add_argument('--zonder-groepen', action='store_true')
    ap.add_argument('--dagen', type=int, default=20)
    ap.add_argument('--processen', type=int, default=3)
    ap.add_argument('--drempel', type=float, help='eind: alleen dit model opnieuw')
    ap.add_argument('--instelling', choices=list(PARAMS), help='eind: deze instelling in plaats van de gekozen')
    a = ap.parse_args()
    if a.wat == 'kruis':
        kruis(a.deel, not a.zonder_groepen)
    elif a.wat == 'eind' and a.drempel:
        train_final(a.deel, 'eind', list(YEARS), [a.drempel], a.instelling)
    elif a.wat == 'eind':
        train_final(a.deel, 'eind', list(YEARS))
        for y in YEARS:
            train_final(a.deel, f'zonder_{y}', [x for x in YEARS if x != y])
    elif a.wat == 'drempel2026':
        drempel2026()
    elif a.wat == 'kaart':
        kaart(a.dagen, a.processen, {y: f'zonder_{y}' for y in YEARS})
    else:
        stations2026('eind', a.processen)


if __name__ == '__main__':
    main()
