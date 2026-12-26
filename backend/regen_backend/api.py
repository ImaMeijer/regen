"""HTTP API: one JSON per location (GET /v1/point?lat=..&lon=..) and a health check (GET /health).

All times are UTC (ISO 8601 with Z). The app gets the radar slots for its point, the land stations within
STATION_KM (the app picks what it needs: the nearest within 25 km counts as measured, visibility within 30 km,
sunshine weighted within 40 km) and the warnings that cover its point.

`past` (fase 2): the whole hours before the current one (PAST_HOURS, enough for today since midnight), with the
measured radar at the point in mm per hour and, per station within STATION_KM, its hourly values as lists aligned
with `hours`. The app picks from these with the same rules as for now.

?nowcast=eigen (26 December 2026, not on by default): the bars of the next two hours with the own model in them
(eigen.py); nowcast.model then says from which radar image, or is null as long as the KNMI nowcast is shown.
REGEN_NOWCAST=eigen makes that the default for everyone; ?nowcast=knmi always gives the KNMI nowcast."""
from __future__ import annotations

import contextlib
import datetime as dt
import gzip
import math
import os
import re
import threading

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from . import ecmwf, harmonie
from .beheer import version
from .eigen import OwnNowcast
from .knmi import DEPRECATION_FILE, read_deprecations
from .history import HOUR, HOURLY_FIELDS, History, past_hours
from .store import Store, utcnow

API_VERSION = 1
STATION_KM = 40
# how old a source may be before /health reports it (the app judges freshness itself from the times it gets)
MAX_AGE = {'nowcast': dt.timedelta(minutes=20), 'observations': dt.timedelta(minutes=40), 'warnings': dt.timedelta(hours=26),
           'radar_obs': dt.timedelta(minutes=20)}
# v53 (the app uses the own models by default since 3 December 2026): a model counts for ok while its newest run is
# not older than this. HARMONIE and its ensemble come every hour, about 2,5 hours after the run (normally 2,5 to 3,5
# hours old); ECMWF twice a day (00 and 12 UTC), about 8 hours after the run (normally 8 to 20 hours old).
MODEL_MAX_AGE = {'harmonie': dt.timedelta(hours=6), 'harmonie_eps': dt.timedelta(hours=6), 'ecmwf': dt.timedelta(hours=30)}
SOURCE_NAMES = {
    'nowcast': 'KNMI radar_forecast 2.0',
    'observations': 'KNMI 10-minute-in-situ-meteorological-observations 1.0',
    'warnings': 'KNMI-public-weather-warnings 1.0',
    'radar_obs': 'KNMI nl_rdr_data_rtcor_5m 1.0',
}
ATTRIBUTION = 'Bron: KNMI (CC BY 4.0), https://dataplatform.knmi.nl'
CORS = {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': 'GET', 'Vary': 'Origin'}
MAP_RUN = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:00Z')   # a run as the header of a map field names it


def iso(t: dt.datetime | None) -> str | None:
    return None if t is None else t.astimezone(dt.timezone.utc).isoformat().replace('+00:00', 'Z')


def _round(v, nd=1):
    return None if v is None else round(v, nd)


def point_json(store: Store, lat: float, lon: float, now: dt.datetime | None = None, history: History | None = None,
               own: OwnNowcast | None = None) -> dict:
    now = now or utcnow()
    out = {'version': API_VERSION, 'lat': lat, 'lon': lon, 'generated': iso(now), 'attribution': ATTRIBUTION,
           'nowcast': None, 'observations': None, 'warnings': None, 'past': None}

    e = store.get('nowcast')
    if e:
        slots = e.value.point(lat, lon)
        if slots is not None:
            out['nowcast'] = {'source': SOURCE_NAMES['nowcast'], 'file': e.filename, 'issued': iso(e.data_time),
                              'fetched': iso(e.fetched), 'step_minutes': 5,
                              'slots': [{'start': iso(s['start']), 'mmh': s['mmh']} for s in slots]}
            if own:
                cell = e.value.grid.cell(lat, lon)
                own.ask(cell, now.timestamp())
                slots, t = own.slots(cell, slots, now.timestamp())
                out['nowcast']['slots'] = [{'start': iso(s['start']), 'mmh': s['mmh']} for s in slots]
                out['nowcast']['model'] = None if t is None else {'name': 'eigen', 'radar': iso(dt.datetime.fromtimestamp(t, dt.timezone.utc))}

    e = store.get('observations')
    if e:
        stations = []
        for s in e.value.near(lat, lon, STATION_KM):
            stations.append({
                'id': s['id'], 'name': s['name'], 'lat': s['lat'], 'lon': s['lon'], 'dist_km': s['dist_km'],
                'temp': _round(s['temp']), 'feel': _round(s['feel']), 'humidity': _round(s['humidity'], 0),
                'pressure': _round(s['pressure']), 'wind_ms': _round(s['wind_ms']), 'gust_ms': _round(s['gust_ms']),
                'wind_dir': _round(s['wind_dir'], 0), 'visibility_m': _round(s['visibility_m'], 0),
                'ww': s['ww'], 'cloud_okta': s['cloud_okta'], 'sun_wm2': _round(s['sun_wm2'], 0),
                'rain_mmh': _round(s['rain_mmh'], 2), 'desc': s['desc'],
            })
        out['observations'] = {'source': SOURCE_NAMES['observations'], 'file': e.filename, 'time': iso(e.data_time),
                               'fetched': iso(e.fetched), 'stations': stations}

    e = store.get('warnings')
    if e:
        out['warnings'] = {'source': SOURCE_NAMES['warnings'], 'file': e.filename, 'issued': iso(e.data_time),
                           'fetched': iso(e.fetched), 'active': e.value.at(lat, lon, now)}

    if history:
        p = history.past(lat, lon, STATION_KM, now)
        out['past'] = {'hours': [iso(h) for h in p['hours']], 'step_minutes': 60, 'fields': HOURLY_FIELDS,
                       'radar': None if p['radar'] is None else {'source': SOURCE_NAMES['radar_obs'], 'mm': p['radar']},
                       'stations': p['stations']}
    return out


def _coord(req: Request, name: str, lo: float, hi: float) -> float | None:
    try:
        v = float(req.query_params[name])
    except (KeyError, ValueError):
        return None
    return round(v, 3) if math.isfinite(v) and lo <= v <= hi else None


MODEL_ATTRIBUTION = 'Bron: KNMI (CC BY 4.0), HARMONIE-AROME, door de app bewerkt: Nederland uitgesneden, per uur op jouw plek'


def model_status(model_stores: dict, now: dt.datetime) -> dict:
    """Per model the newest run, its age and how many runs there are (for /health)."""
    out = {}
    for kind, st in (model_stores or {}).items():
        idx = st.index()
        run = dt.datetime.fromisoformat(idx[0]['run']) if idx else None
        out[kind] = {'run': iso(run) if run else None, 'runs': len(idx),
                     'age_hours': round((now - run).total_seconds() / 3600, 1) if run else None,
                     'processed': idx[0].get('processed') if idx else None}
    return out


def create_app(store: Store, on_startup=None, history: History | None = None, model_stores: dict | None = None,
               data_dir: str | None = None, own: OwnNowcast | None = None) -> Starlette:
    model_stores = model_stores or {}
    own_default = os.environ.get('REGEN_NOWCAST', 'knmi') == 'eigen'

    def coords(req: Request):
        return _coord(req, 'lat', -90, 90), _coord(req, 'lon', -180, 180)

    def model_response(body, kind: str, attribution: str = MODEL_ATTRIBUTION):
        if body is None:
            idx = model_stores[kind].index() if kind in model_stores else []
            msg = 'nog geen run binnen' if not idx else 'deze plek valt buiten het gebied van het model (Nederland)'
            return JSONResponse({'error': msg}, status_code=503 if not idx else 404, headers=CORS)
        body = {**body, 'attribution': attribution}
        return JSONResponse(body, headers={**CORS, 'Cache-Control': 'public, max-age=300'})

    def forecast(req: Request):  # sync: Starlette runs it in a thread, so reading the arrays never blocks /v1/point
        lat, lon = coords(req)
        if lat is None or lon is None:
            return JSONResponse({'error': 'lat en lon nodig, in graden'}, status_code=400, headers=CORS)
        if 'harmonie' not in model_stores:
            return JSONResponse({'error': 'geen modellen op deze server'}, status_code=503, headers=CORS)
        return model_response(harmonie.forecast_json(model_stores['harmonie'], lat, lon, utcnow()), 'harmonie')

    def ecmwf_ens(req: Request):
        lat, lon = coords(req)
        if lat is None or lon is None:
            return JSONResponse({'error': 'lat en lon nodig, in graden'}, status_code=400, headers=CORS)
        if 'ecmwf' not in model_stores:
            return JSONResponse({'error': 'geen modellen op deze server'}, status_code=503, headers=CORS)
        body = ecmwf.ensemble_body(model_stores['ecmwf'], lat, lon)
        if body is None:
            return model_response(None, 'ecmwf')
        # QA-16: the bytes made once per cell and run (the attribution is in them), not a dict turned into JSON each time
        return Response(body, media_type='application/json', headers={**CORS, 'Cache-Control': 'public, max-age=300'})

    kept_lock, kept = threading.Lock(), {}   # per field of the map: the bytes of the run and hour that were asked last

    def map_bytes(req: Request, name: str, make, models: bool = True, nothing: str = 'nog geen run binnen',
                  status: int = 503):
        """A field of the map as bytes, made once per run and hour and kept; gzipped here because a proxy does not
        always compress application/octet-stream. `make(have)` gives (key, bytes), (key, None) while `have` still
        holds, or None without a run (then `nothing` with `status`). A name with an @ is a field for one run
        ('pressure@2026-12-10T19:00Z'): of those the last three per field are kept, older ones go."""
        if models and 'harmonie' not in model_stores:
            return JSONResponse({'error': 'geen modellen op deze server'}, status_code=503, headers=CORS)
        with kept_lock:   # one at a time: the second asker of a new hour waits for the first and gets its bytes
            had = kept.get(name)
            made = make(had['key'] if had else None)
            if made is None:
                return JSONResponse({'error': nothing}, status_code=status, headers=CORS)
            key, raw = made
            if raw is not None:
                kept.pop(name, None)   # to the end: the one asked last stays longest
                kept[name] = had = {'key': key, 'raw': raw, 'gz': gzip.compress(raw, 6, mtime=0)}
                if '@' in name:
                    for old in [k for k in kept if k.startswith(name.split('@')[0] + '@')][:-3]:
                        del kept[old]
            raw, gz = had['raw'], had['gz']
        etag = '"' + ''.join(c if c.isalnum() else '-' for c in key) + '"'
        headers = {**CORS, 'Cache-Control': 'public, max-age=300', 'ETag': etag, 'Vary': 'Origin, Accept-Encoding'}
        if etag in req.headers.get('if-none-match', ''):
            return Response(status_code=304, headers=headers)
        if 'gzip' in req.headers.get('accept-encoding', '').lower():
            return Response(gz, media_type='application/octet-stream', headers={**headers, 'Content-Encoding': 'gzip'})
        return Response(raw, media_type='application/octet-stream', headers=headers)

    def windfield(req: Request):
        """The wind over the whole box for the map (harmonie.windfield). No place in the request."""
        return map_bytes(req, 'wind', lambda have: harmonie.windfield(model_stores['harmonie'], utcnow(), have=have))

    def mapfield(req: Request):
        """Another field of the map, ?layer=pressure (harmonie.mapfield). No place in the request. With
        &run=2026-12-10T19:00Z (the run in the header of the wind): the field of that run, so that the isobars on the
        map come from the same run as the wind under them; 404 when that run is not there or does not have the field."""
        layer = req.query_params.get('layer', '')
        if layer not in harmonie.MAP_LAYERS:
            return JSONResponse({'error': 'layer nodig: ' + ', '.join(sorted(harmonie.MAP_LAYERS))}, status_code=400, headers=CORS)
        run = req.query_params.get('run')
        if run is None:
            return map_bytes(req, layer, lambda have: harmonie.mapfield(model_stores['harmonie'], layer, utcnow(), have=have))
        if not MAP_RUN.fullmatch(run):
            return JSONResponse({'error': 'run als 2026-12-10T19:00Z'}, status_code=400, headers=CORS)
        return map_bytes(req, f'{layer}@{run}', lambda have: harmonie.mapfield(model_stores['harmonie'], layer, utcnow(), have=have, run=run),
                         nothing='deze run is er niet, of heeft dit veld niet', status=404)

    def rainmap(req: Request):
        """The radar for the map: the measured images of the last two hours and the nowcast (rainmap.RainMap). No
        place in the request. A new image comes every five minutes; until then the bytes are kept."""
        if history is None:
            return JSONResponse({'error': 'geen radar op deze server'}, status_code=503, headers=CORS)
        e = store.get('nowcast')
        return map_bytes(req, 'rain', lambda have: history.rainmap.body(e.value if e else None, have), models=False,
                         nothing='nog geen radarbeeld binnen')

    def ensemble(req: Request):
        lat, lon = coords(req)
        if lat is None or lon is None:
            return JSONResponse({'error': 'lat en lon nodig, in graden'}, status_code=400, headers=CORS)
        if 'harmonie_eps' not in model_stores:
            return JSONResponse({'error': 'geen modellen op deze server'}, status_code=503, headers=CORS)
        now = utcnow()
        measured = {}
        if history:  # what fell in the hours that have passed is the same for every member: the radar
            hours = past_hours(now)
            mm = history.radar.point(lat, lon, hours) or []
            measured = {h + HOUR: v for h, v in zip(hours, mm) if v is not None}
        return model_response(harmonie.ensemble_json(model_stores['harmonie_eps'], lat, lon, now, measured_mm=measured),
                              'harmonie_eps')

    async def point(req: Request):
        lat, lon = _coord(req, 'lat', -90, 90), _coord(req, 'lon', -180, 180)
        if lat is None or lon is None:
            return JSONResponse({'error': 'lat en lon nodig, in graden'}, status_code=400, headers=CORS)
        which = req.query_params.get('nowcast')
        use = which == 'eigen' or (own_default and which != 'knmi')
        return JSONResponse(point_json(store, lat, lon, history=history, own=own if use else None),
                            headers={**CORS, 'Cache-Control': 'public, max-age=60'})

    async def health(req: Request):
        now = utcnow()
        report, ok = {}, True
        for kind, max_age in MAX_AGE.items():
            e, err = store.get(kind), store.errors.get(kind)
            age = (now - e.data_time) if e else None
            fresh = e is not None and age <= max_age
            ok = ok and fresh
            report[kind] = {'file': e.filename if e else None, 'data_time': iso(e.data_time) if e else None,
                            'age_minutes': round(age.total_seconds() / 60, 1) if age is not None else None,
                            'fresh': fresh, 'last_error': {'at': iso(err[0]), 'message': err[1]} if err else None}
        models = model_status(model_stores, now) if model_stores else None
        for kind, m in (models or {}).items():  # v53: the models count for ok, in the same shape as the KNMI sources
            max_age, age = MODEL_MAX_AGE.get(kind), m['age_hours']
            if max_age is None:
                continue
            fresh = age is not None and age <= max_age.total_seconds() / 3600
            ok = ok and fresh
            report[kind] = {'file': None, 'data_time': m['run'], 'age_minutes': round(age * 60, 1) if age is not None else None,
                            'fresh': fresh, 'last_error': None}
        body = {'ok': ok, 'now': iso(now), 'version': version(), 'sources': report}  # version: the deployed commit
        if history:  # how complete the past hours are; for reading along, not part of ok
            body['history'] = history.coverage(now)
        if models is not None:
            body['models'] = models
        if own:  # the own model; without it the bars show the KNMI nowcast, so not part of ok
            body['eigen_model'] = own.status(now.timestamp())
        # what the KNMI said will go away (the X-KNMI-Deprecation header, knmi.py); a notice, not part of ok
        gone = read_deprecations(os.path.join(data_dir, DEPRECATION_FILE)) if data_dir else {}
        if gone:
            body['knmi_deprecation'] = gone
        return JSONResponse(body, status_code=200 if ok else 503,
                            headers={**CORS, 'Cache-Control': 'no-store'})

    @contextlib.asynccontextmanager
    async def lifespan(app):
        if on_startup:
            on_startup()
        yield

    return Starlette(routes=[Route('/v1/point', point), Route('/v1/forecast', forecast), Route('/v1/ensemble', ensemble),
                             Route('/v1/ecmwf', ecmwf_ens), Route('/v1/windfield', windfield), Route('/v1/field', mapfield), Route('/v1/rainmap', rainmap),
                             Route('/health', health)], lifespan=lifespan)
