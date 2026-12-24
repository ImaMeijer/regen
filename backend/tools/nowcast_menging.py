"""De menging van beslisbomen en netwerk vastzetten, alleen op de trainingsjaren (24 december 2026).

    vanuit backend:  python -I tools/nowcast_menging.py

Uit wat er al is, zonder opnieuw te leren:
- De beslisbomen: model_r4_finale (alle drie de jaren), het model van lat2.md.
- Het netwerk: het gemiddelde (in logit) van de drie netwerken uit netwerk35. Elk leerde op twee van de drie jaren.
- Menging: a * logit(netwerk) + (1 - a) * logit(bomen).

Het gewicht a en de drempels komen uit de voorspellingen op het jaar dat het model niet zag (zonder_J1 op J1, enz.), de
drie jaren samen. a: de hoogste CSI na 60 tot 120 minuten. Drempels: per minuten vooruit zo dat evenveel nat verwacht
wordt als er nat was, zoals bij de beslisbomen. De gewone waarde per klasse is de middelste gemeten regen in die klasse.
Uitkomst: <data>/onderzoek/live/menging.json, met de controlegetallen van alle modelbestanden. 2026 komt hier niet voor."""
import datetime as dt
import hashlib
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ['REGEN_NETWERK'] = 'netwerk35'
import nowcast_fasec as fc  # noqa: E402
import nowcast_netwerk as nn  # noqa: E402

LEADS = (15, 30, 45, 60, 75, 90, 105, 120)


def sha(path: str) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for block in iter(lambda: fh.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def middle(y, w) -> float:
    o = np.argsort(y)
    c = np.cumsum(w[o])
    return float(y[o][np.searchsorted(c, c[-1] / 2)])


def main() -> None:
    z = np.load(os.path.join(nn.root(), 'rijen.npz'))
    bz = np.load(os.path.join(nn.root(), 'bomen.npz'))
    vs = [np.load(os.path.join(nn.root(), f'voorspelling_{t}.npz')) for t in nn.YEARS]
    ix = np.concatenate([v['rijen'] for v in vs])
    y, w, lead, day = z['y'][ix], z['gewicht'][ix].astype(np.float64), z['minuten'][ix], z['dag'][ix]
    good = np.isfinite(y)
    late = good & (lead >= 60)
    out = {'gemaakt': dt.datetime.now().isoformat(timespec='minutes'), 'gewicht_netwerk': {}, 'drempels': {}, 'gewone_mmu': {}, 'csi': {}}
    for thr in nn.THR:
        k = 'p' + str(thr).replace('.', '_')
        ob = np.nan_to_num(y, nan=-1) >= thr
        lb, ln = nn.logit(bz[k][ix]), nn.logit(np.concatenate([v[k] for v in vs]))

        def score(s, leads=LEADS[3:]):
            f = np.zeros(len(ix), bool)
            cuts = {}
            for L in leads:
                m = good & (lead == L)
                cuts[L] = float(nn.bias_cut(s[m], ob[m], w[m]))
                f[m] = s[m] >= cuts[L]
            return nn.csi(nn.counts(f[late], ob[late], w[late])), cuts, f
        res = {round(float(a), 1): score(a * ln + (1 - a) * lb)[0] for a in np.linspace(0, 1, 11)}
        a = max(res, key=res.get)
        _, cuts, f = score(a * ln + (1 - a) * lb, LEADS)
        _, _, f0 = score(lb, LEADS)
        days = np.unique(day[late])
        d, lo, hi = nn.boot(nn.per_day(days, day[late], f[late], ob[late], w[late]), nn.per_day(days, day[late], f0[late], ob[late], w[late]))
        out['gewicht_netwerk'][str(thr)] = a
        out['drempels'][str(thr)] = {str(L): 1 / (1 + float(np.exp(-c))) for L, c in cuts.items()}
        out['csi'][str(thr)] = {'bomen': res[0.0], 'netwerk': res[1.0], 'menging': res[a], 'winst': [d, lo, hi], 'per_gewicht': res}
        print(f'{thr} mm/u: gewicht netwerk {a}; CSI bomen {res[0.0]:.4f}, netwerk {res[1.0]:.4f}, menging {res[a]:.4f}; '
              f'winst {d:+.4f} [{lo:+.4f} {hi:+.4f}]; per gewicht ' + ' '.join(f'{v:.4f}' for v in res.values()), flush=True)
    for name, lo_, hi_ in (('licht', 0.1, 1.0), ('vanaf1', 1.0, 1e9)):
        m = good & (y >= lo_) & (y < hi_) & (lead >= 30)
        out['gewone_mmu'][name] = round(middle(y[m], w[m]), 2)
    print('gewone waarde per klasse (mm/u):', out['gewone_mmu'])
    files = [os.path.join(fc.out_dir(), n) for n in ('model_r4_finale.json', 'model_r4_finale_0.1.txt', 'model_r4_finale_1.0.txt')]
    files += [os.path.join(nn.root(), n.format(t)) for t in nn.YEARS for n in ('netwerk_zonder_{}.pt', 'schaal_{}.npz')] + [os.path.join(nn.root(), 'opzet.json')]
    out['bestanden'] = {os.path.basename(f): sha(f) for f in files}
    target = os.path.join(fc.nk.na.settings().data_dir, 'onderzoek', 'live', 'menging.json')
    if os.path.exists(target):
        raise SystemExit(f'{target} bestaat al: de menging ligt vast en wordt niet overschreven.')
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, 'w', encoding='utf-8') as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    print('vastgezet:', target, sha(target))


if __name__ == '__main__':
    main()
