"""Reading the three KNMI sources: radar nowcast, 10-minute observations, warnings."""
import datetime as dt

import pytest

from conftest import (AMSTERDAM, AMSTERDAM_CELL, fog_part, fog_warning, square, write_observations, write_radar,
                      write_warnings)
from regen_backend.geo import PolarStereographic, haversine_km, point_in_polygon
from regen_backend.observations import clean_name, cloud_text, feels_like, is_offshore, read_observations, ww_text
from regen_backend.radar import parse_knmi_time, read_nowcast
from regen_backend.weather_warnings import read_warnings

UTC = dt.timezone.utc


# ---------------------------------------------------------------- geometry
def test_projection_hits_the_corners_of_the_knmi_grid():
    # geo_product_corners of the real file: (lon, lat) of LL, UL, UR, LR
    p = PolarStereographic(6378.137, 6356.752, 60, 0)
    for lon, lat, col, row in [(0, 49.362064, 0, 765), (0, 55.973602, 0, 0), (10.856453, 55.388973, 700, 0), (9.0093, 48.8953, 700, 765)]:
        x, y = p.forward(lat, lon)
        assert x == pytest.approx(col, abs=0.01) and -y - 3650 == pytest.approx(row, abs=0.01)


def test_haversine_amsterdam_utrecht():
    assert haversine_km(52.37, 4.90, 52.09, 5.12) == pytest.approx(34.6, abs=0.5)


def test_point_in_polygon_with_hole():
    outer = [(4.0, 52.0), (6.0, 52.0), (6.0, 53.0), (4.0, 53.0), (4.0, 52.0)]
    hole = [(4.8, 52.3), (5.0, 52.3), (5.0, 52.5), (4.8, 52.5), (4.8, 52.3)]
    assert point_in_polygon(52.7, 5.5, [outer, hole])
    assert not point_in_polygon(52.37, 4.90, [outer, hole])  # in the hole
    assert not point_in_polygon(51.5, 5.0, [outer, hole])   # outside


# ---------------------------------------------------------------- radar
def test_radar_point_series(tmp):
    r, c = AMSTERDAM_CELL
    path = write_radar(str(tmp / 'RAD_NL25_RAC_FM_202611301635.h5'), [
        ('30-NOV-2026;16:40:00.000', {(r, c): 100}),       # 1,00 mm in 5 min -> 12 mm/u
        ('30-NOV-2026;16:35:00.000', {(r, c): 1}),         # given out of order on purpose
        ('30-NOV-2026;16:45:00.000', {(r, c + 1): 500}),   # rain next door only
    ], missing_cells=[(r + 1, c)])
    nc = read_nowcast(path)
    assert nc.issued == dt.datetime(2026, 11, 30, 16, 35, tzinfo=UTC)
    assert nc.filename == 'RAD_NL25_RAC_FM_202611301635.h5'
    slots = nc.point(*AMSTERDAM)
    # a slot starts 5 minutes before the valid time of its image
    assert [s['start'].strftime('%H:%M') for s in slots] == ['16:30', '16:35', '16:40']
    assert [s['mmh'] for s in slots] == [0.12, 12.0, 0.0]


def test_radar_missing_and_outside(tmp):
    r, c = AMSTERDAM_CELL
    nc = read_nowcast(write_radar(str(tmp / 'r.h5'), [('30-NOV-2026;16:35:00.000', {})], missing_cells=[(r, c)]))
    assert nc.point(*AMSTERDAM)[0]['mmh'] is None
    assert nc.point(45.0, 0.0) is None  # Bordeaux: outside the grid


def test_radar_time_parsing():
    assert parse_knmi_time('01-MAR-2027;00:05:00.000') == dt.datetime(2027, 3, 1, 0, 5, tzinfo=UTC)


# ---------------------------------------------------------------- observations
END = (dt.datetime(2026, 11, 30, 16, 30, tzinfo=UTC) - dt.datetime(1950, 1, 1, tzinfo=UTC)).total_seconds()
STATIONS = [
    {'id': '06240', 'name': 'Schiphol Airport', 'lat': 52.3172, 'lon': 4.7897, 'ta': 6.1, 'rh': 99, 'pp': 1025.5,
     'ff': 5.9, 'dd': 187.7, 'fx': 9.1, 'vv': 3209, 'ww': 10, 'n': 8, 'qg': 1},
    {'id': '06233', 'name': 'Assendelft', 'lat': 52.4819, 'lon': 4.7258, 'ff': 5.3, 'vv': 1456, 'ww': 34},
    {'id': '06216', 'name': 'Hollandse Kust Zuid Alpha', 'lat': 52.32, 'lon': 4.04, 'ta': 7.4},
    {'id': '06299', 'name': 'Q4-C', 'lat': 52.4, 'lon': 4.2, 'ta': 8.0},
    {'id': '78990', 'name': 'Bonaire Airport', 'lat': 12.13, 'lon': -68.28, 'ta': 29.0},
    {'id': '06260', 'name': 'De Bilt', 'lat': 52.0989, 'lon': 5.1797, 'ta': 7.6, 'ff': 5.7, 'rh': 93, 'n': 3},
]


def test_observations_land_stations_only(tmp):
    ob = read_observations(write_observations(str(tmp / 'KMDS__OPER_P___10M_OBS_L2_202611301630.nc'), STATIONS, END))
    assert ob.time == dt.datetime(2026, 11, 30, 16, 30, tzinfo=UTC)
    assert [s['id'] for s in ob.stations] == ['06240', '06233', '06260']  # no platforms, no Caribbean


def test_observations_near_and_fields(tmp):
    ob = read_observations(write_observations(str(tmp / 'o.nc'), STATIONS, END))
    near = ob.near(*AMSTERDAM, 25)
    assert [s['name'] for s in near] == ['Schiphol', 'Assendelft']
    s = near[0]
    assert s['dist_km'] == pytest.approx(9.5, abs=0.1)
    assert (s['temp'], s['wind_ms'], s['visibility_m'], s['ww'], s['cloud_okta']) == (6.1, 5.9, 3209, 10, 8)
    assert s['desc'] == 'Nevel' and near[1]['desc'] == 'Mist'
    assert near[1]['temp'] is None and near[1]['feel'] is None
    debilt = [x for x in ob.stations if x['id'] == '06260'][0]
    assert debilt['desc'] == 'Half bewolkt'  # no weather code: from the cloud cover


def test_offshore_and_names():
    for sid, name in [('06203', 'P11-B'), ('06204', 'K14-FA-1C'), ('06208', 'AWG-1'), ('06999', 'J6-A'), ('06998', 'Buitengaats BG-OHVS2')]:
        assert is_offshore(sid, name), name
    for sid, name in [('06240', 'Schiphol Airport'), ('06235', 'De Kooy Airport'), ('06251', 'Hoorn Terschelling'), ('06237', 'Nieuw-Vennep')]:
        assert not is_offshore(sid, name), name
    assert clean_name('Groningen Airport Eelde') == 'Groningen Eelde'


@pytest.mark.parametrize('ww,text', [(0, None), (2, None), (10, 'Nevel'), (21, None), (33, 'Mist'), (51, 'Motregen'),
                                     (61, 'Lichte regen'), (63, 'Zware regen'), (66, 'IJzel (onderkoelde regen)'),
                                     (71, 'Lichte sneeuw'), (81, 'Regenbuien'), (89, 'Hagel'), (92, 'Onweer'), (None, None)])
def test_weather_code_words(ww, text):
    assert ww_text(ww) == text


def test_weather_words_fit_the_app():
    """The app's descKind must read every word the backend can give (same regexes as app.js)."""
    import re
    rain, clear = re.compile('regen|bui|sneeuw|hagel|onweer'), re.compile('onbewolkt|zonnig|helder')
    for w in range(100):
        t = ww_text(w)
        if t and w >= 40 and w not in (99,):
            assert rain.search(t.lower()), (w, t)
    assert clear.search(cloud_text(0).lower())
    assert cloud_text(9) is None


def test_feels_like_matches_buienradar():
    # Buienradar 30 nov 17:40: Schiphol 6,2 °C, 5,9 m/s -> 2,4; Eindhoven 6,8 °C, 4,1 m/s -> 4,0
    assert feels_like(6.2, 5.9, 98) == pytest.approx(2.4, abs=0.15)
    assert feels_like(6.8, 4.1, 87) == pytest.approx(4.0, abs=0.15)
    assert feels_like(15.0, 5.0, 80) == 15.0          # no wind chill above 10 °C
    assert feels_like(32.0, 2.0, 60) > 32             # heat index
    assert feels_like(None, 5.0, 80) is None


# ---------------------------------------------------------------- warnings
def test_warnings_cover_point_and_period(tmp):
    lat, lon = AMSTERDAM
    path = write_warnings(str(tmp / 'w.json'), '2026-11-29T23:42:46.359987Z', [
        fog_warning([fog_part([[square(lat, lon, 0.3)]])]),
        fog_warning([fog_part([[square(51.0, 5.7, 0.3)]], color='orange')]),           # Limburg only
        fog_warning([fog_part([[square(lat, lon, 0.3)]], color='red')], status='cancelled'),
    ])
    w = read_warnings(path)
    assert w.issued == dt.datetime(2026, 11, 29, 23, 42, 46, 359987, tzinfo=UTC)
    now = dt.datetime(2026, 11, 30, 3, 0, tzinfo=UTC)
    a = w.at(lat, lon, now)
    assert len(a) == 1 and a[0]['color_nl'] == 'geel' and a[0]['phenomenon_nl'] == 'mist'
    assert a[0]['onset'] == '2026-11-29T18:00:00Z' and a[0]['expires'] == '2026-11-30T09:00:00Z'
    assert a[0]['headline'] == 'Plaatselijk dichte mist.' and a[0]['instruction'] == 'Rijd langzamer.'
    assert w.at(lat, lon, dt.datetime(2026, 11, 30, 9, 0, tzinfo=UTC)) == []   # expired
    assert w.at(51.0, 5.7, now)[0]['color'] == 'orange'


def test_warnings_upcoming_and_order(tmp):
    lat, lon = AMSTERDAM
    w = read_warnings(write_warnings(str(tmp / 'w.json'), '2026-11-30T05:30:00Z', [
        fog_warning([fog_part([[square(lat, lon, 0.3)]], onset='2026-11-30T20:00:00Z', expires='2026-12-01T06:00:00Z'),
                     fog_part([[square(lat, lon, 0.3)]], color='orange', onset='2026-12-01T00:00:00Z', expires='2026-12-01T04:00:00Z')]),
    ]))
    a = w.at(lat, lon, dt.datetime(2026, 11, 30, 12, 0, tzinfo=UTC))
    assert [x['color'] for x in a] == ['orange', 'yellow']  # most severe first, also when it starts later


def test_empty_heartbeat(tmp):
    w = read_warnings(write_warnings(str(tmp / 'w.json'), '2026-11-30T05:30:04Z', []))
    assert w.parts == [] and w.at(*AMSTERDAM, dt.datetime(2026, 11, 30, 6, 0, tzinfo=UTC)) == []
