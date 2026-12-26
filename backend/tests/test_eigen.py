"""The own model in the bars (eigen.py): which bar shows what, the two files shared with regen-nowcast, the fallback to
the KNMI nowcast and the switch in the request."""
import datetime as dt
import json
import os

import pytest
from starlette.testclient import TestClient

from conftest import AMSTERDAM, AMSTERDAM_CELL
from regen_backend import eigen
from regen_backend.api import create_app, point_json
from regen_backend.eigen import KEEP, MAX_AGE, MAX_CELLS, OwnNowcast, own_mmh
from test_api import filled_store

UTC = dt.timezone.utc
LEADS = [15, 30, 45, 60, 75, 90, 105, 120]
USUAL = {'licht': 0.24, 'vanaf1': 1.92}
KEY = f'{AMSTERDAM_CELL[0]},{AMSTERDAM_CELL[1]}'


@pytest.fixture
def own(tmp_path):
    return OwnNowcast(str(tmp_path / 'plekken.json'), str(tmp_path / 'uitkomst.json'))


def result(own, t, classes, key=KEY, **more):
    with open(own.result_path + '.part', 'w', encoding='utf-8') as fh:      # as nowcast_server.publish does
        json.dump({'t': t, 'minuten': LEADS, 'gewoon': USUAL, 'cellen': {key: classes}, **more}, fh)
    os.replace(own.result_path + '.part', own.result_path)


def bars(t0, mmh, n=24):
    start = dt.datetime.fromtimestamp(t0, UTC)
    return [{'start': start + dt.timedelta(minutes=5 * k), 'mmh': mmh} for k in range(n)]


@pytest.mark.parametrize('knmi, cls, shown', [
    (0.0, 0, 0.0), (0.05, 0, 0.05), (0.4, 0, 0.0), (3.0, 0, 0.0),        # dry
    (0.0, 1, 0.24), (0.05, 1, 0.24), (0.1, 1, 0.1), (0.99, 1, 0.99), (3.0, 1, 0.24),   # light
    (0.0, 2, 1.92), (0.4, 2, 1.92), (1.0, 2, 1.0), (7.5, 2, 7.5)])       # from 1 mm/h
def test_amount_stays_in_the_class_of_the_model(knmi, cls, shown):
    assert own_mmh(knmi, 3600, 0, [cls] * 8, LEADS, USUAL) == shown


def test_first_quarter_past_two_hours_and_missing_stay_knmi():
    f = lambda minutes, v=0.4: own_mmh(v, minutes * 60, 0, [0] * 8, LEADS, USUAL)  # noqa: E731
    assert [f(5), f(10), f(15)] == [0.4] * 3 and f(20) == 0.0
    assert f(120) == 0.0 and f(125) == 0.4
    assert f(60, None) is None


def test_every_bar_takes_the_nearest_quarter():
    cls = [2, 0, 1, 0, 1, 0, 1, 2]
    got = [own_mmh(0.0, m * 60, 0, cls, LEADS, USUAL) for m in range(20, 125, 5)]
    want = [cls[min(range(8), key=lambda k: abs(LEADS[k] - m))] for m in range(20, 125, 5)]
    assert got == [{0: 0.0, 1: 0.24, 2: 1.92}[c] for c in want]


def test_asked_cells_go_to_the_file_and_leave_it_after_two_hours(own):
    own.ask((1, 2), 1000)
    own.ask((3, 4), 1010)                                    # a new cell is written at once
    assert json.load(open(own.asked_path)) == [[1, 2, 1000], [3, 4, 1010]]
    own.ask((1, 2), 1020)                                    # one that is there already is not
    assert json.load(open(own.asked_path)) == [[1, 2, 1000], [3, 4, 1010]]
    own.ask((1, 2), 1080)
    assert json.load(open(own.asked_path)) == [[3, 4, 1010], [1, 2, 1080]]
    own.ask((5, 6), 1010 + KEEP + 1)
    assert json.load(open(own.asked_path)) == [[1, 2, 1080], [5, 6, 1010 + KEEP + 1]]


def test_cells_leave_the_file_when_nobody_asks_any_more(own):
    own.ask((1, 2), 1000)
    own.ask((3, 4), 1300)
    own.status(1000 + KEEP)                                  # /health, every five minutes
    assert json.load(open(own.asked_path)) == [[1, 2, 1000], [3, 4, 1300]]
    own.status(1000 + KEEP + 1)
    assert json.load(open(own.asked_path)) == [[3, 4, 1300]] and list(own.cells) == [(3, 4)]
    own.status(1300 + KEEP + 1)
    assert json.load(open(own.asked_path)) == [] and not own.cells


def test_at_most_so_many_cells_the_last_asked(own):
    for k in range(MAX_CELLS + 30):
        own.ask((k, 0), 1000 + k)
    cells = json.load(open(own.asked_path))
    assert len(cells) == MAX_CELLS == len(own.cells) and cells[-1][0] == MAX_CELLS + 29 and cells[0][0] == 30


def test_no_directory_is_no_error(tmp_path):
    own = OwnNowcast(str(tmp_path / 'weg' / 'a.json'), str(tmp_path / 'weg' / 'b.json'))
    own.ask((1, 2), 1000)
    b = bars(1000, 0.4)
    assert own.slots((1, 2), b, 1000) == (b, None) and own.status(1000) == {'age_minutes': None, 'fresh': False}


def test_result_is_used_until_it_is_too_old(own):
    t = 1_800_000_000
    b = bars(t, 0.4)
    result(own, t, [0] * 8)
    slots, at = own.slots(AMSTERDAM_CELL, b, t + 120)
    assert at == t and [s['mmh'] for s in slots] == [0.4] * 3 + [0.0] * 21
    assert own.slots(AMSTERDAM_CELL, b, t + MAX_AGE)[1] == t
    assert own.slots(AMSTERDAM_CELL, b, t + MAX_AGE + 1) == (b, None)
    assert own.slots((1, 1), b, t + 120) == (b, None)        # another cell
    result(own, t + 300, [2] * 8)                            # a new file is read again
    slots, at = own.slots(AMSTERDAM_CELL, bars(t + 300, 0.4), t + 420)
    assert at == t + 300 and [s['mmh'] for s in slots] == [0.4] * 3 + [1.92] * 21


@pytest.mark.parametrize('text', ['', '{"t": 1', '[]', '{}', '{"t": null, "cellen": {"%s": [1]}}' % KEY, '{"t": 1800000000, "cellen": {"%s": [1]}}' % KEY,
                                  '{"t": 1800000000, "cellen": [], "minuten": [15]}'])
def test_a_broken_file_shows_the_knmi(own, text):
    with open(own.result_path, 'w') as fh:
        fh.write(text)
    b = bars(1_800_000_000, 0.4)
    assert own.slots(AMSTERDAM_CELL, b, 1_800_000_060) == (b, None)
    own.status(1_800_000_060)


def test_point_json_with_the_model(tmp_path, own):
    store, _ = filled_store(tmp_path)
    plain = point_json(store, *AMSTERDAM)
    first = point_json(store, *AMSTERDAM, own=own)
    assert first['nowcast'].pop('model') is None             # asked, not there yet: the KNMI's bars
    assert first['nowcast']['slots'] == plain['nowcast']['slots']
    assert json.load(open(own.asked_path))[0][:2] == list(AMSTERDAM_CELL)
    t = store.get('nowcast').data_time.timestamp() - 1200     # so that the three bars of the test are past 15 minutes
    now = dt.datetime.fromtimestamp(t + 600, UTC)
    result(own, t, [0] * 8)
    d = point_json(store, *AMSTERDAM, now=now, own=own)
    assert [s['mmh'] for s in plain['nowcast']['slots']] == [0.0, 6.0, 12.0] and [s['mmh'] for s in d['nowcast']['slots']] == [0.0] * 3
    assert d['nowcast']['model'] == {'name': 'eigen', 'radar': dt.datetime.fromtimestamp(t, UTC).isoformat().replace('+00:00', 'Z')}
    assert [s['start'] for s in d['nowcast']['slots']] == [s['start'] for s in plain['nowcast']['slots']]
    json.dumps(d)


def test_the_switch(tmp_path, own, monkeypatch):
    store, _ = filled_store(tmp_path)
    place = {'lat': AMSTERDAM[0], 'lon': AMSTERDAM[1]}

    def model_in(app, **q):
        with TestClient(app) as client:
            return 'model' in client.get('/v1/point', params={**place, **q}).json()['nowcast']
    app = create_app(store, own=own)
    assert not model_in(app) and not model_in(app, nowcast='knmi') and not os.path.exists(own.asked_path)   # nobody asked for it
    assert model_in(app, nowcast='eigen')
    monkeypatch.setenv('REGEN_NOWCAST', 'eigen')             # later: for everyone
    app = create_app(store, own=own)
    assert model_in(app) and not model_in(app, nowcast='knmi')
    assert not model_in(create_app(store), nowcast='eigen')  # a server without the model


def test_health_names_the_model_but_does_not_need_it(tmp_path, own):
    store, _ = filled_store(tmp_path)
    with TestClient(create_app(store)) as a, TestClient(create_app(store, own=own)) as b:
        x, y = a.get('/health').json(), b.get('/health').json()
    assert 'eigen_model' not in x and y['eigen_model'] == {'age_minutes': None, 'fresh': False} and x['ok'] == y['ok']


def test_paths_come_from_the_unit_file(monkeypatch):
    monkeypatch.delenv('REGEN_PLEKKEN', raising=False)
    assert eigen.from_env() is None
    unit = open(os.path.join(os.path.dirname(__file__), '..', 'deploy', 'regen-backend.service'), encoding='utf-8').read()
    other = open(os.path.join(os.path.dirname(__file__), '..', 'deploy', 'regen-nowcast.service'), encoding='utf-8').read()
    line = next(x for x in unit.splitlines() if x.startswith('Environment=REGEN_PLEKKEN'))
    assert line in other.splitlines()                        # both services point to the same two files
    for part in line.removeprefix('Environment=').split():
        monkeypatch.setenv(*part.split('='))
    assert eigen.from_env().result_path == '/run/regen-nowcast/uitkomst.json'
