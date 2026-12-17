"""Kern van het eigen model (fase B, 15 december 2026): de radar uit het archief lezen, de beweging van de regen
bepalen, de regen verplaatsen en het bronpunt vinden.

    python backend/tools/nowcast_kern.py zelftest

Begrippen. Een beeld heeft de tijd van zijn einde (seconden sinds 1970, UTC, altijd op 5 minuten). Een stap is 5
minuten. De beweging v is (2, rij, kolom) in cellen per stap: v[0] naar het oosten (kolommen), v[1] naar het zuiden
(rijen, want rij 0 is het noorden). De verplaatsing D_n hoort bij n stappen vooruit: de regen die over n stappen boven
cel (rij, kolom) is, hangt nu boven (rij + D_n[1], kolom + D_n[0]). Dat punt is het bronpunt B van die cel.
Verplaatsen is dus: verwachting(cel) = beeld_nu(bronpunt). Het schema is dat van pysteps (semi-Lagrangiaans, met het
middelpunt van elke stap), hier uitgeschreven om de verplaatsing per stap te kunnen bewaren.

De beweging komt uit pysteps (Lucas-Kanade op de laatste vier beelden, zoals de standaard van pysteps)."""
from __future__ import annotations

import collections
import datetime as dt
import json
import os
import sys
import types

import numpy as np
from scipy.ndimage import map_coordinates

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))
import nowcast_archief as na  # noqa: E402
from regen_backend.geo import PolarStereographic  # noqa: E402

UTC = dt.timezone.utc
STEP = 300
NROWS, NCOLS = na.SHAPE
MAX_MMH = 600.0          # meer dan 50 mm in 5 minuten is een storing (zoals radar.read_rtcor en meet_nowcast.py)
WET = 0.1                # mm/u
TOP_KM = 18.0            # hoger reikt een bui hier niet; meer (tot 25,4 km gezien) is een storing
PROJ4 = '+proj=stere +lat_0=90 +lon_0=0 +lat_ts=60 +a=6378137 +b=6356752 +x_0=0 +y_0=0 +units=km'


def radar_grid():
    """Het vaste radarrooster, in de vorm die meet_nowcast.Common verwacht."""
    g = types.SimpleNamespace(proj=PolarStereographic(6378.137, 6356.752, 60.0, 0.0), px=1.0, py=-1.0, col_offset=0.0,
                              row_offset=3650.0, nrows=NROWS, ncols=NCOLS)
    assert abs(g.proj.e - na.GRID['e']) < 2e-5
    return g


_LONLAT = None


def lonlat() -> tuple[np.ndarray, np.ndarray]:
    """(lengte, breedte) van het midden van elke radarcel, (rij, kolom)."""
    global _LONLAT
    if _LONLAT is None:
        from pyproj import Proj
        cols, rows = np.meshgrid(np.arange(NCOLS), np.arange(NROWS))
        lon, lat = Proj(PROJ4)(cols + 0.5, -(rows + 0.5 + 3650.0), inverse=True)
        _LONLAT = lon.astype(np.float32), lat.astype(np.float32)
    return _LONLAT


def cell_of(lat: float, lon: float) -> tuple[int, int]:
    """(rij, kolom) van de radarcel waar een plek in ligt."""
    x, y = radar_grid().proj.forward(lat, lon)
    return int(np.floor(-y - 3650.0)), int(np.floor(x))


_NL = {}


def netherlands(rand_km: float = 0.0) -> np.ndarray:
    """(rij, kolom) bool: Nederland (land, IJsselmeer en de Zeeuwse wateren), met een rand van rand_km eromheen.
    Uit de lijnen van kaart.js (de kust en de landsgrens van het CBS, gemaakt door maak_kaart.py): die worden op het
    radarrooster getekend, en alles wat niet vanaf de rand van het beeld bereikbaar is, is Nederland. De Waddenzee hangt
    aan de Noordzee en valt er dus buiten; binnen een rand van 30 km zit ze er wel in."""
    if rand_km not in _NL:
        if 0.0 not in _NL:
            import re
            with open(os.path.join(HERE, '..', '..', 'kaart.js'), encoding='utf-8') as fh:
                text = fh.read()
            data = json.loads(re.search(r'const KAART = (\{.*\});', text, re.S).group(1))
            q = data['q']
            from pyproj import Proj
            proj = Proj(PROJ4)
            line = np.zeros((NROWS, NCOLS), bool)
            for key in ('rand', 'landsgrens'):
                for flat in data[key]:
                    pts = np.cumsum(np.array(flat, np.float64).reshape(-1, 2), axis=0) * q     # (lengte, breedte)
                    # punten dicht genoeg leggen dat er geen gaten in de lijn vallen (minder dan een halve cel)
                    seg = np.hypot(np.diff(pts[:, 0]) * 70, np.diff(pts[:, 1]) * 111)
                    dense = [pts[:1]]
                    for a, b, n in zip(pts[:-1], pts[1:], np.ceil(seg / 0.3).astype(int)):
                        dense.append(a + (b - a) * (np.arange(1, n + 1)[:, None] / n))
                    pts = np.concatenate(dense)
                    x, y = proj(pts[:, 0], pts[:, 1])
                    r, c = np.floor(-y - 3650.0).astype(int), np.floor(x).astype(int)
                    ok = (r >= 0) & (r < NROWS) & (c >= 0) & (c < NCOLS)
                    line[r[ok], c[ok]] = True
            from scipy import ndimage
            lab, _ = ndimage.label(~line)
            outside = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
            _NL[0.0] = ~np.isin(lab, outside[outside > 0])
        if rand_km:
            from scipy import ndimage
            _NL[rand_km] = ndimage.distance_transform_edt(~_NL[0.0]) <= rand_km
    return _NL[rand_km]


# ---------------------------------------------------------------- de radarfout van Den Helder (juni 2021 tot en met januari 2023)
# In die periode is het deel van het samengestelde beeld dat alleen de radar van Den Helder ziet, bij ongeveer een kwart
# van de beelden een kopie van het beeld 5 minuten ervoor (nooit twee op rij; product RAD_NL25_COR_H1.5_CM; daarna nooit
# meer). De beweging uit vier opeenvolgende beelden wordt daardoor twee keer te snel of bijna 0. Gevonden en nagekeken
# door twee agents op 17 december 2026 (verificatie/nowcast.md, "Toernooi").
_DH = None


def den_helder() -> np.ndarray:
    """De cellen die alleen Den Helder ziet: binnen 110 km van de radar en minstens 40 km dichter bij Den Helder dan bij
    Herwijnen."""
    global _DH
    if _DH is None:
        rr, cc = np.mgrid[0:NROWS, 0:NCOLS]
        d_dh, d_hw = np.hypot(rr - 331, cc - 333), np.hypot(rr - 458, cc - 369)
        _DH = (d_dh <= 110) & (d_hw - d_dh >= 40)
    return _DH


def is_copy(rad, t: int) -> bool:
    """Is het beeld van t in het gebied van Den Helder een kopie van dat van t - 5 min? Minstens 200 natte cellen in een van
    beide en minder dan 5 % ervan anders. Op februari 2023 tot en met mei 2026 nooit (0 van 19.595 paren)."""
    a, b = rad.raw(t), rad.raw(t - STEP)
    if a is None or b is None:
        return False
    m = den_helder()
    av, bv = a[m], b[m]
    wet = (av != na.MISSING) & (bv != na.MISSING) & ((av >= 1) | (bv >= 1))
    n = int(wet.sum())
    return n >= 200 and float((av[wet] != bv[wet]).mean()) < 0.05


def radar_day(t: int) -> dt.date:
    """De radardag (08:05 tot 08:00 UTC de dag erna) waarin het beeld met eindtijd t zit."""
    return (dt.datetime.fromtimestamp(t, UTC) - dt.timedelta(hours=8, minutes=5)).date()


class Radar:
    """Beelden uit het archief op tijd. Houdt hoogstens `keep` dagen in het geheugen (±310 MB per dag)."""

    def __init__(self, keep: int = 2):
        self.keep, self.days = keep, collections.OrderedDict()

    def _day(self, t: int):
        d = radar_day(t)
        if d not in self.days:
            path, entry = na.day_path(d), None
            if os.path.exists(path):
                with np.load(path) as z:
                    meta = json.loads(str(z['meta']))
                    if meta.get('versie', 0) >= 2:
                        r, times = z['r'], z['t']
                        nodata = (r == na.MISSING).reshape(len(r), -1).mean(1)
                        entry = (r, {int(x): i for i, x in enumerate(times)}, nodata, float(nodata.min()))
            self.days[d] = entry
            while len(self.days) > self.keep:
                self.days.popitem(last=False)
        self.days.move_to_end(d)
        return self.days[d]

    def raw(self, t: int) -> np.ndarray | None:
        e = self._day(t)
        return None if e is None or t not in e[1] else e[0][e[1][t]]

    def usable(self, t: int, slack: float = 0.03) -> bool:
        """Is het beeld er, met het gewone bereik van die dag? Een beeld waarin een radar ontbreekt, heeft een groter
        deel zonder meting; daar rekenen we niet mee."""
        e = self._day(t)
        return e is not None and t in e[1] and e[2][e[1][t]] <= e[3] + slack

    def mmh(self, t: int) -> np.ndarray | None:
        """mm/u (float32, NaN = geen meting), uitschieters afgekapt op 600 mm/u."""
        r = self.raw(t)
        if r is None:
            return None
        out = r.astype(np.float32) * np.float32(0.12)
        np.minimum(out, MAX_MMH, out=out)
        out[r == na.MISSING] = np.nan
        return out


class Hoogte:
    """De hoogte van de buien (km, NaN = buiten bereik, 0 = geen echo) op tijd, uit het archief. Een bestand is een
    kalenderdag; de tijd van een beeld is het moment van de meting."""

    def __init__(self, keep: int = 2):
        self.keep, self.days = keep, collections.OrderedDict()

    def km(self, t: int) -> np.ndarray | None:
        d = dt.datetime.fromtimestamp(t, UTC).date()
        if d not in self.days:
            path, entry = na.eth_path(d), None
            if os.path.exists(path):
                with np.load(path) as z:
                    entry = (z['h'], {int(x): i for i, x in enumerate(z['t'])})
            self.days[d] = entry
            while len(self.days) > self.keep:
                self.days.popitem(last=False)
        self.days.move_to_end(d)
        e = self.days[d]
        if e is None or t not in e[1]:
            return None
        h = e[0][e[1][t]]
        out = np.minimum(h.astype(np.float32) / np.float32(10), TOP_KM)
        out[h == 255] = np.nan
        return out


def motion(images: list[np.ndarray]) -> np.ndarray:
    """Beweging (2, rij, kolom) in cellen per stap uit opeenvolgende beelden in mm/u, oudste eerst. Geen beweging
    gevonden (bijna droog): overal 0, en verplaatsen is dan hetzelfde als laten hangen."""
    os.environ.setdefault('PYSTEPS_SILENT_IMPORT', '1')
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        from pysteps import motion as pm
        from pysteps.utils import transformation
        from pysteps.xarray_helpers import convert_input_to_xarray_dataset
    stack = np.stack([np.where(np.isfinite(i), i, 0.0) for i in images]).astype(np.float64)
    meta = {'projection': '+proj=stere +lat_0=90 +lon_0=0.0 +lat_ts=60.0 +a=6378137 +b=6356752 +x_0=0 +y_0=0', 'x1': 0.0,
            'y1': -4415000.0, 'x2': 700000.0, 'y2': -3650000.0, 'xpixelsize': 1000.0, 'ypixelsize': 1000.0, 'cartesian_unit': 'm',
            'yorigin': 'upper', 'institution': 'KNMI', 'accutime': 5.0, 'unit': 'mm/h', 'zerovalue': 0.0, 'threshold': WET,
            'zr_a': 200.0, 'zr_b': 1.6}
    ds = convert_input_to_xarray_dataset(stack, None, meta, dt.datetime(2000, 1, 1), STEP)
    out = pm.get_method('LK')(transformation.dB_transform(ds, threshold=WET, zerovalue=-15.0))
    v = np.stack([out['velocity_x'].values, out['velocity_y'].values]).astype(np.float32)
    return np.where(np.isfinite(v), v, 0.0).astype(np.float32)


_XY = None


def _xy() -> np.ndarray:
    global _XY
    if _XY is None:
        x, y = np.meshgrid(np.arange(NCOLS, dtype=np.float32), np.arange(NROWS, dtype=np.float32))
        _XY = np.stack([x, y])
    return _XY


def _sample_v(v: np.ndarray, d: np.ndarray) -> np.ndarray:
    xy = _xy()
    coords = [xy[1] + d[1], xy[0] + d[0]]
    return np.stack([map_coordinates(v[0], coords, order=1, mode='nearest', prefilter=False),
                     map_coordinates(v[1], coords, order=1, mode='nearest', prefilter=False)])


def displacements(v: np.ndarray, steps) -> dict[int, np.ndarray]:
    """{n: D_n} voor de gevraagde aantallen stappen. Zie de kop voor de betekenis."""
    want, last = set(int(s) for s in steps), int(max(steps))
    d = np.zeros_like(v)
    inc = v.copy()
    out = {}
    for n in range(1, last + 1):
        inc = _sample_v(v, d - inc / 2)
        d = d - inc
        if n in want:
            out[n] = d.copy()
        if n < last:
            inc = _sample_v(v, d)
    return out


def warp(field: np.ndarray, d: np.ndarray, cval: float = np.nan, order: int = 1) -> np.ndarray:
    """Het veld gezien vanaf het bronpunt van elke cel: veld(rij + D[1], kolom + D[0])."""
    xy = _xy()
    return map_coordinates(field, [xy[1] + d[1], xy[0] + d[0]], order=order, mode='constant', cval=cval, prefilter=False)


def source(d: np.ndarray, rows: np.ndarray, cols: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Het bronpunt (rij, kolom, als kommagetal) van de cellen (rows, cols)."""
    return rows + d[1, rows, cols], cols + d[0, rows, cols]


def zelftest() -> None:
    g = radar_grid()
    lon, lat = lonlat()
    # 1. heen en terug: pyproj (terug) tegen geo.PolarStereographic (heen)
    worst = 0.0
    for r, c in ((0, 0), (764, 699), (382, 350), (100, 600), (700, 50)):
        x, y = g.proj.forward(float(lat[r, c]), float(lon[r, c]))
        worst = max(worst, abs(x - (c + 0.5)), abs(-y - 3650.0 - (r + 0.5)))
        assert cell_of(float(lat[r, c]), float(lon[r, c])) == (r, c)
    assert worst < 0.01, worst
    print(f'rooster: heen en terug binnen {worst * 1000:.1f} m; hoeken {lat[0, 0]:.2f}N {lon[0, 0]:.2f}O tot {lat[-1, -1]:.2f}N {lon[-1, -1]:.2f}O')
    r, c = cell_of(52.10, 5.18)   # De Bilt
    print(f'De Bilt ligt in cel rij {r}, kolom {c}')
    assert 300 < r < 500 and 250 < c < 450
    # 2. de radardag
    f = lambda *a: int(dt.datetime(*a, tzinfo=UTC).timestamp())  # noqa: E731
    assert radar_day(f(2021, 7, 4, 8, 5)) == dt.date(2021, 7, 4) and radar_day(f(2021, 7, 5, 8, 0)) == dt.date(2021, 7, 4)
    assert radar_day(f(2021, 7, 5, 8, 5)) == dt.date(2021, 7, 5)
    # 3. verplaatsen met een vaste beweging: 2 cellen per stap naar het oosten, 1 naar het zuiden
    v = np.zeros((2, NROWS, NCOLS), np.float32)
    v[0], v[1] = 2.0, 1.0
    blob = np.zeros((NROWS, NCOLS), np.float32)
    blob[300:310, 200:210] = 5.0
    d = displacements(v, [6, 12])
    assert np.allclose(d[6][0], -12) and np.allclose(d[6][1], -6) and np.allclose(d[12][0], -24)
    fc = warp(blob, d[12])
    rr, cc = np.nonzero(fc > 2.5)
    assert (rr.min(), rr.max(), cc.min(), cc.max()) == (312, 321, 224, 233), (rr.min(), rr.max(), cc.min(), cc.max())
    br, bc = source(d[12], np.array([316]), np.array([228]))
    assert (br[0], bc[0]) == (304.0, 204.0)
    assert np.isnan(warp(blob, d[12])[5, 5])            # van buiten het beeld: geen meting
    print('verplaatsen: een vlek met 2 cellen per stap oost en 1 zuid ligt na 12 stappen 24 cellen oostelijker en 12 zuidelijker; bronpunt klopt')
    # 4. draaiende beweging: de verplaatsing volgt de kromming (middelpuntschema), heen en terug sluit
    yy, xx = np.mgrid[0:NROWS, 0:NCOLS].astype(np.float32)
    w = 0.01
    v[0], v[1] = -w * (yy - 382), w * (xx - 350)
    d = displacements(v, [24])[24]
    ang = 24 * w
    r0, c0 = 382 + 100, 350 + 0     # 100 cellen ten zuiden van het midden
    br, bc = source(d, np.array([r0]), np.array([c0]))
    # exact: het bronpunt is het punt, teruggedraaid over de hoek
    ex_r, ex_c = 382 + 100 * np.cos(ang), 350 + 100 * np.sin(ang)
    err = float(np.hypot(br[0] - ex_r, bc[0] - ex_c))
    assert err < 0.5, (br, bc, ex_r, ex_c)
    print(f'draaiing: bronpunt na 24 stappen binnen {err:.2f} cel van de exacte baan')
    # 5. beweging uit pysteps op een vlek die 3 cellen per stap naar het oosten en 1 naar het noorden schuift
    rng = np.random.default_rng(3)
    base = np.zeros((NROWS, NCOLS), np.float32)
    for _ in range(40):
        r, c, s = rng.integers(150, 600), rng.integers(100, 550), rng.uniform(4, 15)
        base += 8 * np.exp(-((yy - r) ** 2 + (xx - c) ** 2) / (2 * s * s))
    imgs = [np.roll(np.roll(base, 3 * k, axis=1), -1 * k, axis=0) for k in range(4)]
    v = motion(imgs)
    wet = imgs[-1] > 1
    print(f'beweging uit pysteps op een verschoven beeld: {np.median(v[0][wet]):.2f} oost, {np.median(v[1][wet]):.2f} zuid (verwacht 3,00 en -1,00)')
    assert abs(np.median(v[0][wet]) - 3) < 0.3 and abs(np.median(v[1][wet]) + 1) < 0.3
    # 6. een echte dag uit het archief
    rad = Radar()
    t = f(2021, 7, 5, 5, 55)
    img = rad.mmh(t)
    if img is None:
        print('archief: 4 juli 2021 is er niet (overgeslagen)')
    else:
        assert img.shape == (NROWS, NCOLS) and rad.usable(t) and np.nanmax(img) <= MAX_MMH
        print(f'archief: beeld van 5 juli 2021 05:55 UTC, {np.isnan(img).mean() * 100:.1f} % zonder meting, {np.nanmean(img >= WET) * 100:.1f} % nat, hoogste {np.nanmax(img):.0f} mm/u')
    print('zelftest geslaagd')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'zelftest':
        zelftest()
    else:
        print(__doc__)
