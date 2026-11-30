"""Leg de radar van de backend naast Buienradar, vakje voor vakje. Bedoeld voor tijdens een bui: valt de regen in
dezelfde vakjes van 5 minuten, en is hij even hard? (Bij de bouw op 30 november 2026 was het droog.)

    python -I backend/tools/vergelijk_buienradar.py [--api http://127.0.0.1:8080] [--lat 52.37 --lon 4.90]

Buienradar geeft per regel een waarde 0..255 en een tijd HH:MM in Nederlandse tijd; mm/u = 10^((waarde-109)/32).
De backend geeft per vakje de starttijd in UTC en mm/u. Het script zet beide op UTC."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import urllib.request
from zoneinfo import ZoneInfo

NL = ZoneInfo('Europe/Amsterdam')


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={'User-Agent': 'regen-vergelijk/0.1'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def buienradar(lat: float, lon: float, now: dt.datetime) -> dict[dt.datetime, float]:
    text = get(f'https://gpsgadget.buienradar.nl/data/raintext?lat={lat:.3f}&lon={lon:.3f}').decode()
    out = {}
    local_now = now.astimezone(NL)
    for line in text.split():
        if '|' not in line:
            continue
        val, hm = line.split('|')
        h, m = (int(x) for x in hm.split(':'))
        t = local_now.replace(hour=h, minute=m, second=0, microsecond=0)
        if (t - local_now).total_seconds() > 12 * 3600:
            t -= dt.timedelta(days=1)
        elif (t - local_now).total_seconds() < -12 * 3600:
            t += dt.timedelta(days=1)
        v = int(val)
        out[t.astimezone(dt.timezone.utc)] = 0.0 if v <= 0 else round(10 ** ((v - 109) / 32), 2)
    return out


def backend(api: str, lat: float, lon: float) -> tuple[dict[dt.datetime, float], str]:
    d = json.loads(get(f'{api.rstrip("/")}/v1/point?lat={lat:.3f}&lon={lon:.3f}'))
    nc = d.get('nowcast') or {}
    slots = {dt.datetime.fromisoformat(s['start'].replace('Z', '+00:00')): s['mmh'] for s in nc.get('slots', [])}
    return slots, f"{nc.get('file')} (uitgegeven {nc.get('issued')})"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--api', default='http://127.0.0.1:8080')
    ap.add_argument('--lat', type=float, default=52.37)
    ap.add_argument('--lon', type=float, default=4.90)
    a = ap.parse_args()
    now = dt.datetime.now(dt.timezone.utc)
    br = buienradar(a.lat, a.lon, now)
    kn, info = backend(a.api, a.lat, a.lon)
    print(f'Plek {a.lat:.3f}, {a.lon:.3f} · KNMI-bestand {info}')
    print('Tijd NL   Buienradar  KNMI   (mm/u, begin van het vakje)')
    both = 0
    for t in sorted(set(br) | set(kn)):
        b, k = br.get(t), kn.get(t)
        mark = '' if b is None or k is None else ('  <-- verschil' if abs((b or 0) - (k or 0)) >= max(0.5, 0.5 * max(b or 0, k or 0)) else '')
        both += b is not None and k is not None
        fmt = lambda v: '    -' if v is None else f'{v:5.2f}'  # noqa: E731
        print(f'{t.astimezone(NL):%H:%M}     {fmt(b)}      {fmt(k)}{mark}')
    nat_b = sum(1 for t, v in br.items() if v and v >= 0.1 and t in kn)
    nat_k = sum(1 for t, v in kn.items() if v and v >= 0.1 and t in br)
    print(f'{both} vakjes in beide; nat (>= 0,1 mm/u) bij Buienradar {nat_b}, bij KNMI {nat_k}')


if __name__ == '__main__':
    main()
