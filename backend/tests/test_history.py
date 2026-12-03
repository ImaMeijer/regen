"""The history (fase 2, step 1): stations in SQLite with hourly values, the measured radar per hour, and filling in
the last day after a start. Without network."""
import datetime as dt
import os
import sqlite3

import pytest

from conftest import AMSTERDAM, AMSTERDAM_CELL, write_observations, write_rtcor
from regen_backend.config import Settings
from regen_backend.history import (History, ObsHistory, RadarHours, hour_values, name_at, past_hours, radar_hour_of,
                                   time_in_name)
from regen_backend.ingest import BY_KIND, Ingest
from regen_backend.observations import read_observations
from regen_backend.radar import read_rtcor
from regen_backend.store import Store

UTC = dt.timezone.utc
EPOCH = dt.datetime(1950, 1, 1, tzinfo=UTC)
H10 = dt.datetime(2026, 12, 3, 10, 0, tzinfo=UTC)
SCHIPHOL = {'id': '06240', 'name': 'Schiphol Airport', 'lat': 52.3172, 'lon': 4.7897}
DEBILT = {'id': '06260', 'name': 'De Bilt', 'lat': 52.0989, 'lon': 5.1797}


def t(minutes: int) -> dt.datetime:
    return H10 + dt.timedelta(minutes=minutes)


def obs_file(tmp, when: dt.datetime, stations: list[dict]) -> str:
    name = f'KMDS__OPER_P___10M_OBS_L2_{when:%Y%m%d%H%M}.nc'
    return write_observations(str(tmp / name), stations, (when - EPOCH).total_seconds())


def rtcor_file(tmp, end: dt.datetime, raw: int, missing=False) -> str:
    cells = {} if missing else {AMSTERDAM_CELL: raw}
    return write_rtcor(str(tmp / f'RAD_NL25_RAC_RT_{end:%Y%m%d%H%M}.h5'), end, cells,
                       missing_cells=[AMSTERDAM_CELL] if missing else ())


# ---------------------------------------------------------------- names and hours
def test_names_and_hours():
    assert time_in_name('KMDS__OPER_P___10M_OBS_L2_202612031140.nc') == dt.datetime(2026, 12, 3, 11, 40, tzinfo=UTC)
    assert time_in_name('RAD_NL25_RAC_RT_202612031145.h5') == dt.datetime(2026, 12, 3, 11, 45, tzinfo=UTC)
    assert time_in_name('public_warnings_x.json') is None
    assert name_at('RAD_NL25_RAC_RT_202612031145.h5', t(5)) == 'RAD_NL25_RAC_RT_202612031005.h5'
    hours = past_hours(dt.datetime(2026, 12, 3, 12, 34, tzinfo=UTC))
    assert len(hours) == 26 and hours[-1] == dt.datetime(2026, 12, 3, 11, tzinfo=UTC) and hours[0] == dt.datetime(2026, 12, 2, 10, tzinfo=UTC)
    # the image ending at 10:05 is the first of hour 10, the one ending at 11:00 the last
    assert radar_hour_of(t(5)) == (H10, 0) and radar_hour_of(t(60)) == (H10, 11)


# ---------------------------------------------------------------- hourly values of one station
def test_hour_values():
    at = {'ta': 5.04}
    recs = [{'ta': 5.2, 'tn': 4.9, 'tx': 5.3, 'ff': 4.0, 'dd': 350, 'fx': 7.0, 'vv': 800, 'n': 9, 'qg': 100, 'ww': 21},
            {'ta': 5.5, 'tn': 5.1, 'tx': 5.8, 'ff': 4.0, 'dd': 10, 'fx': 9.5, 'vv': 900, 'n': 9, 'qg': 120, 'ww': 30},
            {'ta': 5.6, 'tn': 5.4, 'tx': 5.9, 'ff': 4.0, 'dd': 0, 'fx': 8.0, 'vv': 2500, 'n': 7, 'qg': 140},
            {'ta': 5.7, 'tn': 5.5, 'tx': 6.2, 'ff': 4.0, 'dd': 0, 'fx': 8.0, 'vv': 700, 'n': 9, 'qg': 140}]
    v = hour_values(at, recs)
    assert v['temp'] == 5.0 and (v['tmin'], v['tmax']) == (4.9, 6.2)
    assert v['wind_ms'] == 4.0 and v['gust_ms'] == 9.5
    assert v['wind_dir'] in (0, 360) or v['wind_dir'] == pytest.approx(0, abs=1)   # 350 and 10 average to north
    assert v['visibility_m'] == 900   # median: fog most of the hour
    assert v['cloud_okta'] == 9 and v['sun_wm2'] == 125
    assert v['desc'] == 'Mist'        # code 30 beats 21 (past hour, not weather now)
    few = hour_values(None, recs[:3])  # 3 of 6 records: no means, extremes still
    assert few['temp'] is None and few['wind_ms'] is None and few['sun_wm2'] is None and few['tmax'] == 5.9
    assert hour_values(None, [{'ta': 3.0}] * 4)['tmin'] == 3.0  # without tn/tx the temperature itself
    assert hour_values(None, [{'n': 2}] * 4)['desc'] == 'Licht bewolkt'


# ---------------------------------------------------------------- stations in SQLite
def test_obs_history_hours_near_and_reload(tmp):
    db = str(tmp / 'data' / 'metingen.sqlite')
    h = ObsHistory(db)
    for k in range(0, 7):  # 10:00 up to 11:00: the record at 10:00 and the six of hour 10
        h.add(read_observations(obs_file(tmp, t(10 * k), [
            {**SCHIPHOL, 'ta': 5.0 + k / 10, 'tn': 4.9 + k / 10, 'tx': 5.1 + k / 10, 'ff': 5.0, 'dd': 200, 'vv': 9000, 'qg': 50, 'n': 4},
            {**DEBILT, 'ta': 7.0, 'ff': 2.0, 'dd': 90}])))
    assert h.has(t(30)) and not h.has(t(70))
    hours = [H10 - dt.timedelta(hours=1), H10]
    near = h.near(*AMSTERDAM, 40, hours)
    assert [s['name'] for s in near] == ['Schiphol', 'De Bilt']
    s = near[0]
    assert s['dist_km'] == pytest.approx(9.5, abs=0.1)
    assert s['temp'] == [None, 5.0] and s['tmin'] == [4.9, 5.0] and s['tmax'] == [5.1, 5.7]  # 10:00 ends hour 9
    assert s['wind_dir'] == [None, 200] and s['cloud_okta'] == [None, 4] and 'desc' not in s
    assert h.near(*AMSTERDAM, 25, hours)[-1]['name'] == 'Schiphol'  # De Bilt is 35 km away
    assert h.near(*AMSTERDAM, 40, [H10 + dt.timedelta(hours=5)]) == []
    # everything is in the database, and a new start reads the recent part back
    con = sqlite3.connect(db)
    assert con.execute('SELECT count(*) FROM obs').fetchone()[0] == 14
    assert con.execute('SELECT ta, tn, ff FROM obs WHERE station = ? AND time = ?', ('06240', int(t(30).timestamp()))).fetchone() == (5.3, 5.2, 5.0)
    con.close()
    again = ObsHistory(db)
    assert again.has(t(60)) and again.near(*AMSTERDAM, 40, hours)[0]['temp'] == [None, 5.0]


# ---------------------------------------------------------------- radar per hour
def test_radar_hours_sum_scale_and_missing(tmp):
    rh = RadarHours(str(tmp / 'radar-uur'))
    for k in range(1, 13):  # 12 images of 0,05 mm: 0,6 mm in hour 10
        assert rh.add(read_rtcor(rtcor_file(tmp, t(5 * k), 5))) == (H10, k)
    assert rh.add(read_rtcor(rtcor_file(tmp, t(60), 5))) is None  # the same image again: not counted twice
    assert rh.point(*AMSTERDAM, [H10]) == [0.6]
    # hour 11: 10 images, one of them missing at the point: 9 values -> no sum; elsewhere 10 -> scaled up to 12
    h11 = H10 + dt.timedelta(hours=1)
    for k in range(1, 11):
        rh.add(read_rtcor(rtcor_file(tmp, h11 + dt.timedelta(minutes=5 * k), 10, missing=(k == 3))))
    assert rh.point(*AMSTERDAM, [h11]) == [None]
    assert rh.at(h11, [{'id': 'x', 'lat': 52.0, 'lon': 5.0}]) == [('x', 0.0, 10)]
    # hour 12: only 9 images in -> no sum anywhere
    h12 = H10 + dt.timedelta(hours=2)
    for k in range(1, 10):
        rh.add(read_rtcor(rtcor_file(tmp, h12 + dt.timedelta(minutes=5 * k), 10)))
    assert rh.point(*AMSTERDAM, [H10, h11, h12, H10 - dt.timedelta(hours=1)]) == [0.6, None, None, None]
    assert rh.point(45.0, 0.0, [H10]) is None  # outside the grid
    # a restart keeps the hours (the grid comes back with the first new image)
    again = RadarHours(str(tmp / 'radar-uur'))
    assert again.point(*AMSTERDAM, [H10]) is None
    assert again.add(read_rtcor(rtcor_file(tmp, t(60), 5))) is None  # the newest file on disk, already in: no sum
    assert again.point(*AMSTERDAM, [H10]) == [0.6]                   # but the grid is back
    again.add(read_rtcor(rtcor_file(tmp, h12 + dt.timedelta(minutes=50), 10)))
    assert again.point(*AMSTERDAM, [H10, h12]) == [0.6, 1.2]
    # 48 hours later the old hours go, from memory and from disk
    again.add(read_rtcor(rtcor_file(tmp, H10 + dt.timedelta(hours=48, minutes=5), 0)))
    assert H10 not in again.hours and not os.path.exists(os.path.join(str(tmp / 'radar-uur'), '2026120310.npz'))


def test_history_writes_radar_on_stations(tmp):
    hist = History(str(tmp / 'data'))
    hist.add('observations', read_observations(obs_file(tmp, t(0), [{**SCHIPHOL, 'ta': 5.0}])))
    for k in range(1, 13):
        hist.add('radar_obs', read_rtcor(rtcor_file(tmp, t(5 * k), 5)))
    con = sqlite3.connect(os.path.join(str(tmp / 'data'), 'metingen.sqlite'))
    assert con.execute('SELECT station, mm, images FROM radar_hour WHERE hour = ?', (int(H10.timestamp()),)).fetchall() == [('06240', 0.0, 12)]
    con.close()
    p = hist.past(*AMSTERDAM, 40, H10 + dt.timedelta(hours=1, minutes=3))
    assert p['hours'][-1] == H10 and p['radar'][-1] == 0.6
    cov = hist.coverage(H10 + dt.timedelta(hours=1, minutes=3))
    assert cov['radar_hours'] == 1 and cov['observation_files'] == 1 and cov['hours'] == 26  # 10:00 ends hour 9


# ---------------------------------------------------------------- filling in after a start
class FakeClient:
    """Lists and 'downloads' measured radar and observation files for every step up to `now`."""

    def __init__(self, tmp, now):
        self.tmp, self.now, self.downloads, self.listings = tmp, now, [], 0

    def _names(self, dataset):
        if dataset == 'nl_rdr_data_rtcor_5m':
            step, fmt = dt.timedelta(minutes=5), 'RAD_NL25_RAC_RT_{:%Y%m%d%H%M}.h5'
        else:
            step, fmt = dt.timedelta(minutes=10), 'KMDS__OPER_P___10M_OBS_L2_{:%Y%m%d%H%M}.nc'
        x, out = self.now - dt.timedelta(days=2), []
        x = x.replace(minute=0)
        while x <= self.now:
            out.append(fmt.format(x))
            x += step
        return out

    def after(self, dataset, version, start_after, max_keys=500):
        self.listings += 1
        return [n for n in self._names(dataset) if n > start_after][:50]  # pages of 50, to test paging

    def download(self, dataset, version, filename, target_dir):
        self.downloads.append(filename)
        os.makedirs(target_dir, exist_ok=True)
        when = time_in_name(filename)
        if filename.startswith('RAD'):
            return write_rtcor(os.path.join(target_dir, filename), when, {AMSTERDAM_CELL: 1})
        return write_observations(os.path.join(target_dir, filename), [{**SCHIPHOL, 'ta': 4.0}], (when - EPOCH).total_seconds())


def test_backfill_fetches_what_is_missing_once(tmp):
    now = dt.datetime(2026, 12, 3, 12, 34, tzinfo=UTC)
    s = Settings(api_key='', notify_key='', mqtt_client_id='x', data_dir=str(tmp / 'data'))
    store, client = Store(), FakeClient(tmp, now)
    ing = Ingest(s, store, client=client, history=History(s.data_dir))
    # what the start-up fetch did: the newest file of each source
    for kind, name in (('radar_obs', 'RAD_NL25_RAC_RT_202612031230.h5'), ('observations', 'KMDS__OPER_P___10M_OBS_L2_202612031230.nc')):
        os.makedirs(tmp / 'new', exist_ok=True)
        ing.load(BY_KIND[kind], client.download('', '', name, str(tmp / 'new')))
    client.downloads.clear()
    n = ing.backfill(now)
    # the hours from 27 hours before 12:00 (2 December 09:00) up to now: radar 09:05 .. 12:25, observations 09:10 .. 12:20
    radar = [d for d in client.downloads if d.startswith('RAD')]
    obs = [d for d in client.downloads if d.startswith('KMDS')]
    assert len(radar) == 27 * 12 + 5 and len(obs) == 27 * 6 + 2 and n == len(client.downloads)
    assert radar[0] == 'RAD_NL25_RAC_RT_202612020905.h5' and 'RAD_NL25_RAC_RT_202612031230.h5' not in radar
    assert len(set(client.downloads)) == len(client.downloads)
    assert not [d for d in os.listdir(s.data_dir) if d.startswith('aanvullen-')]  # its own folder is cleaned up
    p = ing.history.past(*AMSTERDAM, 40, now)
    assert all(v == 0.12 for v in p['radar'])  # 12 x 0,01 mm in every hour
    assert p['stations'][0]['temp'] == [4.0] * 26
    # a second start finds nothing to do
    client.downloads.clear()
    assert ing.backfill(now) == 0 and client.downloads == []


def test_replayed_notification_for_known_file_is_skipped(tmp):
    now = dt.datetime(2026, 12, 3, 12, 34, tzinfo=UTC)
    s = Settings(api_key='', notify_key='', mqtt_client_id='x', data_dir=str(tmp / 'data'))
    client = FakeClient(tmp, now)
    ing = Ingest(s, Store(), client=client, history=History(s.data_dir))
    src = BY_KIND['radar_obs']
    ing.fetch(src, 'RAD_NL25_RAC_RT_202612031220.h5')
    ing.fetch(src, 'RAD_NL25_RAC_RT_202612031230.h5')
    ing.fetch(src, 'RAD_NL25_RAC_RT_202612031225.h5')   # older, late: into the history, not the store
    ing.fetch(src, 'RAD_NL25_RAC_RT_202612031220.h5')   # replayed: already in the history
    assert client.downloads == ['RAD_NL25_RAC_RT_202612031220.h5', 'RAD_NL25_RAC_RT_202612031230.h5', 'RAD_NL25_RAC_RT_202612031225.h5']
    assert ing.store.get('radar_obs').filename == 'RAD_NL25_RAC_RT_202612031230.h5'
    assert ing.history.radar.hours[dt.datetime(2026, 12, 3, 12, tzinfo=UTC)].images == 3


def test_an_almost_empty_observation_file_is_refused_and_fetched_again(tmp, monkeypatch):
    """3 December 2026, 19:00 UTC: the KNMI first published the 10-minute file with no land station at all; the app
    then said "verwacht, geen meting" for 10 minutes and the history had a hole. Now such a file is refused, removed
    and fetched again; the hole in the history is not counted as in."""
    import regen_backend.ingest as ingest_mod
    monkeypatch.setattr(ingest_mod, 'RETRY_INCOMPLETE', (0.05, 3))
    s = Settings(api_key='', notify_key='', mqtt_client_id='x', data_dir=str(tmp / 'data'))
    four = [{**SCHIPHOL, 'ta': 5.0}, {**DEBILT, 'ta': 6.0}, {'id': '06344', 'name': 'Rotterdam', 'lat': 51.96, 'lon': 4.45, 'ta': 6.5},
            {'id': '06235', 'name': 'De Kooy', 'lat': 52.92, 'lon': 4.78, 'ta': 6.1}]
    versions = {'full': four, 'empty': [{**SCHIPHOL, 'ff': 3.0}], 'one': four[:1]}
    served = {'KMDS__OPER_P___10M_OBS_L2_202612031900.nc': ['empty', 'full']}

    class Client:
        calls = []

        def download(self, dataset, version, filename, target_dir):
            self.calls.append(filename)
            os.makedirs(target_dir, exist_ok=True)
            kind = served[filename].pop(0) if filename in served else 'full'
            when = time_in_name(filename)
            return write_observations(os.path.join(target_dir, filename), versions[kind], (when - EPOCH).total_seconds())

    ing = Ingest(s, Store(), client=Client(), history=History(s.data_dir))
    src = BY_KIND['observations']
    ing.fetch(src, 'KMDS__OPER_P___10M_OBS_L2_202612031850.nc')
    ing.fetch(src, 'KMDS__OPER_P___10M_OBS_L2_202612031900.nc')   # the almost empty first version
    assert ing.store.get('observations').filename.endswith('1850.nc'), 'the good file of 18:50 stays the newest'
    assert 'onvolledig' in ing.store.errors['observations'][1]
    t19 = dt.datetime(2026, 12, 3, 19, tzinfo=UTC)
    assert not ing.history.has('observations', t19) and not os.path.exists(os.path.join(s.data_dir, src.dataset, 'KMDS__OPER_P___10M_OBS_L2_202612031900.nc'))
    job = ing.jobs.get(timeout=2)   # fetched again after a while
    ing.fetch(*job)
    assert ing.store.get('observations').filename.endswith('1900.nc') and ing.history.has('observations', t19)
    assert Client.calls == ['KMDS__OPER_P___10M_OBS_L2_202612031850.nc', 'KMDS__OPER_P___10M_OBS_L2_202612031900.nc',
                            'KMDS__OPER_P___10M_OBS_L2_202612031900.nc']
    # fewer than half of the previous file counts as incomplete too
    served['KMDS__OPER_P___10M_OBS_L2_202612031910.nc'] = ['one']
    ing.fetch(src, 'KMDS__OPER_P___10M_OBS_L2_202612031910.nc')
    assert ing.store.get('observations').filename.endswith('1900.nc')


def test_a_time_kept_without_stations_does_not_count_as_in(tmp):
    db = str(tmp / 'data' / 'metingen.sqlite')
    h = ObsHistory(db)
    h.add(read_observations(obs_file(tmp, t(0), [{**SCHIPHOL, 'ta': 5.0}])))
    h.db.execute('INSERT OR REPLACE INTO obs_file VALUES (?, ?, ?, ?)', (int(t(10).timestamp()), 'leeg.nc', 0, 'x'))
    h.db.commit()
    again = ObsHistory(db)
    assert again.has(t(0)) and not again.has(t(10)), 'the file of 3 December 19:00 with 0 stations gets fetched again'


def test_start_up_takes_the_newest_complete_file(tmp):
    """After a restart with the empty file of 19:00 as the newest on disk, the one of 18:50 is the measurement of now."""
    s = Settings(api_key='', notify_key='', mqtt_client_id='x', data_dir=str(tmp / 'data'))
    d = tmp / 'data' / '10-minute-in-situ-meteorological-observations'
    d.mkdir(parents=True)
    obs_file(d, dt.datetime(2026, 12, 3, 18, 50, tzinfo=UTC), [{**SCHIPHOL, 'ta': 5.0}])
    obs_file(d, dt.datetime(2026, 12, 3, 19, 0, tzinfo=UTC), [{**SCHIPHOL, 'ff': 3.0}])
    ing = Ingest(s, Store(), history=History(s.data_dir))
    ing.load_from_disk()
    assert ing.store.get('observations').filename == 'KMDS__OPER_P___10M_OBS_L2_202612031850.nc'
