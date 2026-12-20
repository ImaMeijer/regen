"""De toets: het model van het toernooi één keer op de toetsdagen van de steekproef (vanaf 1 juni 2026).

Het model is de finalist van ronde 4 (versie 2 plus de groepen A en B, trager leren: `model_r4_finale_*`), met de
drempels die op de kiesdagen van 2026 zijn afgesteld (`drempels_2026_ronde4.json`). Ernaast de nowcast en de menging
van het KNMI, alleen verplaatsen en het venster, op de 52 stations van de steekproef. De eisen staan in
verificatie/nowcast/lat.md (bevestigd door Ima op 20 december 2026).

    set REGEN_KENMERKEN_VERSIE=v3 en REGEN_EXTRA=nowcast_extra_a,nowcast_extra_b, dan vanuit backend:
    python -I tools/nowcast_toets.py proef [--processen 4]   # alles op twee kiesdagen, en de eisen op de kiesdagen van ronde 4
    python -I tools/nowcast_toets.py toets [--processen 4]   # de toets, één keer

`toets` weigert zolang lat.md er niet is, als een modelbestand of de drempels een ander controlegetal hebben dan in
lat.md staat, of als een van de scripts anders is dan in de commit die lat.md noemt. Is de toets al gedaan
(`toets.txt` bestaat), dan toont hij alleen de uitslag. Uitkomsten in <data>/onderzoek/fasec/ (toets.npz, toets.txt).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import meet_nowcast as mn  # noqa: E402
import nowcast_fasec as fc  # noqa: E402
import nowcast_kenmerken as kk  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
MODEL = {'finale': 'r4_finale'}
DREMPELS = 'drempels_2026_ronde4.json'
FROZEN = ['model_r4_finale.json', 'model_r4_finale_0.1.txt', 'model_r4_finale_1.0.txt', 'model_r4_finale_5.0.txt', DREMPELS]
SCRIPTS = ['backend/tools/' + n for n in ('nowcast_toets.py', 'nowcast_fasec.py', 'nowcast_kenmerken.py', 'nowcast_kern.py',
                                          'nowcast_extra_a.py', 'nowcast_extra_b.py', 'nowcast_archief.py',
                                          'nowcast_harmonie.py', 'meet_nowcast.py')] + ['backend/regen_backend/geo.py']
THR = (0.1, 1.0)
METHODS = ['KNMI-nowcast', 'KNMI-menging, gemiddelde', 'KNMI-menging, één lid', 'alleen verplaatsen', 'venster (afgesteld)', 'model']
SEASONS = {'juni tot en met september': ('06', '07', '08', '09'), 'oktober tot en met december': ('10', '11', '12')}
KEYS = ['ob', 'knmi', 'gemidd', 'lid', 'verplaatst', 'venster_nat', 'venster_mm1', 'p0.1_finale', 'p1.0_finale', 'aandeel0.1', 'aandeel1.0']


def check_env() -> None:
    if kk.VERSION != 'v3' or [m.__name__ for m in kk.EXTRA] != ['nowcast_extra_a', 'nowcast_extra_b']:
        raise SystemExit('zet REGEN_KENMERKEN_VERSIE=v3 en REGEN_EXTRA=nowcast_extra_a,nowcast_extra_b')


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for block in iter(lambda: fh.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def check_frozen() -> None:
    """Wat lat.md vastlegt, moet precies zo op de schijf staan: de controlegetallen van de modelbestanden en de drempels,
    en de scripts zoals in de genoemde commit."""
    mn.open_test_period()
    text = open(mn.LAT, encoding='utf-8').read()
    for name in FROZEN:
        m = re.search(re.escape(name) + r'`?\s*\|?\s*`?([0-9a-f]{64})', text)
        if not m:
            raise SystemExit(f'lat.md noemt geen controlegetal voor {name}: de toets gaat niet open.')
        if sha256(os.path.join(fc.out_dir(), name)) != m.group(1):
            raise SystemExit(f'{name} is anders dan in lat.md is vastgelegd: de toets gaat niet open.')
    m = re.search(r'commit `([0-9a-f]{7,40})`', text)
    if not m:
        raise SystemExit('lat.md noemt geen commit van de scripts: de toets gaat niet open.')
    diff = subprocess.run(['git', '-C', REPO, 'diff', '--quiet', m.group(1), '--', *SCRIPTS])
    if diff.returncode != 0:
        raise SystemExit(f'De scripts zijn veranderd sinds commit {m.group(1)}: de toets gaat niet open.')
    print(f'Vastgelegd en gecontroleerd: {len(FROZEN)} bestanden en de scripts van commit {m.group(1)}.', flush=True)


def toets_day(args):
    """De rijen van een dag zoals bij de kiesdagen (fc.stations_day), plus het deel van de leden van de KNMI-menging dat
    regen geeft (voor de Brier-score)."""
    rows = fc.stations_day(args)
    s = np.load(os.path.join(mn.out_dir(), args[0] + '.npz'))
    sl = list(s['leads'])
    index = {int(t): k for k, t in enumerate(s['issues'])}
    for r in rows:
        b = s['b_pt'][index[r['t']]][:, sl.index(r['L'])]          # (leden, stations)
        n = np.isfinite(b).sum(0)
        for thr in THR:
            r[f'aandeel{thr}'] = np.where(n > 0, (np.nan_to_num(b, nan=-1) >= thr).sum(0) / np.maximum(n, 1), np.nan)
    return rows


def bereken(days: list[str], workers: int, name: str) -> str:
    from concurrent.futures import ProcessPoolExecutor
    rows = []
    with ProcessPoolExecutor(workers) as ex:
        for k, part in enumerate(ex.map(toets_day, [(d, MODEL) for d in days])):
            rows += part
            print(f'  {k + 1} van {len(days)} dagen, {len(rows)} rijen', flush=True)
    path = os.path.join(fc.out_dir(), f'{name}.npz')
    np.savez_compressed(path, dag=np.array([r['dag'] for r in rows]), t=np.array([r['t'] for r in rows]),
                        L=np.array([r['L'] for r in rows]),
                        **{k.replace('.', '_'): np.stack([r[k] for r in rows]).astype(np.float32) for k in KEYS})
    return path


def beoordeel(path: str, drempels: dict, soort: dict, title: str) -> str:
    """De eisen van lat.md op een bestand met rijen (uitgifte en minuten vooruit) en kolommen (stations)."""
    z = np.load(path)
    dag, lead = z['dag'], z['L']
    days = sorted(np.unique(dag))
    good = np.isfinite(z['ob']) & np.isfinite(z['knmi']) & np.isfinite(z['gemidd']) & np.isfinite(z['verplaatst'])
    w = good.astype(np.float64)
    late = (lead >= fc.LATE[0]) & (lead <= fc.LATE[1])
    issues = len(np.unique(np.char.add(dag.astype(str), z['t'].astype(str))))
    lines = [title, f'{len(days)} dagen, {issues} uitgiften, {int(w[late].sum())} keer een station na {fc.LATE[0]} tot {fc.LATE[1]} min.',
             'Waarheid: de radar zoals de steekproef hem mat. Intervallen 90 %, bootstrap over hele dagen.', '']
    eisen = []
    found = {}
    for thr in THR:
        ob = np.nan_to_num(z['ob'], nan=-1) >= thr
        cut = lambda d: np.array([d[str(int(L_))] for L_ in lead], np.float32)[:, None]  # noqa: E731
        vv = z['venster_nat' if thr < 1 else 'venster_mm1']
        fcst = {'KNMI-nowcast': np.nan_to_num(z['knmi'], nan=-1) >= thr,
                'KNMI-menging, gemiddelde': np.nan_to_num(z['gemidd'], nan=-1) >= thr,
                'KNMI-menging, één lid': np.nan_to_num(z['lid'], nan=-1) >= thr,
                'alleen verplaatsen': np.nan_to_num(z['verplaatst'], nan=-1) >= thr,
                'venster (afgesteld)': np.nan_to_num(vv, nan=-1) >= cut(drempels['venster'][str(thr)]),
                'model': z[f'p{thr}_finale'.replace('.', '_')] >= cut(drempels['finale'][str(thr)])}

        def tel(n, mask):
            return fc.counts(fcst[n][mask].ravel(), ob[mask].ravel(), w[mask].ravel())
        per_lead = {n: {L: tel(n, lead == L) for L in kk.LEADS} for n in METHODS}
        per_day = {n: np.stack([tel(n, late & (dag == d)) for d in days]) for n in METHODS}
        found[thr] = (per_lead, per_day)
        lines.append(f'{thr} mm/u. CSI per minuten vooruit ({", ".join(map(str, kk.LEADS))}), dan {fc.LATE[0]} tot {fc.LATE[1]} min samen: '
                     'CSI, trefkans, vals alarm, verwacht/gemeten')
        for n in METHODS:
            lines.append(f'  {n:26s}' + ' '.join(f'{fc.csi(per_lead[n][L]):6.3f}' for L in kk.LEADS) + f'   | {fc.fmt(per_day[n].sum(0))}')
        m_, k_, v_ = (per_day[n] for n in ('model', 'KNMI-nowcast', 'venster (afgesteld)'))
        cm, ck = fc.csi(m_.sum(0)), fc.csi(k_.sum(0))
        dk, lok, hik = fc.boot_diff(m_, k_)
        dv, lov, hiv = fc.boot_diff(m_, v_)
        dg, log_, hig = fc.boot_diff(m_, per_day['KNMI-menging, gemiddelde'])
        lines.append(f'  model min KNMI-nowcast {dk:+.3f} [{lok:+.3f} {hik:+.3f}], {100 * (cm / max(ck, 1e-12) - 1):+.0f} %')
        lines.append(f'  model min venster {dv:+.3f} [{lov:+.3f} {hiv:+.3f}]')
        lines.append(f'  model min KNMI-menging, gemiddelde {dg:+.3f} [{log_:+.3f} {hig:+.3f}]')
        for kind in ('buiig', 'aaneengesloten', 'droog'):
            sel = [i for i, d in enumerate(days) if soort.get(d) == kind]
            if sel:
                lines.append(f'  {kind} ({len(sel)} dagen): ' + ', '.join(f'{n} {fc.csi(per_day[n][sel].sum(0)):.3f}' for n in METHODS))
        # de Brier-score na 60 tot 120 minuten: het model en het deel van de leden met regen, en de nowcast als 0 of 1
        o = ob[late].astype(np.float64)
        ww = w[late]
        brier = {'model': z[f'p{thr}_finale'.replace('.', '_')][late], 'KNMI-nowcast': fcst['KNMI-nowcast'][late].astype(np.float64)}
        if f'aandeel{thr}'.replace('.', '_') in z.files:
            brier['KNMI-menging, deel van de leden'] = np.nan_to_num(z[f'aandeel{thr}'.replace('.', '_')][late])
        lines.append('  Brier-score ' + ', '.join(f'{n} {float((ww * (p - o) ** 2).sum() / ww.sum()):.4f}' for n, p in brier.items())
                     + f' (klimatologie {float((ww * o).sum() / ww.sum()):.3f} nat)')
        lines.append('')
        # eis 1, 2 en 3 per drempel
        e1 = cm >= 1.10 * ck and lok > 0
        e2 = dv >= 0.02 and (lov > 0 if thr < 1 else True)
        bias = (m_.sum(0)[0] + m_.sum(0)[2]) / max(m_.sum(0)[0] + m_.sum(0)[1], 1e-12)
        e3 = 0.8 <= bias <= 1.25
        eisen.append((1, thr, e1, f'{cm:.3f} tegen {ck:.3f}, {100 * (cm / max(ck, 1e-12) - 1):+.0f} % (eis +10 %), verschil {dk:+.3f} [{lok:+.3f} {hik:+.3f}] (eis: boven 0)'))
        eisen.append((2, thr, e2, f'{dv:+.3f} [{lov:+.3f} {hiv:+.3f}] (eis: +0,02' + (', interval boven 0)' if thr < 1 else ', interval alleen gemeld)')))
        eisen.append((3, thr, e3, f'verwacht/gemeten {bias:.2f} (eis: 0,8 tot 1,25)'))
    # eis 4: na 30 minuten
    for thr, slack in ((0.1, 0.0), (1.0, 0.01)):
        pl = found[thr][0]
        cm30, ck30 = fc.csi(pl['model'][30]), fc.csi(pl['KNMI-nowcast'][30])
        eisen.append((4, thr, cm30 >= ck30 - slack - 1e-12, f'na 30 minuten {cm30:.3f} tegen {ck30:.3f}' + (' (eis: niet lager)' if slack == 0 else ' (eis: hoogstens 0,01 lager)')))
    # eis 5: zomer en najaar apart, bij 0,1 mm/u
    pd_ = found[0.1][1]
    for label, months in SEASONS.items():
        sel = [i for i, d in enumerate(days) if d[5:7] in months]
        if not sel:
            eisen.append((5, 0.1, None, f'{label}: geen dagen, niet na te gaan'))
            continue
        cm_, ck_ = fc.csi(pd_['model'][sel].sum(0)), fc.csi(pd_['KNMI-nowcast'][sel].sum(0))
        eisen.append((5, 0.1, cm_ > ck_, f'{label} ({len(sel)} dagen): {cm_:.3f} tegen {ck_:.3f} voor de KNMI-nowcast (eis: hoger)'))
    lines.append('De eisen van lat.md (CSI na 60 tot 120 minuten tenzij anders vermeld):')
    for nr, thr, ok, why in eisen:
        mark = 'niet na te gaan' if ok is None else 'gehaald' if ok else 'NIET GEHAALD'
        lines.append(f'  eis {nr}, {thr} mm/u: {mark}. {why}')
    checked = [ok for _, _, ok, _ in eisen if ok is not None]
    open_ = any(ok is None for _, _, ok, _ in eisen)
    verdict = 'alle eisen gehaald' if all(checked) and not open_ else \
              'alle eisen die na te gaan zijn gehaald' if all(checked) else f'{checked.count(False)} van de {len(checked)} delen niet gehaald'
    lines += ['', f'Uitkomst: {verdict}.',
              'Na 15 minuten toont de app de verplaatste radar. De kolom van 15 minuten van het model staat er ter informatie.']
    return '\n'.join(lines)


def soorten() -> dict:
    return {r['dag']: r['soort'] for r in csv.DictReader(open(mn.SAMPLE, encoding='utf-8'))}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('wat', choices=['proef', 'toets'])
    ap.add_argument('--processen', type=int, default=4)
    a = ap.parse_args()
    check_env()
    sample = list(csv.DictReader(open(mn.SAMPLE, encoding='utf-8')))
    with open(os.path.join(fc.out_dir(), DREMPELS), encoding='utf-8') as fh:
        drempels = json.load(fh)
    if a.wat == 'proef':
        # 1. de hele weg op twee kiesdagen, met de drempels van de toets
        keuze = [r['dag'] for r in sample if r['deel'] == 'keuze' and os.path.exists(os.path.join(mn.out_dir(), r['dag'] + '.npz'))]
        path = bereken(keuze[:2], min(a.processen, 2), 'toets_proef')
        text = beoordeel(path, drempels, soorten(), f'Proef: twee kiesdagen ({", ".join(keuze[:2])}), drempels van de toets')
        # 2. de eisen op de kiesdagen van ronde 4, met de drempels van het leren: dezelfde getallen als stations2026_ronde4.txt
        meta = fc.load_final('r4_finale')[1]
        old = {'finale': meta['drempels'], 'venster': meta['venster']}
        text2 = beoordeel(os.path.join(fc.out_dir(), 'stations2026_ronde4.npz'), old, soorten(),
                          'Proef: de kiesdagen van 2026, met de drempels van het leren (vergelijk stations2026_ronde4.txt)')
        out = text + '\n\n' + text2
        print(out)
        with open(os.path.join(fc.out_dir(), 'toets_proef.txt'), 'w', encoding='utf-8') as fh:
            fh.write(out + '\n')
        return
    done = os.path.join(fc.out_dir(), 'toets.txt')
    if os.path.exists(done):
        print('De toets is al gedaan. De uitslag:\n')
        print(open(done, encoding='utf-8').read())
        return
    check_frozen()
    assert all(r['dag'] >= '2026-06-01' for r in sample if r['deel'] == 'toets')
    days = [r['dag'] for r in sample if r['deel'] == 'toets' and os.path.exists(os.path.join(mn.out_dir(), r['dag'] + '.npz'))]
    print(f'De toetsperiode gaat open: {len(days)} dagen.', flush=True)
    path = os.path.join(fc.out_dir(), 'toets.npz')
    if not os.path.exists(path):          # na een onderbreking tijdens het samenvatten: niet opnieuw rekenen
        path = bereken(days, a.processen, 'toets')
    text = beoordeel(path, drempels, soorten(), f'De toets (verificatie/nowcast/lat.md): de finalist van het toernooi op de toetsdagen van de steekproef')
    print(text)
    with open(done, 'w', encoding='utf-8') as fh:
        fh.write(text + '\n')


if __name__ == '__main__':
    main()
