"""Voorbeelden uitschrijven (fase B): de kenmerken van één plek en moment, met de radarbeelden ernaast, zodat met het
oog na te gaan is of de getallen kloppen met het beeld.

    python backend/tools/nowcast_voorbeeld.py kies 202106 202107 --uit <map>          # kiest acht voorbeelden en schrijft ze uit
    python backend/tools/nowcast_voorbeeld.py een 2021-07-04T14:00 427 369 60 --uit <map>

`kies` neemt uit de berekende kenmerken (nowcast_kenmerken.py) per soort uitkomst een paar rijen: de bui kwam aan, de
bui loste op, er ontstond regen waar niets onderweg was, de bui groeide naar de plek toe. De keuze is vast (een vast
zaadje), dus opnieuw draaien geeft dezelfde voorbeelden. Per voorbeeld een plaatje met zes beelden en een stuk tekst
met de belangrijkste kenmerken in gewone woorden, samen in voorbeelden.md."""
from __future__ import annotations

import argparse
import datetime as dt
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))
import nowcast_kenmerken as kk  # noqa: E402
import nowcast_kern as nk  # noqa: E402

UTC = dt.timezone.utc
LEVELS = [0.1, 0.5, 1, 2, 5, 10, 20, 50, 100]
COLORS = ['#cfe8ff', '#9ccaf0', '#5fa3e0', '#2f7fc8', '#1c5fa5', '#f2d13d', '#f08a24', '#d7301f', '#7a0177']


def hhmm(t: int) -> str:
    return dt.datetime.fromtimestamp(t, UTC).strftime('%H:%M')


def render(t: int, r: int, c: int, lead: int, png: str, rad=None, har=None) -> dict | None:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.colors import BoundaryNorm, ListedColormap
    rad = rad or nk.Radar(keep=3)
    har = har or kk.Harmonie()
    res = kk.issue_rows(t, rad, har, None, 0, 0, points=([r], [c]), eth=nk.Hoogte())
    if res is None:
        return None
    f, cols, v, extra = res
    li = kk.LEADS.index(lead)
    n = lead // 5
    br, bc = float(extra['br'][li, 0]), float(extra['bc'][li, 0])
    disp, now, past = extra['disp'], extra['now'], extra['past']
    truth = rad.mmh(t + lead * 60)
    fc = nk.warp(now, disp[n])
    earlier = {k: (br + float(kk.sample(disp[k][1], np.array([br]), np.array([bc]))[0]),
                   bc + float(kk.sample(disp[k][0], np.array([br]), np.array([bc]))[0])) for k in (6, 12)}
    # het venster: om het midden tussen de plek en het vroegste punt van de bui
    pts = [(r, c), (br, bc)] + [p for p in earlier.values() if np.isfinite(p[0])]
    rows_, cols_ = [p[0] for p in pts], [p[1] for p in pts]
    half = int(max(70, (max(rows_) - min(rows_)) / 2 + 45, (max(cols_) - min(cols_)) / 2 + 45))
    mr, mc = int((max(rows_) + min(rows_)) / 2), int((max(cols_) + min(cols_)) / 2)
    r0, r1 = max(0, mr - half), min(nk.NROWS, mr + half)
    c0, c1 = max(0, mc - half), min(nk.NCOLS, mc + half)
    cmap = ListedColormap(COLORS)
    cmap.set_under('white')
    cmap.set_bad('#dddddd')
    norm = BoundaryNorm(LEVELS + [1000], cmap.N)
    # HARMONIE: de regen in het uur waarin het doeltijdstip valt, uit de run die er op t al was
    run_t = har.run_time(t)
    loaded = har.load(run_t)
    h_img, h_title = None, 'HARMONIE: geen run'
    if loaded is not None:
        meta, d = loaded
        hc = int(math.ceil((t - run_t) / 3600 + lead / 60))
        rain = kk.hour_fields(meta, d, {}, 'som', 'neerslag_som', hc)
        if rain is not None:
            rr, cc = np.meshgrid(np.arange(r0, r1), np.arange(c0, c1), indexing='ij')
            h_img = har.at(rr, cc, rain)
            h_title = f'HARMONIE, run van {dt.datetime.fromtimestamp(run_t, UTC):%H} UTC:\nregen in het uur tot {hhmm(run_t + hc * 3600)}'
    fig, axes = plt.subplots(2, 3, figsize=(13.5, 9.2), dpi=80)
    panels = [(past[12], f'Een uur eerder ({hhmm(t - 3600)})', earlier[12], 'waar de bui toen was'),
              (past[6], f'Een half uur eerder ({hhmm(t - 1800)})', earlier[6], 'waar de bui toen was'),
              (now, f'Nu ({hhmm(t)}): plek P en bronpunt B', (br, bc), 'B'),
              (fc, f'Alleen verplaatst naar {hhmm(t + lead * 60)}', None, None),
              (truth, f'Gemeten om {hhmm(t + lead * 60)}', None, None),
              (h_img, h_title, None, None)]
    for ax, (img, title, mark, label) in zip(axes.ravel(), panels):
        if img is None:
            ax.set_axis_off()
            ax.set_title(title, fontsize=11)
            continue
        view = img if img.shape == (r1 - r0, c1 - c0) else img[r0:r1, c0:c1]
        ax.imshow(np.ma.masked_invalid(view), cmap=cmap, norm=norm, extent=(c0, c1, r1, r0), interpolation='nearest')
        ax.plot(c + 0.5, r + 0.5, marker='x', color='black', markersize=11, markeredgewidth=2.5)
        ax.annotate('P', (c + 0.5, r + 0.5), textcoords='offset points', xytext=(7, 7), fontsize=12, fontweight='bold')
        if mark is not None and np.isfinite(mark[0]):
            ax.plot(mark[1] + 0.5, mark[0] + 0.5, marker='o', markerfacecolor='none', markeredgecolor='black', markersize=9, markeredgewidth=2)
            if label == 'B':
                ax.annotate('B', (mark[1] + 0.5, mark[0] + 0.5), textcoords='offset points', xytext=(7, -14), fontsize=12, fontweight='bold')
                th = np.linspace(0, 2 * np.pi, 120)
                for km in (3, 10, 30):
                    ax.plot(mark[1] + 0.5 + km * np.cos(th), mark[0] + 0.5 + km * np.sin(th), color='black', linewidth=0.8, linestyle=':')
                ax.annotate('', xy=(c + 0.5, r + 0.5), xytext=(mark[1] + 0.5, mark[0] + 0.5), arrowprops={'arrowstyle': '->', 'color': 'black', 'lw': 1.2})
        ax.set_xlim(c0, c1)
        ax.set_ylim(r1, r0)
        ax.set_title(title, fontsize=11)
        ax.set_xticks([])
        ax.set_yticks([])
    lon, lat = nk.lonlat()
    fig.suptitle(f'{dt.datetime.fromtimestamp(t, UTC):%d-%m-%Y %H:%M} UTC, plek {lat[r, c]:.2f} N {lon[r, c]:.2f} O, {lead} minuten vooruit. '
                 f'Elk beeld is {c1 - c0} bij {r1 - r0} km. Kleur: mm per uur (lichtblauw 0,1, geel 10, rood 50). Grijs: geen meting.', fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    os.makedirs(os.path.dirname(png), exist_ok=True)
    fig.savefig(png)
    plt.close(fig)
    val = {k: float(a[li, 0]) for k, a in f.items()}
    val.update({'y': float(cols['y'][li, 0]), 'lat': float(lat[r, c]), 'lon': float(lon[r, c]), 'br': br, 'bc': bc,
                'adv': float(fc[r, c]) if np.isfinite(fc[r, c]) else float('nan')})
    return val


def num(x: float, d: int = 1) -> str:
    return 'onbekend' if not np.isfinite(x) else f'{x:.{d}f}'.replace('.', ',')


def describe(val: dict, lead: int) -> list[str]:
    """De belangrijkste kenmerken in gewone woorden."""
    v = val
    inside = v['bui_rand_km']
    where = (f'B ligt {num(inside)} km binnen de rand van een bui' if inside > 0 else
             'er is nergens een bui in beeld' if inside < -900 else f'B ligt {num(-inside)} km buiten de dichtstbijzijnde bui')
    lines = [
        f'Bronpunt B ligt {num(v["bron_afstand_km"], 0)} km van de plek. De regen beweegt daar met {num(v["bew_snelheid_kmu"], 0)} km per uur '
        f'({num(v["bew_oost_kmu"], 0)} naar het oosten, {num(-v["bew_zuid_kmu"], 0)} naar het noorden).',
        f'Bij B valt nu {num(v["r_bron"])} mm per uur. Binnen 10 km van B is {num(100 * v["r_nat10"], 0)} procent nat en is de hoogste sterkte '
        f'{num(v["r_max10"])} mm per uur. Binnen 30 km is {num(100 * v["r_nat30"], 0)} procent nat.',
        f'De bui: {where}. Die bui is {num(v["bui_opp_km2"], 0)} km2 groot, met {num(v["bui_max"])} mm per uur als hoogste sterkte, '
        f'en is {num(v["bui_lang"])} keer zo lang als breed. Binnen 50 km liggen {num(v["buien_binnen_50km"], 0)} buien.',
        f'Hetzelfde stukje lucht eerder, binnen 10 km: gemiddeld {num(v["r_gem10_m60"], 2)} mm per uur een uur geleden, '
        f'{num(v["r_gem10_m30"], 2)} een half uur geleden, {num(v["r_gem10_m15"], 2)} een kwartier geleden, {num(v["r_gem10"], 2)} nu.',
        f'De bui was een uur geleden {num(v["bui_opp_km2_m60"], 0)} km2, een half uur geleden {num(v["bui_opp_km2_m30"], 0)} km2, '
        f'nu {num(v["bui_opp_km2"], 0)} km2.',
        f'Verplaatsen werkte het afgelopen half uur rond B met raakscore {num(v["verplaatsen_raak_m30"], 2)} en het afgelopen uur met '
        f'{num(v["verplaatsen_raak_m60"], 2)}.',
        f'HARMONIE (run van {num(v["h_leeftijd_uur"])} uur oud) verwacht op de plek {num(v["h_regen"], 2)} mm in het uur van het doeltijdstip, '
        f'gemiddeld {num(v["h_regen_30"], 2)} mm binnen 30 km, en {num(100 * v["h_nat_30"], 0)} procent van dat gebied nat. '
        f'Nu is het model binnen 30 km van de plek {num(100 * abs(v["h_nat_min_radar"]), 0)} procentpunt '
        f'{"natter" if v["h_nat_min_radar"] > 0 else "droger"} dan de radar.',
        f'De lucht volgens HARMONIE: {num(v["h_temp_2m"])} graden, dauwpunt {num(v["h_dauwpunt_2m"])}, korrelhagel in de kolom '
        f'{num(v["h_korrelhagel"], 3)} (hoogste binnen 30 km {num(v["h_korrelhagel_max_30"], 3)}), wind op 300 m {num(v["h_wind_300m_kmu"], 0)} km per uur.',
        f'**Alleen verplaatsen zegt:** {num(v["adv"])} mm per uur op de plek over {lead} minuten. **Gemeten:** {num(v["y"])} mm per uur.',
    ]
    return lines


KINDS = [
    ('aangekomen', 'De bui kwam aan', 60, lambda a: (a['adv'] >= 1) & (a['y'] >= 1) & (a['opp'] >= 150) & (a['opp'] <= 6000)),
    ('opgelost', 'De bui loste op', 60, lambda a: (a['adv'] >= 1) & (a['y3'] < 0.1) & (a['nat10'] >= 0.4)),
    ('ontstaan', 'Er ontstond regen waar niets onderweg was', 60, lambda a: (a['adv'] < 0.1) & (a['max30'] < 0.1) & (a['y'] >= 1)),
    ('gegroeid', 'De bui groeide naar de plek toe', 60, lambda a: (a['adv'] < 0.1) & (a['rand'] <= -3) & (a['rand'] >= -15) & (a['y'] >= 1)),
    ('aangekomen-120', 'De bui kwam aan, twee uur vooruit', 120, lambda a: (a['adv'] >= 1) & (a['y'] >= 1) & (a['opp'] >= 150)),
    ('opgelost-120', 'De bui loste op, twee uur vooruit', 120, lambda a: (a['adv'] >= 1) & (a['y3'] < 0.1) & (a['nat10'] >= 0.4)),
    ('gegroeid-30', 'De bui groeide naar de plek toe, een half uur vooruit', 30, lambda a: (a['adv'] < 0.1) & (a['rand'] <= -3) & (a['rand'] >= -15) & (a['y'] >= 1)),
    ('droog-gebleven', 'Regen dichtbij, maar het bleef droog zoals verplaatsen zei', 60, lambda a: (a['adv'] < 0.1) & (a['rand'] >= -10) & (a['y3'] < 0.1)),
]


def kies(keys: list[str], out: str) -> None:
    X, names, m = kk.load(keys)
    col = lambda n: X[:, names.index(n)]  # noqa: E731
    a = {'adv': col('r_bron'), 'y': m['y'], 'y3': m['y_3x3'], 'opp': col('bui_opp_km2'), 'nat10': col('r_nat10'), 'max30': col('r_max30'),
         'rand': col('bui_rand_km')}
    rng = np.random.default_rng(20261215)
    used_days, lines = set(), ['# Uitgeschreven voorbeelden (fase B)', '',
                               'Per voorbeeld zes beelden en de belangrijkste kenmerken in gewone woorden. P is de plek, B het bronpunt: waar de '
                               'regen die straks boven P is, nu hangt. De gestippelde kringen om B zijn 3, 10 en 30 km. In de twee beelden van '
                               'eerder staat een rondje op de plek waar hetzelfde stukje lucht toen was. Tijden in UTC.', '']
    rad, har = nk.Radar(keep=3), kk.Harmonie()
    for slug, title, lead, cond in KINDS:
        idx = np.flatnonzero(cond(a) & (m['minuten'] == lead))
        day_of = lambda i: nk.radar_day(int(m['t'][i]))  # noqa: E731
        fresh = [i for i in idx if day_of(i) not in used_days]
        pool = fresh or list(idx)
        lines += [f'## {title}', '']
        if not pool:
            lines += ['Geen geval gevonden in deze maanden.', '']
            continue
        i = int(rng.choice(pool))
        used_days.add(day_of(i))
        t, r, c = int(m['t'][i]), int(m['rij'][i]), int(m['kolom'][i])
        png = f'{slug}.png'
        val = render(t, r, c, lead, os.path.join(out, png), rad, har)
        if val is None:
            lines += ['Niet te tekenen (een beeld ontbreekt).', '']
            continue
        lines += [f'{dt.datetime.fromtimestamp(t, UTC):%d-%m-%Y %H:%M} UTC, plek {num(val["lat"], 2)} N {num(val["lon"], 2)} O '
                  f'(radarcel rij {r}, kolom {c}), {lead} minuten vooruit. Uit {len(idx)} zulke gevallen.', '', f'![{title}]({png})', '']
        lines += [f'- {s}' for s in describe(val, lead)] + ['']
        print(f'{slug}: {dt.datetime.fromtimestamp(t, UTC):%Y-%m-%d %H:%M} rij {r} kolom {c} ({len(idx)} gevallen)', flush=True)
    with open(os.path.join(out, 'voorbeelden.md'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('\n'.join(lines))
    print('geschreven:', os.path.join(out, 'voorbeelden.md'))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('wat', choices=['kies', 'een'])
    ap.add_argument('args', nargs='*')
    ap.add_argument('--uit', required=True)
    a = ap.parse_args()
    if a.wat == 'kies':
        kies(a.args, a.uit)
    else:
        when, r, c, lead = a.args
        t = int(dt.datetime.fromisoformat(when).replace(tzinfo=UTC).timestamp())
        val = render(t, int(r), int(c), int(lead), os.path.join(a.uit, f'{when.replace(":", "")}-{r}-{c}-{lead}.png'))
        print('\n'.join(describe(val, int(lead))) if val else 'geen beelden')


if __name__ == '__main__':
    main()
