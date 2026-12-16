"""Een eerste model op de kenmerken (het begin van fase C), bedoeld als proef van de hele keten: leert het iets, lekt er
niets, en welke groepen kenmerken gebruikt het.

    python backend/tools/nowcast_model.py proef --leer 202106 --controle 202107

Dit is geen uitkomst van het onderzoek. Twee maanden uit één zomer zijn te weinig om iets over winst te zeggen, en
juli 2021 is hier alleen een stel dagen dat het model niet gezien heeft; de toetsperiode van de steekproef (vanaf juni
2026) blijft dicht.

Wat het doet. Een LightGBM-model per drempel (regen vanaf 0,1 en vanaf 1 mm/u) op de dagen van `--leer`; de laatste
zes dagen daarvan zijn apart gehouden om te bepalen hoeveel bomen genoeg is. Het model geeft een getal tussen 0 en 1.
Daar wordt per aantal minuten vooruit een drempel op gezet zo dat er op de leerdagen evenveel regen verwacht wordt als
er viel (plan, hoofdstuk 4.2). Op de dagen van `--controle` wordt dat vergeleken met alleen verplaatsen (het kenmerk
r_bron) en met een drempel op het natte deel binnen 10 km van het bronpunt, op dezelfde manier afgesteld. Alle
tellingen zijn gewogen met het gewicht van de rij; de onzekerheid komt uit hele dagen."""
from __future__ import annotations

import argparse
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

def earlier(n: str) -> bool:
    """Een kenmerk van 15, 30, 60 of 120 minuten geleden."""
    return re.search(r'_m(15|30|60|120)$', n) is not None


GROUPS = [
    ('radar: regen rond het bronpunt en de plek', lambda n: n in ('minuten', 'bron_afstand_km') or (n.startswith(('r_', 'p_')) and not earlier(n))),
    ('+ de bui en de kern', lambda n: n.startswith(('bui_', 'kern_', 'buien_', 'kernen_', 'nl_')) and not earlier(n) and n != 'bui_leeftijd_min'),
    ('+ hoe het veranderde (meebewegend)', lambda n: (earlier(n) and not n.startswith(('h_', 'hoogte', 'd_hoogte', 'verplaatsen'))) or n.startswith(('dd_', 'groei_')) or n == 'bui_leeftijd_min'),
    ('+ beweging en hoe goed verplaatsen werkte', lambda n: n.startswith(('bew_', 'verplaatsen_'))),
    ('+ de hoogte van de bui', lambda n: n.startswith(('hoogte_', 'hoog_', 'd_hoogte')) and n != 'hoogte_m'),
    ('+ tijd en plek', lambda n: n in ('zon_uur_sin', 'zon_uur_cos', 'dag_sin', 'dag_cos', 'land', 'kust_km', 'hoogte_m')),
    ('+ HARMONIE: regen', lambda n: n.startswith(('h_regen', 'h_nat', 'h_leeftijd'))),
    ('+ HARMONIE: de lucht', lambda n: n.startswith('h_')),
]


def counts(fc: np.ndarray, ob: np.ndarray, w: np.ndarray) -> np.ndarray:
    return np.array([(w * (fc & ob)).sum(), (w * (~fc & ob)).sum(), (w * (fc & ~ob)).sum()])


def csi(c) -> float:
    return float(c[0] / max(c[0] + c[1] + c[2], 1e-9))


def line(c) -> str:
    h, m, f = c
    return f'{csi(c):5.2f} {h / max(h + m, 1e-9):5.2f} {f / max(h + f, 1e-9):5.2f} {(h + f) / max(h + m, 1e-9):5.2f}'


def bias_threshold(score: np.ndarray, ob: np.ndarray, w: np.ndarray) -> float:
    """De drempel waarbij (gewogen) evenveel rijen nat verwacht worden als er nat waren."""
    order = np.argsort(-score)
    cum = np.cumsum(w[order])
    k = int(np.searchsorted(cum, (w * ob).sum()))
    return float(score[order[min(k, len(order) - 1)]])


def proef(train_keys: list[str], test_keys: list[str]) -> None:
    import lightgbm as lgb
    from sklearn.metrics import roc_auc_score
    Xa, names, ma = kk.load(train_keys)
    Xb, _, mb = kk.load(test_keys)
    day_a = np.array([nk.radar_day(int(t)).toordinal() for t in ma['t']])
    day_b = np.array([nk.radar_day(int(t)).toordinal() for t in mb['t']])
    days_a = np.unique(day_a)
    hold = np.isin(day_a, days_a[-6:])
    print(f'leren: {len(Xa)} rijen op {len(days_a)} dagen (waarvan 6 dagen apart voor het aantal bomen); controle: {len(Xb)} rijen op {len(np.unique(day_b))} dagen; '
          f'{len(names)} kenmerken')
    leads = kk.LEADS
    rng = np.random.default_rng(20261215)
    test_days = np.unique(day_b)
    pick = rng.integers(0, len(test_days), (1000, len(test_days)))
    for thr in (0.1, 1.0):
        ya, yb = ma['y'] >= thr, mb['y'] >= thr
        wa, wb = ma['gewicht'].astype(np.float64), mb['gewicht'].astype(np.float64)
        print(f'\n=== regen vanaf {thr} mm/u: gewogen {100 * np.average(yb, weights=wb):.1f} % van de controlerijen is nat ===')
        results = {}

        def evaluate(label: str, score_a: np.ndarray, score_b: np.ndarray, fixed: float | None = None) -> None:
            per_lead, per_day = [], np.zeros((len(test_days), len(leads), 3))
            for li, lead in enumerate(leads):
                sa, sb = ma['minuten'] == lead, mb['minuten'] == lead
                cut = fixed if fixed is not None else bias_threshold(score_a[sa], ya[sa], wa[sa])
                fc = score_b >= cut
                per_lead.append(counts(fc[sb], yb[sb], wb[sb]))
                for di, d in enumerate(test_days):
                    s = sb & (day_b == d)
                    per_day[di, li] = counts(fc[s], yb[s], wb[s])
            results[label] = (np.array(per_lead), per_day)

        col = lambda X, n: np.nan_to_num(X[:, names.index(n)])  # noqa: E731
        evaluate('alleen verplaatsen', col(Xa, 'r_bron'), col(Xb, 'r_bron'), fixed=thr)
        evaluate('nat deel binnen 10 km', col(Xa, 'r_nat10' if thr < 1 else 'r_mm1_10'), col(Xb, 'r_nat10' if thr < 1 else 'r_mm1_10'))
        used: list[int] = []
        importance = None
        for label, belongs in GROUPS:
            add = [i for i, n in enumerate(names) if belongs(n) and i not in used]
            used = used + add if label.startswith('+') else [i for i, n in enumerate(names) if belongs(n)]
            t0 = time.time()
            model = lgb.LGBMClassifier(n_estimators=600, learning_rate=0.05, num_leaves=63, min_child_samples=200, subsample=0.8, subsample_freq=1,
                                       colsample_bytree=0.8, reg_lambda=5.0, verbose=-1, n_jobs=6)
            model.fit(Xa[~hold][:, used], ya[~hold], sample_weight=wa[~hold], eval_set=[(Xa[hold][:, used], ya[hold])], eval_sample_weight=[wa[hold]],
                      callbacks=[lgb.early_stopping(30, verbose=False)])
            pa, pb = model.predict_proba(Xa[:, used])[:, 1], model.predict_proba(Xb[:, used])[:, 1]
            evaluate(label, pa, pb)
            auc = roc_auc_score(yb, pb, sample_weight=wb)
            brier = float(np.average((pb - yb) ** 2, weights=wb))
            print(f'  getraind: {label:44s} {len(used):3d} kenmerken, {model.best_iteration_:3d} bomen, {time.time() - t0:4.0f} s; AUC {auc:.3f}, Brier {brier:.4f}')
            importance = (model, [names[i] for i in used])
            last_used = used
        print(f'\n  CSI per aantal minuten vooruit (controledagen), dan gemiddeld over 75 tot 120 min: CSI trefkans vals-alarm verwacht/gemeten, en het verschil met alleen verplaatsen [90 %]')
        print('  ' + ' ' * 46 + ''.join(f'{m:>6d}' for m in leads))
        base_day = results['alleen verplaatsen'][1]
        late = [i for i, m in enumerate(leads) if m >= 75]
        for label, (per_lead, per_day) in results.items():
            tot = per_lead[late].sum(0)
            boot = per_day[pick][:, :, late].sum((1, 2))
            base = base_day[pick][:, :, late].sum((1, 2))
            dlt = boot[:, 0] / np.maximum(boot.sum(1), 1e-9) - base[:, 0] / np.maximum(base.sum(1), 1e-9)
            print(f'  {label:46s}' + ''.join(f'{csi(c):6.2f}' for c in per_lead) + f'   | {line(tot)} | {csi(tot) - csi(base_day[:, late].sum((0, 1))):+.3f} [{np.percentile(dlt, 5):+.3f} {np.percentile(dlt, 95):+.3f}]')
        model, cols = importance
        part = np.ascontiguousarray(Xb[:200_000][:, last_used])
        t0 = time.time()
        model.booster_.predict(part, num_threads=1)
        print(f'\n  rekentijd van het volledige model: {len(part) / (time.time() - t0) / 1000:.0f} duizend rijen per seconde op één kern ({model.best_iteration_} bomen)')
        gain = model.booster_.feature_importance(importance_type='gain')
        top = sorted(zip(gain / gain.sum(), cols), reverse=True)[:20]
        print('\n  waar het volledige model het meest op leunt (aandeel in de winst van de bomen):')
        print('  ' + ', '.join(f'{n} {100 * g:.1f}%' for g, n in top))
        by_group = {}
        for g, n in zip(gain / gain.sum(), cols):
            key = next(label for label, belongs in GROUPS[1:] if belongs(n))
            by_group[key] = by_group.get(key, 0) + g
        print('  per groep: ' + '; '.join(f'{k.lstrip("+ ")} {100 * v:.0f}%' for k, v in by_group.items()))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('wat', choices=['proef'])
    ap.add_argument('--leer', nargs='+', default=['202106'])
    ap.add_argument('--controle', nargs='+', default=['202107'])
    a = ap.parse_args()
    for k in a.leer + a.controle:      # de toetsperiode van de steekproef (vanaf juni 2026) blijft dicht
        if k[:4] > '2026' or (k[:4] == '2026' and (len(k) < 6 or k[4:6] >= '06')):
            sys.exit(f'{k} valt in de toetsperiode (vanaf juni 2026); die blijft dicht tot de lat vastligt.')
    proef(a.leer, a.controle)


if __name__ == '__main__':
    main()
