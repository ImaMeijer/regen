"""The rain of every HARMONIE run for its first hours, kept for good (14 December 2026).

For the research into a better rain forecast for the next two hours: the radar says where the rain is now, the model
whether it grows, fades or starts. The run stores keep a run 30 hours and an ensemble file 7 hours, and the KNMI keeps
the ensemble files about 4,5 days, so what is not kept when it comes in is gone.

Per run one small file, <data>/onderzoek/<kind>/<YYYYMM>/<YYYYMMDDHH>.npz (kind: harmonie or harmonie_eps), with
- mm:   uint16, hundredths of a mm in the hour BEFORE each step, 65535 = no value. (step, row, col) for the
        deterministic run and (member, step, row, col) for an ensemble file; rows go north and columns east, on the
        box around the Netherlands of harmonie.py.
- meta: JSON as text: run, kind, steps (the step number of each index of the step axis: 1 to KEEP_STEPS), members
        (ensemble only), crop, file.

The model worker writes it right after a run is processed (models.ModelWorker.keep_rain); a failure here never stops
the processing. Nothing here is ever pruned. Measured: 76 kB for the deterministic run of 3 December 2026, 13 UTC
(rain on a sixth of the box); on the server on 14 December (rain on three quarters of the box) 84 kB a run on average
and 800 kB an ensemble file. If every day were that wet it would be 8 GB a year together; less in practice."""
from __future__ import annotations

import datetime as dt
import json
import os

import numpy as np

from .harmonie import RunStore, run_name

KEEP_STEPS = 8      # a run arrives about 2,3 hours after its time and the research looks 2 hours ahead: 8 leaves room
MISSING = 65535     # no value (NaN in the run)
FIELD = 'precipitation'


def pack(mm) -> np.ndarray:
    """mm as float (NaN = no value) -> uint16 in hundredths of a mm; more than 655,34 mm is cut off."""
    a = np.asarray(mm, np.float32)
    with np.errstate(invalid='ignore'):
        centi = np.clip(np.rint(a * 100), 0, MISSING - 1)
    return np.where(np.isfinite(a), centi, MISSING).astype(np.uint16)


def unpack(centi) -> np.ndarray:
    """uint16 in hundredths of a mm -> float32 in mm, NaN where there was no value."""
    a = np.asarray(centi)
    return np.where(a == MISSING, np.nan, a.astype(np.float32) / 100).astype(np.float32)


def rain_path(data_dir: str, kind: str, run: dt.datetime) -> str:
    return os.path.join(data_dir, 'onderzoek', kind, run.strftime('%Y%m'), run_name(run) + '.npz')


def keep_rain(data_dir: str, kind: str, store: RunStore, meta: dict) -> str | None:
    """Write the rain of steps 1 to KEEP_STEPS of the run that `meta` describes (as process_deterministic and
    process_ensemble return it); the path, or None when the run has no step after 0."""
    run = dt.datetime.fromisoformat(meta['run'])
    steps = list(range(1, min(int(meta['steps']), KEEP_STEPS + 1)))
    if not steps:
        return None
    f = meta['fields'].index(FIELD)
    arr = store.array(run_name(run))
    # the ensemble is (member, field, step, row, col), the run (field, step, row, col)
    part = arr[:, f, 1:steps[-1] + 1] if meta.get('members') else arr[f, 1:steps[-1] + 1]
    mm = pack(part)
    del arr, part   # the run file is a memory map: let go of it before the store prunes
    out = {'run': meta['run'], 'kind': kind, 'steps': steps, 'crop': meta['crop'], 'file': meta.get('file', ''),
           'unit': 'hundredths of a mm in the hour before each step'}
    if meta.get('members'):
        out['members'] = list(meta['members'])
    path = rain_path(data_dir, kind, run)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.part', 'wb') as fh:
        np.savez_compressed(fh, mm=mm, meta=np.array(json.dumps(out)))
    os.replace(path + '.part', path)
    return path


def load_rain(path: str) -> tuple[np.ndarray, dict]:
    """(mm as float32 with NaN, meta) of a file keep_rain wrote."""
    with np.load(path) as z:
        return unpack(z['mm']), json.loads(str(z['meta']))
