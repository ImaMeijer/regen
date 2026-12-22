"""Stap N1 en N2 van het neurale netwerk (voorstel van 20 december 2026, bevestigd door Ima dezelfde avond).

De vraag van moment A: komt een klein netwerk dat de radarbeelden zelf ziet, in de buurt van de beslisbomen? En ziet
het iets wat de beslisbomen missen?

N1, de leerdata. Dezelfde rijen als de beslisbomen (een plek, een uitgifte, een aantal minuten vooruit), uit de
kenmerken van versie 3 van de drie trainingsjaren, een vast deel per dag (dezelfde trekking als nowcast_fasec.load).
Per rij zes uitsneden van 32 x 32 cellen van 2 km (64 km breed):
  0-3  de radar nu, 15, 30 en 60 minuten terug, meebewegend: steeds rond het stukje lucht dat op het doeltijdstip boven
       de plek is. Het bronpunt komt uit de beweging bij het bronpunt (bew_oost_kmu, bew_zuid_kmu): bronpunt = plek min
       beweging maal tijd. Nagerekend op een dag van 2021: de helft binnen 0,5 km van het bronpunt van de kenmerken,
       9 op de 10 binnen 5,5 km.
  4    de radar nu, rond de plek zelf (niet meebewegend)
  5    de hoogte van de buien nu, rond het bronpunt (het hoogste van 2 x 2 km)
Regen als log2(1 + mm/u) maal 64 (1 mm/u = 64, 14 mm/u en meer = 255), hoogte in km maal 14. Geen meting = 0.
Daarnaast per rij een paar getallen (SCAL): minuten vooruit, de verplaatsing, tijd van de dag en het jaar, de plek, en
HARMONIE (alle h_-kenmerken). En de kolommen van de beslisbomen, om die op precies dezelfde rijen te laten rekenen.

N2, het netwerk. Een klein convolutienetwerk (±100.000 gewichten) met twee uitkomsten: de kans op 0,1 en 1 mm/u. Het
leert op twee trainingsjaren en wordt beoordeeld op het derde, net als de beslisbomen (`r4_finale_zonder_J*`). Op dat
derde jaar, steeds na 60 tot 120 minuten: de raakscore bij gelijke verwacht/gemeten (de drempel per minuten vooruit zo
dat evenveel nat verwacht wordt als er nat was, voor elke methode op dezelfde manier), de Brier-score en de log-loss.
En een menging van netwerk en beslisbomen, met het gewicht gekozen op de ene helft van de dagen en geteld op de andere
(en omgekeerd): wint die, dan ziet het netwerk iets wat de beslisbomen missen.

    vanuit backend:
    python -I tools/nowcast_netwerk.py leerdata [--deel 0.10] [--processen 3]   # N1: per dag naar <data>/onderzoek/netwerk/dagen
    python -I tools/nowcast_netwerk.py samen                                    # N1: alles in een paar grote bestanden
    python -I tools/nowcast_netwerk.py bomen                                    # de beslisbomen op dezelfde rijen
    python -I tools/nowcast_netwerk.py leer --test J3 [--rondes 8]              # N2: leren zonder J3, voorspellen op J3
    python -I tools/nowcast_netwerk.py leer --test J3 --variant alles          # idem, met alle kenmerken van de bomen erbij
    python -I tools/nowcast_netwerk.py stand                                    # de vergelijking, naar netwerk/stand.txt
    python -I tools/nowcast_netwerk.py klein --van netwerk                      # de netwerken van een andere map op deze rijen

De map is <data>/onderzoek/netwerk, of die in REGEN_NETWERK (21 december 2026: netwerk35, met 35 % van de rijen, zoveel
als de beslisbomen). `klein` laat de netwerken uit een andere map (met minder rijen geleerd) rekenen op de toetsrijen van
deze map: zo is het effect van meer data een gepaarde vergelijking op dezelfde rijen. Alles draait op lagere voorrang,
zodat de laptop bruikbaar blijft, en houdt Windows wakker zolang het loopt (de klep dicht doen pauzeert het).

De variant `alles` krijgt naast de beelden alle 275 kenmerken van de beslisbomen in plaats van de paar getallen: voegen
de beelden binnen één model nog iets toe? De variant `half` is het gewone netwerk met de helft van de leerrijen: hoeveel
hangt het af van de hoeveelheid data (en wat zou meer data opleveren)?

Alleen de trainingsjaren; 2026 en de nieuwe dagen komen hier niet voor."""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))
import nowcast_archief as na  # noqa: E402
import nowcast_kern as nk  # noqa: E402

UTC = dt.timezone.utc
YEARS = {'J1': ('20201001', '20210930'), 'J2': ('20211001', '20220930'), 'J3': ('20221001', '20230930')}   # zoals nowcast_fasec
SEED = 20261216                       # dezelfde trekking van rijen als nowcast_fasec.load
SIZE, CELL = 32, 2                    # 32 x 32 cellen van 2 km
BACK = (0, 15, 30, 60)                # minuten terug voor de meebewegende beelden
CHANNELS = ['radar nu', 'radar -15', 'radar -30', 'radar -60', 'radar nu op de plek', 'hoogte nu']
THR = (0.1, 1.0)
LATE = (60, 120)
SCAL = ['minuten', 'bron_afstand_km', 'bew_oost_kmu', 'bew_zuid_kmu', 'zon_uur_sin', 'zon_uur_cos', 'dag_sin', 'dag_cos',
        'land', 'kust_km', 'hoogte_m']           # en alle h_-kenmerken (HARMONIE), zie scal_names
PAD = 80                              # rand in cellen van 2 km rond het beeld, voor bronpunten buiten het rooster


def root(name: str | None = None) -> str:
    d = os.path.join(na.settings().data_dir, 'onderzoek', name or os.environ.get('REGEN_NETWERK', 'netwerk'))
    os.makedirs(d, exist_ok=True)
    return d


def kenmerken_dir() -> str:
    return os.path.join(na.settings().data_dir, 'onderzoek', 'kenmerken', 'v3')


def year_of(day: str) -> str:
    return next(y for y, (lo, hi) in YEARS.items() if lo <= day <= hi)


def all_days() -> list[str]:
    days = sorted(os.path.basename(p)[:8] for p in glob.glob(os.path.join(kenmerken_dir(), '*.npz')) if '.part.' not in p)
    return [d for d in days if any(lo <= d <= hi for lo, hi in YEARS.values())]


def tree_names() -> list[str]:
    import nowcast_fasec as fc
    return json.load(open(os.path.join(fc.out_dir(), 'model_r4_finale.json'), encoding='utf-8'))['namen']


def scal_names(names: list[str]) -> list[str]:
    return SCAL + [n for n in names if n.startswith('h_')]


# ---------------------------------------------------------------- N1: de uitsneden
def coarse(img: np.ndarray | None, how: str) -> np.ndarray:
    """Een beeld van 765 x 700 km naar cellen van 2 km (gemiddelde of hoogste), met een rand van PAD cellen; geen meting
    of geen beeld = 0."""
    out = np.zeros((nk.NROWS // CELL + 2 * PAD, nk.NCOLS // CELL + 2 * PAD), np.float32)
    if img is None:
        return out
    a = np.nan_to_num(img[:nk.NROWS // CELL * CELL, :nk.NCOLS // CELL * CELL], nan=0.0)
    a = a.reshape(nk.NROWS // CELL, CELL, nk.NCOLS // CELL, CELL)
    out[PAD:-PAD, PAD:-PAD] = a.mean((1, 3)) if how == 'gem' else a.max((1, 3))
    return out


def crop(big: np.ndarray, r: np.ndarray, c: np.ndarray) -> np.ndarray:
    """(rijen, SIZE, SIZE) rond (r, c) in cellen van 1 km."""
    rr = np.clip(np.round(r / CELL).astype(int) + PAD - SIZE // 2, 0, big.shape[0] - SIZE)
    cc = np.clip(np.round(c / CELL).astype(int) + PAD - SIZE // 2, 0, big.shape[1] - SIZE)
    idx_r = rr[:, None, None] + np.arange(SIZE)[None, :, None]
    idx_c = cc[:, None, None] + np.arange(SIZE)[None, None, :]
    return big[idx_r, idx_c]


def rain_q(a: np.ndarray) -> np.ndarray:
    return np.minimum(255, np.round(64 * np.log2(1 + np.maximum(a, 0)))).astype(np.uint8)


def day_rows(day: str, frac: float, rad, eth, tnames: list[str], snames: list[str]) -> dict | None:
    path = os.path.join(kenmerken_dir(), day + '.npz')
    with np.load(path) as z:
        n = len(z['t'])
        take = np.random.default_rng([SEED, int(day)]).random(n) < frac
        names = [str(x) for x in z['namen']]
        X = z['X'][take]
        meta = {k: z[k][take] for k in ('t', 'minuten', 'rij', 'kolom', 'gewicht', 'y')}
        idx = np.flatnonzero(take)
    if not len(idx):
        return None
    col = {nm: i for i, nm in enumerate(names)}
    lead = meta['minuten'].astype(np.float32)
    ve, vs = X[:, col['bew_oost_kmu']], X[:, col['bew_zuid_kmu']]
    ok = np.isfinite(ve) & np.isfinite(vs)
    ve, vs = np.where(ok, ve, 0), np.where(ok, vs, 0)
    pr, pc = meta['rij'].astype(np.float32), meta['kolom'].astype(np.float32)
    patches = np.zeros((len(idx), len(CHANNELS), SIZE, SIZE), np.uint8)
    for t in np.unique(meta['t']):
        s = meta['t'] == t
        t = int(t)
        for k, back in enumerate(BACK):
            img = rad.mmh(t - back * 60) if rad.usable(t - back * 60) else None
            big = coarse(img, 'gem')
            # het stukje lucht: bronpunt (lead minuten terug) en dan nog `back` minuten verder terug
            m = (lead[s] + back) / 60
            patches[s, k] = rain_q(crop(big, pr[s] - vs[s] * m, pc[s] - ve[s] * m))
            if back == 0:
                patches[s, 4] = rain_q(crop(big, pr[s], pc[s]))
        h = eth.km(t)
        bigh = coarse(h, 'max')
        m = lead[s] / 60
        patches[s, 5] = np.minimum(255, np.round(np.minimum(crop(bigh, pr[s] - vs[s] * m, pc[s] - ve[s] * m), nk.TOP_KM) * 14)).astype(np.uint8)
    return {'dag': np.full(len(idx), int(day), np.int32), 'idx': idx.astype(np.int32), 'beelden': patches,
            'getallen': np.stack([X[:, col[nm]] for nm in snames], 1).astype(np.float32),
            'bomen': np.stack([X[:, col[nm]] for nm in tnames], 1).astype(np.float32),
            't': meta['t'].astype(np.int64), 'minuten': meta['minuten'].astype(np.int16), 'rij': meta['rij'].astype(np.int16),
            'kolom': meta['kolom'].astype(np.int16), 'gewicht': meta['gewicht'].astype(np.float32), 'y': meta['y'].astype(np.float32)}


def leer_block(args) -> int:
    """Een blok dagen achter elkaar (zo houdt de radar van gisteren in het geheugen)."""
    days, frac = args
    tnames = tree_names()
    first = np.load(os.path.join(kenmerken_dir(), days[0] + '.npz'))
    snames = scal_names([str(x) for x in first['namen']])
    rad, eth = nk.Radar(keep=2), nk.Hoogte(keep=2)
    out_dir = os.path.join(root(), 'dagen')
    n = 0
    for day in days:
        target = os.path.join(out_dir, day + '.npz')
        if os.path.exists(target):
            continue
        t0 = time.time()
        rows = day_rows(day, frac, rad, eth, tnames, snames)
        if rows is None:
            continue
        np.savez_compressed(target + '.part.npz', **rows)
        os.replace(target + '.part.npz', target)
        n += 1
        print(f'{dt.datetime.now():%H:%M:%S} {day}: {len(rows["idx"])} rijen in {time.time() - t0:.1f} s', flush=True)
    return n


def leerdata(frac: float, workers: int) -> None:
    from concurrent.futures import ProcessPoolExecutor
    os.makedirs(os.path.join(root(), 'dagen'), exist_ok=True)
    days = all_days()
    todo = [d for d in days if not os.path.exists(os.path.join(root(), 'dagen', d + '.npz'))]
    first = np.load(os.path.join(kenmerken_dir(), days[0] + '.npz'))
    with open(os.path.join(root(), 'opzet.json'), 'w', encoding='utf-8') as fh:
        json.dump({'deel': frac, 'zaad': SEED, 'grootte': SIZE, 'cel_km': CELL, 'terug_min': BACK, 'kanalen': CHANNELS,
                   'getallen': scal_names([str(x) for x in first['namen']]), 'bomen': tree_names(),
                   'regen': 'log2(1 + mm/u) * 64, tot 255', 'hoogte': 'km * 14'}, fh, ensure_ascii=False, indent=1)
    print(f'{len(days)} dagen, {len(todo)} te gaan, {workers} processen', flush=True)
    blocks = [todo[k * len(todo) // workers:(k + 1) * len(todo) // workers] for k in range(workers)]
    with ProcessPoolExecutor(workers) as ex:
        done = sum(ex.map(leer_block, [(b, frac) for b in blocks if b]))
    print(f'klaar: {done} dagen', flush=True)


def samen() -> None:
    """De dagen in grote bestanden: beelden.npy (rijen, kanalen, 32, 32) en bomen_x.npy (rijen, kolommen van de
    beslisbomen), allebei te lezen als memmap, en de rest in rijen.npz."""
    paths = sorted(glob.glob(os.path.join(root(), 'dagen', '*.npz')))
    paths = [p for p in paths if '.part.' not in p]
    sizes = []
    for p in paths:
        with np.load(p) as z:
            sizes.append(len(z['idx']))
    total = int(sum(sizes))
    img = np.lib.format.open_memmap(os.path.join(root(), 'beelden.npy'), mode='w+', dtype=np.uint8,
                                    shape=(total, len(CHANNELS), SIZE, SIZE))
    trees = np.lib.format.open_memmap(os.path.join(root(), 'bomen_x.npy'), mode='w+', dtype=np.float32,
                                      shape=(total, len(tree_names())))
    rest = {}
    pos = 0
    for p, n in zip(paths, sizes):
        with np.load(p) as z:
            img[pos:pos + n] = z['beelden']
            trees[pos:pos + n] = z['bomen']
            for k in z.files:
                if k not in ('beelden', 'bomen'):
                    rest.setdefault(k, []).append(z[k])
        pos += n
    img.flush()
    trees.flush()
    np.savez(os.path.join(root(), 'rijen.npz'), **{k: np.concatenate(v) for k, v in rest.items()})
    print(f'{len(paths)} dagen, {total} rijen, {img.nbytes / 1e9:.2f} GB beelden')


def bomen() -> None:
    """De beslisbomen op dezelfde rijen: per jaar het model dat dat jaar niet zag (r4_finale_zonder_J*)."""
    import nowcast_fasec as fc
    z = np.load(os.path.join(root(), 'rijen.npz'))
    X = np.load(os.path.join(root(), 'bomen_x.npy'), mmap_mode='r')
    year = np.array([year_of(str(d)) for d in z['dag']])
    out = {f'p{thr}': np.full(len(year), np.nan, np.float32) for thr in THR}
    for y in YEARS:
        boosters, meta = fc.load_final(f'r4_finale_zonder_{y}')
        assert meta['namen'] == tree_names()
        s = year == y
        for thr in THR:
            out[f'p{thr}'][s] = boosters[thr].predict(np.asarray(X[s]))
        print(f'{y}: {int(s.sum())} rijen', flush=True)
    np.savez(os.path.join(root(), 'bomen.npz'), **{k.replace('.', '_'): v for k, v in out.items()})


# ---------------------------------------------------------------- N2: het netwerk
def build_net(n_scal: int):
    import torch
    from torch import nn

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            c = len(CHANNELS)
            self.conv = nn.Sequential(
                nn.Conv2d(c, 24, 3, padding=1), nn.BatchNorm2d(24), nn.ReLU(),
                nn.Conv2d(24, 24, 3, padding=1), nn.BatchNorm2d(24), nn.ReLU(), nn.MaxPool2d(2),      # 16 x 16
                nn.Conv2d(24, 48, 3, padding=1), nn.BatchNorm2d(48), nn.ReLU(),
                nn.Conv2d(48, 48, 3, padding=1), nn.BatchNorm2d(48), nn.ReLU(), nn.MaxPool2d(2),      # 8 x 8
                nn.Conv2d(48, 64, 3, padding=1), nn.BatchNorm2d(64), nn.ReLU(), nn.MaxPool2d(2),      # 4 x 4
                nn.Flatten())
            self.scal = nn.Sequential(nn.Linear(n_scal, 64), nn.ReLU())
            self.head = nn.Sequential(nn.Linear(64 * 16 + 64, 128), nn.ReLU(), nn.Dropout(0.1), nn.Linear(128, len(THR)))

        def forward(self, img, scal):
            return self.head(torch.cat([self.conv(img), self.scal(scal)], 1))

    return Net()


def tag_of(variant: str, test: str) -> str:
    return test if variant == 'beeld' else f'{variant}_{test}'


def split(day, y, test: str, variant: str):
    """De rijen om van te leren, om te stoppen (elke tiende dag, zoals de bomen) en om te toetsen."""
    year = np.array([year_of(str(d)) for d in day])
    good = np.isfinite(y)
    days_train = np.unique(day[(year != test) & good])
    val_days = days_train[5::10]
    tr = np.flatnonzero((year != test) & good & ~np.isin(day, val_days))
    va = np.flatnonzero((year != test) & good & np.isin(day, val_days))
    te = np.flatnonzero(year == test)
    if variant == 'half':          # de helft van de leerrijen, een vaste trekking
        tr = tr[np.random.default_rng(SEED + 1).random(len(tr)) < 0.5]
    return tr, va, te


def scale(sc, tr):
    """Gemiddelde en spreiding van de getallen op de leerrijen (ontbrekend telt niet mee)."""
    return np.nanmean(sc[tr], 0), np.nanstd(sc[tr], 0) + 1e-6


def scal_input(sc, ix, mu, sd, h_col):
    """De getallen voor het netwerk: geschaald, ontbrekend = 0, plus een vlag als HARMONIE ontbreekt."""
    a = (sc[ix] - mu) / sd
    miss = ~np.isfinite(sc[ix, h_col:h_col + 1])
    return np.concatenate([np.nan_to_num(a, nan=0.0), miss.astype(np.float32)], 1).astype(np.float32)


def img_input(img, ix):
    import torch
    x = torch.from_numpy(np.asarray(img[ix], dtype=np.float32) / 64.0)
    x[:, 5] *= 64.0 / 140.0                                   # hoogte: km / 10
    return x


def leer(test: str, rounds: int, threads: int, variant: str = 'beeld') -> None:
    import torch
    torch.set_num_threads(threads)
    torch.manual_seed(SEED)
    rng = np.random.default_rng(SEED)
    img = np.load(os.path.join(root(), 'beelden.npy'), mmap_mode='r')
    z = np.load(os.path.join(root(), 'rijen.npz'))
    day, y, w = z['dag'], z['y'], z['gewicht']
    if variant == 'alles':
        sc = np.load(os.path.join(root(), 'bomen_x.npy'))
        names = tree_names()
    else:
        sc = z['getallen']
        names = json.load(open(os.path.join(root(), 'opzet.json'), encoding='utf-8'))['getallen']
    tr, va, te = split(day, y, test, variant)
    mu, sd = scale(sc, tr)
    h_col = names.index('h_regen')

    def batch(ix):
        ix = np.sort(ix)
        return img_input(img, ix), torch.from_numpy(scal_input(sc, ix, mu, sd, h_col)), ix

    net = build_net(sc.shape[1] + 1)
    print(f'netwerk ({variant}): {sum(p.numel() for p in net.parameters())} gewichten, {sc.shape[1]} getallen; leren {len(tr)} '
          f'rijen, stoppen {len(va)}, toetsen {len(te)} ({test})', flush=True)
    opt = torch.optim.AdamW(net.parameters(), lr=2e-3, weight_decay=1e-4)
    steps_per_round = len(tr) // 512
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=2e-3, total_steps=rounds * steps_per_round + 10)
    wn = w / np.mean(w[tr])
    target = np.stack([np.nan_to_num(y, nan=0.0) >= thr for thr in THR], 1).astype(np.float32)

    def predict(ix_all):            # ix_all is oplopend (flatnonzero), dus batch() verandert de volgorde niet
        assert np.all(np.diff(ix_all) > 0)
        net.eval()
        out = np.zeros((len(ix_all), len(THR)), np.float32)
        with torch.no_grad():
            for k in range(0, len(ix_all), 4096):
                x, s, _ = batch(ix_all[k:k + 4096])
                out[k:k + 4096] = torch.sigmoid(net(x, s)).numpy()
        return out

    def loss_of(p, ix):
        p = np.clip(p, 1e-6, 1 - 1e-6)
        t = target[ix]
        ww = wn[ix][:, None]
        return float(-(ww * (t * np.log(p) + (1 - t) * np.log(1 - p))).sum() / ww.sum() / len(THR))

    best, best_state, history = np.inf, None, []
    bce = torch.nn.BCEWithLogitsLoss(reduction='none')
    for r in range(rounds):
        net.train()
        t0 = time.time()
        # schudden in blokken van 2048 rijen (achter elkaar op de schijf), dan binnen een groep van 16 blokken
        blocks = [tr[k:k + 2048] for k in range(0, len(tr), 2048)]
        order = rng.permutation(len(blocks))
        total, n_seen = 0.0, 0
        for g in range(0, len(order), 16):
            grp = np.concatenate([blocks[i] for i in order[g:g + 16]])
            grp = grp[rng.permutation(len(grp))]
            for k in range(0, len(grp) - 511, 512):
                x, s, ix = batch(grp[k:k + 512])
                tt = torch.from_numpy(target[ix])
                ww = torch.from_numpy(wn[ix].astype(np.float32))[:, None]
                loss = (bce(net(x, s), tt) * ww).sum() / ww.sum() / len(THR)
                opt.zero_grad()
                loss.backward()
                opt.step()
                if sched.last_epoch < sched.total_steps - 1:
                    sched.step()
                total += float(loss.detach()) * len(ix)
                n_seen += len(ix)
        pv = predict(va)
        lv = loss_of(pv, va)
        history.append({'ronde': r + 1, 'leren': total / max(n_seen, 1), 'stoppen': lv, 's': round(time.time() - t0)})
        print(f'{dt.datetime.now():%H:%M:%S} ronde {r + 1}: leren {total / max(n_seen, 1):.4f}, stoppen {lv:.4f}, '
              f'{time.time() - t0:.0f} s', flush=True)
        if lv < best:
            best, best_state = lv, {k: v.clone() for k, v in net.state_dict().items()}
    net.load_state_dict(best_state)
    tag = tag_of(variant, test)
    torch.save(best_state, os.path.join(root(), f'netwerk_zonder_{tag}.pt'))
    np.savez(os.path.join(root(), f'schaal_{tag}.npz'), mu=mu, sd=sd, h_col=h_col)
    pt = predict(te)
    np.savez(os.path.join(root(), f'voorspelling_{tag}.npz'), rijen=te, **{f'p{thr}'.replace('.', '_'): pt[:, i] for i, thr in enumerate(THR)})
    with open(os.path.join(root(), f'leren_{tag}.json'), 'w', encoding='utf-8') as fh:
        json.dump({'test': test, 'variant': variant, 'rijen_leren': int(len(tr)), 'rijen_stoppen': int(len(va)), 'rijen_toets': int(len(te)),
                   'beste_stoppen': best, 'rondes': history}, fh, indent=1)
    print(f'klaar: beste verlies bij stoppen {best:.4f}', flush=True)


def klein(other: str, threads: int) -> None:
    """Laat de netwerken (variant beeld) uit map `other` rekenen op de toetsrijen van deze map. De schaal van de getallen
    wordt uit die map overgenomen of, als die niet bewaard is, opnieuw uitgerekend op dezelfde leerrijen."""
    import torch
    torch.set_num_threads(threads)
    img = np.load(os.path.join(root(), 'beelden.npy'), mmap_mode='r')
    z = np.load(os.path.join(root(), 'rijen.npz'))
    sc = z['getallen']
    names = json.load(open(os.path.join(root(), 'opzet.json'), encoding='utf-8'))['getallen']
    assert names == json.load(open(os.path.join(root(other), 'opzet.json'), encoding='utf-8'))['getallen']
    h_col = names.index('h_regen')
    zo = None
    for test in YEARS:
        model = os.path.join(root(other), f'netwerk_zonder_{test}.pt')
        if not os.path.exists(model) or not os.path.exists(os.path.join(root(), f'voorspelling_{test}.npz')):
            continue
        stats = os.path.join(root(other), f'schaal_{test}.npz')
        if os.path.exists(stats):
            st = np.load(stats)
            mu, sd = st['mu'], st['sd']
        else:
            zo = zo if zo is not None else np.load(os.path.join(root(other), 'rijen.npz'))
            tr, _, _ = split(zo['dag'], zo['y'], test, 'beeld')
            mu, sd = scale(zo['getallen'], tr)
        te = np.load(os.path.join(root(), f'voorspelling_{test}.npz'))['rijen']
        net = build_net(sc.shape[1] + 1)
        net.load_state_dict(torch.load(model))
        net.eval()
        out = np.zeros((len(te), len(THR)), np.float32)
        with torch.no_grad():
            for k in range(0, len(te), 4096):
                ix = te[k:k + 4096]
                out[k:k + 4096] = torch.sigmoid(net(img_input(img, ix), torch.from_numpy(scal_input(sc, ix, mu, sd, h_col)))).numpy()
        np.savez(os.path.join(root(), f'voorspelling_klein_{test}.npz'), rijen=te,
                 **{f'p{thr}'.replace('.', '_'): out[:, i] for i, thr in enumerate(THR)})
        print(f'{test}: het netwerk uit {other} op {len(te)} rijen', flush=True)


# ---------------------------------------------------------------- de vergelijking
def bias_cut(score, ob, w) -> float:
    ok = np.isfinite(score)
    score, ob, w = score[ok], ob[ok], w[ok]
    order = np.argsort(-score, kind='stable')
    k = int(np.searchsorted(np.cumsum(w[order]), (w * ob).sum()))
    return float(score[order[min(k, len(order) - 1)]])


def counts(fc, ob, w):
    return np.array([(w * (fc & ob)).sum(), (w * (~fc & ob)).sum(), (w * (fc & ~ob)).sum()])


def csi(c) -> float:
    return float(c[0] / max(c.sum(), 1e-12))


def per_day(days, day, fc, ob, w):
    idx = np.searchsorted(days, day)
    out = np.zeros((len(days), 3))
    for j, part in enumerate((fc & ob, ~fc & ob, fc & ~ob)):
        out[:, j] = np.bincount(idx, weights=w * part, minlength=len(days))
    return out


def boot(a, b, n=2000):
    rng = np.random.default_rng(SEED)
    pick = rng.integers(0, len(a), (n, len(a)))
    sa, sb = a[pick].sum(1), b[pick].sum(1)
    d = sa[:, 0] / sa.sum(1) - sb[:, 0] / sb.sum(1)
    return csi(a.sum(0)) - csi(b.sum(0)), float(np.percentile(d, 5)), float(np.percentile(d, 95))


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


KLEIN = 'netwerk van 20 december (10 % van de rijen)'


def stand() -> None:
    z = np.load(os.path.join(root(), 'rijen.npz'))
    bz = np.load(os.path.join(root(), 'bomen.npz'))
    names = tree_names()
    X = np.load(os.path.join(root(), 'bomen_x.npy'), mmap_mode='r')
    base = {k: np.asarray(X[:, names.index(k)]) for k in ('venster_nat', 'venster_mm1', 'r_bron')}
    tests = [t for t in YEARS if os.path.exists(os.path.join(root(), f'voorspelling_{t}.npz'))]
    lines = ['Stap N2: een klein netwerk tegen de beslisbomen, op dezelfde rijen. Steeds het jaar dat het model niet zag.',
             'CSI na 60 tot 120 minuten bij gelijke verwacht/gemeten (drempel per minuten vooruit, voor elke methode zo dat',
             'evenveel nat verwacht wordt als er nat was). Interval 90 %, bootstrap over hele dagen. Brier en log-loss over',
             'dezelfde rijen.', '']
    opzet = json.load(open(os.path.join(root(), 'opzet.json'), encoding='utf-8'))
    lines.append(f'Leerdata: {opzet["deel"]:.0%} van de rijen van de kenmerken (versie 3), {len(z["idx"])} rijen, uitsneden van '
                 f'{SIZE} x {SIZE} cellen van {CELL} km, kanalen: {", ".join(CHANNELS)}.')
    pooled = {}
    for test in tests:
        v = np.load(os.path.join(root(), f'voorspelling_{test}.npz'))
        ix = v['rijen']
        info = json.load(open(os.path.join(root(), f'leren_{test}.json'), encoding='utf-8'))
        day, lead, w, y = z['dag'][ix], z['minuten'][ix], z['gewicht'][ix].astype(np.float64), z['y'][ix]
        good = np.isfinite(y)
        late = good & (lead >= LATE[0]) & (lead <= LATE[1])
        days = np.unique(day[late])
        lines += ['', f'TOETSJAAR {test} ({YEARS[test][0]} tot en met {YEARS[test][1]}): {len(days)} dagen, {int(late.sum())} rijen na 60-120 min. '
                  f'Netwerk geleerd op {info["rijen_leren"]} rijen in {len(info["rondes"])} rondes '
                  f'(beste ronde {1 + int(np.argmin([h["stoppen"] for h in info["rondes"]]))}).']
        half = np.isin(day, days[::2])
        for thr in THR:
            k = str(thr).replace('.', '_')
            ob = np.nan_to_num(y, nan=-1) >= thr
            scores = {'beslisbomen (r4_finale)': bz['p' + k][ix], 'netwerk': v['p' + k],
                      'venster': base['venster_nat' if thr < 1 else 'venster_mm1'][ix],
                      'alleen verplaatsen': base['r_bron'][ix]}
            for var, label in (('alles', 'netwerk met alle kenmerken'), ('half', 'netwerk, de helft van de rijen'),
                               ('klein', KLEIN)):
                path_ = os.path.join(root(), f'voorspelling_{var}_{test}.npz')
                if os.path.exists(path_):
                    va_ = np.load(path_)
                    assert np.array_equal(va_['rijen'], ix)
                    scores[label] = va_['p' + k]
            # menging: gewicht op de ene helft van de dagen kiezen, op de andere tellen
            lb, ln = logit(scores['beslisbomen (r4_finale)']), logit(scores['netwerk'])
            mix = np.zeros(len(ix), np.float32)
            chosen = []
            for a_, b_ in ((half, ~half), (~half, half)):
                best = None
                for a in np.linspace(0, 1, 11):
                    s = a * ln + (1 - a) * lb
                    fc_ = np.zeros(len(ix), bool)
                    for L in np.unique(lead[late]):
                        m = a_ & late & (lead == L)
                        cut = bias_cut(s[m], ob[m], w[m])
                        fc_[a_ & (lead == L)] = s[a_ & (lead == L)] >= cut
                    c = csi(counts(fc_[a_ & late], ob[a_ & late], w[a_ & late]))
                    if best is None or c > best[0]:
                        best = (c, a)
                chosen.append(best[1])
                mix[b_] = (best[1] * ln + (1 - best[1]) * lb)[b_]
            scores[f'menging (gewicht netwerk {chosen[0]:.1f} en {chosen[1]:.1f})'] = mix
            pd_ = {}
            lines.append(f'  {thr} mm/u (nat in {100 * float((w * ob)[late].sum() / w[late].sum()):.1f} % na 60-120 min)')
            for nm, s in scores.items():
                fc_ = np.zeros(len(ix), bool)
                per_lead = []
                for L in np.unique(lead):
                    m = good & (lead == L)
                    cut = thr if nm == 'alleen verplaatsen' else bias_cut(s[m], ob[m], w[m])     # verplaatsen: de regen zelf
                    fc_[m] = s[m] >= cut
                    per_lead.append(csi(counts(fc_[m], ob[m], w[m])))
                pd_[nm] = per_day(days, day[late], fc_[late], ob[late], w[late])
                extra = ''
                if nm.startswith(('beslisbomen', 'netwerk')):
                    p = np.clip(s[late], 1e-6, 1 - 1e-6)
                    o = ob[late].astype(np.float64)
                    brier = float((w[late] * (p - o) ** 2).sum() / w[late].sum())
                    ll = float(-(w[late] * (o * np.log(p) + (1 - o) * np.log(1 - p))).sum() / w[late].sum())
                    extra = f'  Brier {brier:.4f}  log-loss {ll:.4f}  gemiddelde kans/nat {float((w[late] * p).sum() / max((w[late] * o).sum(), 1e-12)):.2f}'
                lines.append(f'    {nm:42s} CSI {csi(pd_[nm].sum(0)):.3f}   per minuten vooruit ' + ' '.join(f'{c:.3f}' for c in per_lead) + extra)
            ref = pd_['beslisbomen (r4_finale)']
            for nm in pd_:
                pooled.setdefault(thr, {}).setdefault(nm.split(' (gewicht')[0], {})[test] = pd_[nm]
            for nm in pd_:
                if nm != 'beslisbomen (r4_finale)':
                    d, lo, hi = boot(pd_[nm], ref)
                    lines.append(f'    {nm} min beslisbomen: {d:+.3f} [{lo:+.3f} {hi:+.3f}]')
            if KLEIN in pd_:                                       # wat meer rijen opleveren, op dezelfde rijen
                d, lo, hi = boot(pd_['netwerk'], pd_[KLEIN])
                lines.append(f'    netwerk min {KLEIN}: {d:+.3f} [{lo:+.3f} {hi:+.3f}]')
    if len(tests) > 1:
        lines += ['', f'ALLE TOETSJAREN SAMEN ({", ".join(tests)}): elke dag met het model dat dat jaar niet zag.']
        for thr, by_name in pooled.items():
            lines.append(f'  {thr} mm/u')
            ref = np.concatenate([by_name['beslisbomen (r4_finale)'][t] for t in tests])
            for nm, per_test in by_name.items():
                if set(per_test) != set(tests):
                    continue
                a = np.concatenate([per_test[t] for t in tests])
                d = '' if nm.startswith('beslisbomen') else '   min beslisbomen {:+.3f} [{:+.3f} {:+.3f}]'.format(*boot(a, ref))
                lines.append(f'    {nm:42s} CSI {csi(a.sum(0)):.3f}{d}')
            if KLEIN in by_name and set(by_name[KLEIN]) == set(tests):
                a = np.concatenate([by_name['netwerk'][t] for t in tests])
                b = np.concatenate([by_name[KLEIN][t] for t in tests])
                lines.append('    netwerk min {}: {:+.3f} [{:+.3f} {:+.3f}]'.format(KLEIN, *boot(a, b)))
    text = '\n'.join(lines)
    print(text)
    with open(os.path.join(root(), 'stand.txt'), 'w', encoding='utf-8') as fh:
        fh.write(text + '\n')


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('wat', choices=['leerdata', 'samen', 'bomen', 'leer', 'stand', 'klein'])
    ap.add_argument('--van', default='netwerk', help='klein: de map met de netwerken die op deze rijen moeten rekenen')
    ap.add_argument('--deel', type=float, default=0.10)
    ap.add_argument('--processen', type=int, default=3)
    ap.add_argument('--test', default='J3', choices=list(YEARS))
    ap.add_argument('--rondes', type=int, default=8)
    ap.add_argument('--draden', type=int, default=8)
    ap.add_argument('--variant', default='beeld', choices=['beeld', 'alles', 'half'])
    a = ap.parse_args()
    if os.name == 'nt':
        import ctypes
        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = ctypes.c_void_p              # een handvat van 64 bits, anders gaat het mis
        k32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        k32.SetPriorityClass(k32.GetCurrentProcess(), 0x4000)        # lager dan normaal (de processen eronder erven het)
        k32.SetThreadExecutionState(0x80000000 | 0x00000001)          # niet uit zichzelf gaan slapen zolang dit loopt
    if a.wat == 'klein':
        klein(a.van, a.draden)
    elif a.wat == 'leerdata':
        leerdata(a.deel, a.processen)
    elif a.wat == 'samen':
        samen()
    elif a.wat == 'bomen':
        bomen()
    elif a.wat == 'leer':
        leer(a.test, a.rondes, a.draden, a.variant)
    else:
        stand()


if __name__ == '__main__':
    main()
