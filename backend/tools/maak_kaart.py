"""Maakt de ondergrond van de windkaart: kaart.js met de kust, de landsgrenzen en de provinciegrenzen als lijnen.

    python backend/tools/maak_kaart.py <map met bronbestanden> <uitvoer, bv. kaart.js>

Bronbestanden (zelf ophalen, ze staan niet in de repo):
- provincies.json: de provincies van het CBS, gegeneraliseerd (de vorm van het land, dus zonder IJsselmeer en
  Waddenzee), als GeoJSON in WGS84 van PDOK:
  https://service.pdok.nl/cbs/gebiedsindelingen/2026/wfs/v1_0?service=WFS&version=2.0.0&request=GetFeature
  &typeName=gebiedsindelingen:provincie_gegeneraliseerd&outputFormat=application/json&srsName=EPSG:4326
  (CBS en Kadaster, CC BY 4.0)
- ne_10m_coastline.geojson, ne_10m_minor_islands_coastline.geojson, ne_10m_admin_0_boundary_lines_land.geojson en
  ne_10m_admin_0_countries.geojson van Natural Earth (publiek domein),
  https://github.com/nvkelso/natural-earth-vector/tree/master/geojson

Nederland komt van het CBS: de buitenrand van de provincies is de kust plus de landsgrens, wat twee provincies delen
is een provinciegrens. Elke grens staat er één keer in en wordt één keer vereenvoudigd, zodat buren op elkaar blijven
passen. België, Frankrijk en Duitsland komen van Natural Earth; het Nederlandse deel van die kustlijn vervalt, en
de losse einden sluiten aan op het dichtstbijzijnde punt van het CBS.

Voor een kaart met land en zee (de regenkaart): de lijnen van `rand` en `landsgrens` sluiten samen tot de ringen van
Nederland, dus de app kan het land vullen zonder dat het er nog eens in staat. `buitenland` zijn de vlakken van
België, Duitsland, Frankrijk en Luxemburg. Hun grens met Nederland is die van Natural Earth en wijkt tot een
kilometer af van die van het CBS; de app dekt die kier af met een brede streep onder `landsgrens`.

De lijnen staan als gehele getallen in stappen van Q graden: per lijn het eerste punt (lengte, breedte) en daarna
de verschillen met het vorige punt. Alleen de standaardbibliotheek."""
from __future__ import annotations

import json
import math
import os
import sys

NL_BOX = (50.4, 54.0, 2.6, 7.8)      # lat min, lat max, lon min, lon max: harmonie.NL_BOX
MARGIN = 0.15                        # zo ver buiten het gebied lopen de lijnen door, zodat ze de rand halen
Q = 0.0005                           # graden per stap: 35 m oost-west, 55 m noord-zuid
TOL_KM = 0.10                        # vereenvoudigen: geen punt wijkt meer af dan dit
NEAR_NL_KM = 3.0                     # kust van Natural Earth zo dicht bij het CBS-land is Nederlandse kust: weg
SNAP_KM = 6.0                        # een los einde sluit aan op het CBS als dat binnen deze afstand ligt
MIN_ISLAND_KM = 1.2                  # omtrek: kleinere losse ringen (zandplaten, havenhoofden) vervallen
MIN_HOLE_KM = 14.0                   # omtrek: kleinere gaten in het land (de Belgische enclaves van Baarle) vervallen
BORDER_KM = 2.5                      # rand van Nederland zo dicht bij de landsgrens van Natural Earth is landsgrens
NEIGHBOURS = ('Belgium', 'Germany', 'France', 'Luxembourg')
KX, KY = 111.32 * math.cos(math.radians(52.2)), 111.32   # km per graad

PLACES = [   # naam, breedte, lengte, rang (1 = altijd, 2 = pas bij inzoomen)
    ('Amsterdam', 52.373, 4.893, 1), ('Rotterdam', 51.922, 4.480, 1), ('Groningen', 53.219, 6.567, 1),
    ('Maastricht', 50.851, 5.690, 1), ('Utrecht', 52.091, 5.122, 1), ('Eindhoven', 51.441, 5.478, 1),
    ('Zwolle', 52.516, 6.083, 1), ('Middelburg', 51.499, 3.613, 1), ('Leeuwarden', 53.201, 5.799, 1),
    ('Den Haag', 52.078, 4.300, 2), ('Arnhem', 51.985, 5.899, 2), ('Den Helder', 52.958, 4.760, 2),
    ('Enschede', 52.221, 6.894, 2), ('Breda', 51.589, 4.776, 2), ('Lelystad', 52.518, 5.471, 2),
    ('Assen', 52.993, 6.562, 2), ('Den Bosch', 51.690, 5.303, 2), ('Venlo', 51.370, 6.172, 2),
    ('Antwerpen', 51.220, 4.402, 2), ('Brussel', 50.847, 4.357, 2), ('Gent', 51.054, 3.722, 2),
    ('Luik', 50.633, 5.567, 2), ('Münster', 51.962, 7.626, 2), ('Düsseldorf', 51.227, 6.773, 2),
    ('Emden', 53.367, 7.206, 2),
]


def km(a, b) -> float:
    return math.hypot((a[0] - b[0]) * KX, (a[1] - b[1]) * KY)


def load(folder: str, name: str) -> dict:
    with open(os.path.join(folder, name), encoding='utf-8') as f:
        return json.load(f)


def geo_lines(geom: dict):
    t, c = geom['type'], geom['coordinates']
    if t == 'LineString':
        yield c
    elif t in ('MultiLineString', 'Polygon'):
        yield from c
    elif t == 'MultiPolygon':
        for p in c:
            yield from p


def simplify(pts: list, tol_km: float) -> list:
    """Douglas-Peucker; the ends stay. For a closed ring the point farthest from the start stays too."""
    n = len(pts)
    if n < 3:
        return pts
    keep = [False] * n
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    if pts[0] == pts[-1]:
        far = max(range(n), key=lambda i: km(pts[0], pts[i]))
        keep[far] = True
        stack = [(0, far), (far, n - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        ax, ay = pts[a][0] * KX, pts[a][1] * KY
        dx, dy = pts[b][0] * KX - ax, pts[b][1] * KY - ay
        d2 = dx * dx + dy * dy
        worst, wi = 0.0, -1
        for i in range(a + 1, b):
            px, py = pts[i][0] * KX - ax, pts[i][1] * KY - ay
            if d2 == 0:
                d = math.hypot(px, py)
            else:
                t = max(0.0, min(1.0, (px * dx + py * dy) / d2))
                d = math.hypot(px - t * dx, py - t * dy)
            if d > worst:
                worst, wi = d, i
        if worst > tol_km:
            keep[wi] = True
            stack += [(a, wi), (wi, b)]
    return [p for p, k in zip(pts, keep) if k]


class Near:
    """Points in a grid of cells, to ask for the nearest one within a few km."""

    def __init__(self, pts, cell=0.08):
        self.cell, self.grid = cell, {}
        for p in pts:
            self.grid.setdefault((int(p[0] / cell), int(p[1] / cell)), []).append(p)

    def nearest(self, p, within_km: float):
        best, bd = None, within_km
        r = int(within_km / (self.cell * KX)) + 1
        cx, cy = int(p[0] / self.cell), int(p[1] / self.cell)
        for i in range(cx - r, cx + r + 1):
            for j in range(cy - r, cy + r + 1):
                for q in self.grid.get((i, j), ()):
                    d = km(p, q)
                    if d <= bd:
                        best, bd = q, d
        return best


def netherlands(prov: dict) -> tuple[list, list]:
    """(outer lines, province borders) from the provinces: every segment once, chained to lines between the points
    where three lines meet, then simplified."""
    seg = {}   # (a, b) with a < b -> number of provinces that have it
    hole = set()   # the segments of the inner rings: a hole in a province
    for ft in prov['features']:
        g = ft['geometry']
        for poly in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]):
            for n, ring in enumerate(poly):
                r = [(round(x, 6), round(y, 6)) for x, y, *_ in ring]
                for a, b in zip(r, r[1:]):
                    if a != b:
                        k = (a, b) if a < b else (b, a)
                        seg[k] = seg.get(k, 0) + 1
                        if n:
                            hole.add(k)
    out = {1: [], 2: []}
    for cls in (1, 2):
        mine = [k for k, n in seg.items() if min(n, 2) == cls]
        adj = {}
        for a, b in mine:
            adj.setdefault(a, []).append(b)
            adj.setdefault(b, []).append(a)
        # a line ends where it does not simply go on: at a fork, an end, or where a line of the other kind joins
        other = set()
        for (a, b), n in seg.items():
            if min(n, 2) != cls:
                other.add(a)
                other.add(b)
        node = {p for p, nb in adj.items() if len(nb) != 2 or p in other}
        done = set()

        def walk(a, b):
            line = [a, b]
            done.add((a, b) if a < b else (b, a))
            while line[-1] not in node:
                cur, prev = line[-1], line[-2]
                nxt = [q for q in adj[cur] if q != prev]
                if not nxt:
                    break
                k = (cur, nxt[0]) if cur < nxt[0] else (nxt[0], cur)
                if k in done:
                    break
                done.add(k)
                line.append(nxt[0])
            return line

        for a in sorted(node):
            for b in adj[a]:
                if ((a, b) if a < b else (b, a)) not in done:
                    out[cls].append(walk(a, b))
        for a, b in sorted(mine):     # what is left are closed rings without a node: islands
            if (a, b) not in done:
                line = walk(a, b)
                if line[0] != line[-1]:
                    line.append(line[0])
                out[cls].append(line)
    outer = []
    for ln in out[1]:
        closed = ln[0] == ln[-1]
        size = sum(km(a, b) for a, b in zip(ln, ln[1:]))
        if closed and size < MIN_ISLAND_KM:
            continue
        if closed and size < MIN_HOLE_KM and all(((a, b) if a < b else (b, a)) in hole for a, b in zip(ln, ln[1:])):
            continue      # a small hole in the land: left out, so the land is filled there
        s = simplify(ln, TOL_KM)
        if not closed or len(s) >= 4:
            outer.append(s)
    return outer, [simplify(ln, TOL_KM) for ln in out[2]]


def in_box(p, m=MARGIN) -> bool:
    return NL_BOX[2] - m <= p[0] <= NL_BOX[3] + m and NL_BOX[0] - m <= p[1] <= NL_BOX[1] + m


def runs(pts: list, ok) -> list:
    """The stretches of a line whose points pass `ok`, each with whether it was cut at its start and at its end."""
    out, cur, cut_start = [], [], False
    for i, p in enumerate(pts):
        if ok(p):
            if not cur:
                cut_start = i > 0
            cur.append(p)
        elif cur:
            out.append((cur, cut_start, True))
            cur = []
    if cur:
        out.append((cur, cut_start, False))
    return out


def split_outline(folder: str, outer: list) -> tuple[list, list]:
    """(coast, land border) of the Dutch outline: a stretch is border where it runs within BORDER_KM of the Dutch
    land border of Natural Earth. The lines are cut where the kind changes, so together they still close."""
    pts = []
    for ft in load(folder, 'ne_10m_admin_0_boundary_lines_land.geojson')['features']:
        pr = ft['properties']
        if 'Netherlands' not in (pr.get('ADM0_LEFT'), pr.get('ADM0_RIGHT')):
            continue
        for raw in geo_lines(ft['geometry']):
            for a, b in zip(raw, raw[1:]):                # a point every 0,4 km along the border
                n = max(1, int(km(a, b) / 0.4))
                pts += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)]
    near = Near(pts)
    coast, border = [], []
    for ln in outer:
        kind = [near.nearest(p, BORDER_KM) is not None for p in ln]
        start = 0
        for i in range(1, len(ln)):
            if i == len(ln) - 1 or kind[i] != kind[i - 1]:
                seg = ln[start:i + 1]
                if len(seg) >= 2:
                    (border if kind[i - 1] else coast).append(seg)
                start = i
    return coast, border


def clip_ring(ring: list, m=MARGIN) -> list:
    """Sutherland-Hodgman: the ring inside the box plus margin (the cut runs along the edge of the box, out of sight)."""
    x0, x1, y0, y1 = NL_BOX[2] - m, NL_BOX[3] + m, NL_BOX[0] - m, NL_BOX[1] + m
    for axis, lim, keep_low in ((0, x0, False), (0, x1, True), (1, y0, False), (1, y1, True)):
        out = []
        inside = (lambda p: p[axis] <= lim) if keep_low else (lambda p: p[axis] >= lim)
        for a, b in zip(ring, ring[1:] + ring[:1]):
            if inside(a) != inside(b):
                t = (lim - a[axis]) / (b[axis] - a[axis])
                out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
            if inside(b):
                out.append(b)
        ring = out
        if len(ring) < 3:
            return []
    return ring


def neighbours(folder: str) -> list:
    """The land of the neighbouring countries as rings (outlines only: their lakes do not matter here)."""
    rings = []
    for ft in load(folder, 'ne_10m_admin_0_countries.geojson')['features']:
        if ft['properties'].get('ADMIN') not in NEIGHBOURS:
            continue
        g = ft['geometry']
        for poly in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]):
            ring = [(round(x, 6), round(y, 6)) for x, y, *_ in poly[0]]
            if ring[0] == ring[-1]:
                ring = ring[:-1]
            if not any(in_box(p) for p in ring):
                continue
            ring = clip_ring(ring)
            if len(ring) >= 3 and sum(km(a, b) for a, b in zip(ring, ring[1:] + ring[:1])) >= MIN_ISLAND_KM:
                rings.append(ring + ring[:1])
    return rings


def abroad(folder: str, nl_outer: list) -> tuple[list, list]:
    """(coast, borders) outside the Netherlands from Natural Earth, joined to the outline of the CBS."""
    near = Near([p for ln in nl_outer for p in ln])
    coast = []
    for name in ('ne_10m_coastline.geojson', 'ne_10m_minor_islands_coastline.geojson'):
        for ft in load(folder, name)['features']:
            for raw in geo_lines(ft['geometry']):
                pts = [(round(x, 6), round(y, 6)) for x, y, *_ in raw]
                if not any(in_box(p) for p in pts):
                    continue
                for part, _, _ in runs(pts, in_box):
                    for ln, cs, ce in runs(part, lambda p: near.nearest(p, NEAR_NL_KM) is None):
                        if cs and (q := near.nearest(ln[0], SNAP_KM)):
                            ln = [q] + ln
                        if ce and (q := near.nearest(ln[-1], SNAP_KM)):
                            ln = ln + [q]
                        if len(ln) >= 2 and sum(km(a, b) for a, b in zip(ln, ln[1:])) >= MIN_ISLAND_KM:
                            coast.append(simplify(ln, TOL_KM))
    borders = []
    for ft in load(folder, 'ne_10m_admin_0_boundary_lines_land.geojson')['features']:
        pr = ft['properties']
        if 'Netherlands' in (pr.get('ADM0_LEFT'), pr.get('ADM0_RIGHT')):
            continue      # the CBS has it, finer
        for raw in geo_lines(ft['geometry']):
            pts = [(round(x, 6), round(y, 6)) for x, y, *_ in raw]
            for ln, _, _ in runs(pts, in_box):
                if len(ln) < 2:
                    continue
                for end in (0, -1):   # the three-country points: onto the Dutch border
                    q = near.nearest(ln[end], NEAR_NL_KM)
                    if q:
                        ln[end] = q
                borders.append(simplify(ln, TOL_KM))
    return coast, borders


def encode(lines: list) -> list:
    out = []
    for ln in lines:
        q = [(round(x / Q), round(y / Q)) for x, y in ln]
        flat, prev = [q[0][0], q[0][1]], q[0]
        for p in q[1:]:
            if p != prev:
                flat += [p[0] - prev[0], p[1] - prev[1]]
                prev = p
        if len(flat) >= 4:
            out.append(flat)
    return out


def main(folder: str, target: str) -> None:
    outer, prov = netherlands(load(folder, 'provincies.json'))
    coast, borders = abroad(folder, outer)
    nl_coast, nl_border = split_outline(folder, outer)
    data = {
        'q': Q, 'box': list(NL_BOX),
        'rand': encode(nl_coast),        # Nederland: de kust (met IJsselmeer, Waddenzee en de Zeeuwse wateren)
        'landsgrens': encode(nl_border), # Nederland: de grens met België en Duitsland; sluit aan op `rand`
        'buitenland': encode(neighbours(folder)),   # het land van België, Duitsland, Frankrijk en Luxemburg, als ringen
        'provincie': encode(prov),       # provinciegrenzen
        'kust': encode(coast),           # kust van België, Frankrijk en Duitsland
        'grens': encode(borders),        # landsgrenzen buiten Nederland
        'plaatsen': [[n, la, lo, r] for n, la, lo, r in PLACES],
    }
    body = json.dumps(data, separators=(',', ':'), ensure_ascii=False)
    with open(target, 'w', encoding='utf-8', newline='\n') as f:
        f.write('/* De ondergrond van de windkaart: lijnen in stappen van q graden (eerste punt, daarna verschillen).\n'
                '   Gemaakt door backend/tools/maak_kaart.py. Nederland: CBS en Kadaster (CC BY 4.0), gegeneraliseerde\n'
                '   provinciegrenzen via PDOK; daarbuiten: Natural Earth (publiek domein). */\n'
                f'const KAART = {body};\n')
    n = {k: (len(data[k]), sum(len(v) // 2 for v in data[k])) for k in ('rand', 'landsgrens', 'provincie', 'kust', 'grens', 'buitenland')}
    print(f'{target}: {os.path.getsize(target) / 1024:.0f} kB;', ', '.join(f'{k} {a} lijnen {b} punten' for k, (a, b) in n.items()))


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
