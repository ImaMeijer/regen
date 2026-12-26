"""The own model (gradient boosted trees and a small neural network) in the two-hour bars of a place.

The model runs in a service of its own, regen-nowcast (tools/nowcast_server.py). The two only share two small files in
memory (/run is a tmpfs, so nothing reaches the disk):
  plekken.json    written here: the radar cells (1 km) that were asked for in the last two hours, without anything about
                  who asked. Not the position itself, and gone when the service stops. The privacy statement says so
                  (website/privacy): a change here is a change there.
  uitkomst.json   written by regen-nowcast after every radar image: per cell dry, light or from 1 mm/h, per quarter.
So a request never waits for the model. No file, an old one, or a cell that is not in it yet: the KNMI nowcast stays.

What the bars show (agreed on 21 December 2026, verificatie/nowcast/lat2.md): the first 15 minutes the KNMI nowcast;
after that the model decides per quarter between dry, light (0.1 to 1 mm/h) and from 1 mm/h. The amount stays the KNMI's
when it is in that class, and becomes 0 or the usual amount of the class when it is not."""
from __future__ import annotations

import json
import os

MAX_AGE = 900          # s: a result on a radar image older than this is not shown
KEEP = 7200            # s: how long a cell that was asked stays on the list
MAX_CELLS = 250        # at most this many cells on the list, the ones asked last; the rest gets the KNMI nowcast
WRITE_EVERY = 60       # s: a cell that is on the list already only moves its time in the file this often


def own_mmh(mmh: float | None, end: float, t: float, classes, leads, usual: dict) -> float | None:
    """The intensity of the 5 minutes that end at `end`: the KNMI's `mmh`, kept within the class the model gives for
    that quarter. `t` is the radar image the model started from, `leads` the minutes after it that `classes` are for."""
    lead = (end - t) / 60
    if mmh is None or not 15 < lead <= 120:
        return mmh
    c = int(classes[min(range(len(leads)), key=lambda k: abs(leads[k] - lead))])
    if c == (2 if mmh >= 1 else 1 if mmh >= 0.1 else 0):
        return mmh
    return 0.0 if c == 0 else usual['licht' if c == 1 else 'vanaf1']


class OwnNowcast:
    def __init__(self, asked_path: str, result_path: str):
        self.asked_path, self.result_path = asked_path, result_path
        self.cells: dict[tuple[int, int], float] = {}
        self.written, self.stamp, self.body = 0.0, None, None

    def ask(self, cell: tuple[int, int], now: float) -> None:
        """Puts a cell on the list. Never raises: a full or missing directory only means no model."""
        last = self.cells.pop(cell, None)
        new = last is None or now - last > KEEP
        self.cells[cell] = now                                 # to the end: the one asked last stays longest
        if not new and now - self.written < WRITE_EVERY:
            return
        self._write(now)

    def forget(self, now: float) -> None:
        """Takes the cells off the list that nobody asked for in two hours. ask() does that too, but on a quiet night
        nobody asks; /health calls this one, and regen-hartslag asks for /health every five minutes."""
        if any(now - a > KEEP for a in self.cells.values()):
            self._write(now)

    def _write(self, now: float) -> None:
        self.cells = dict([(c, a) for c, a in self.cells.items() if now - a <= KEEP][-MAX_CELLS:])
        try:
            with open(self.asked_path + '.part', 'w', encoding='utf-8') as fh:
                json.dump([[*c, round(a)] for c, a in self.cells.items()], fh, separators=(',', ':'))
            os.replace(self.asked_path + '.part', self.asked_path)
            self.written = now
        except OSError:
            pass

    def read(self) -> dict | None:
        try:
            st = os.stat(self.result_path)
            stamp = (st.st_ino, st.st_mtime_ns, st.st_size)   # regen-nowcast puts a new file in its place
            if stamp != self.stamp:
                with open(self.result_path, encoding='utf-8') as fh:
                    self.body = json.load(fh)
                self.stamp = stamp
        except (OSError, ValueError):
            self.stamp = self.body = None
        return self.body

    def slots(self, cell: tuple[int, int], slots: list[dict], now: float) -> tuple[list[dict], float | None]:
        """(the bars with the model in them, the time of its radar image), or the bars as they came and None."""
        try:
            body = self.read()
            classes = body and body['cellen'].get(f'{cell[0]},{cell[1]}')
            if not classes or not -60 <= now - body['t'] <= MAX_AGE:
                return slots, None
            return [{**s, 'mmh': own_mmh(s['mmh'], s['start'].timestamp() + 300, body['t'], classes, body['minuten'], body['gewoon'])}
                    for s in slots], body['t']
        except (KeyError, TypeError, ValueError, IndexError, AttributeError):   # a file of another shape: the KNMI's
            return slots, None

    def status(self, now: float) -> dict:
        self.forget(now)
        body = self.read()
        t = body.get('t') if isinstance(body, dict) else None
        return {'age_minutes': round((now - t) / 60, 1) if t else None, 'fresh': bool(t) and now - t <= MAX_AGE}


def from_env() -> OwnNowcast | None:
    """On the server both paths are in the unit file; without them there is no own model."""
    asked, result = os.environ.get('REGEN_PLEKKEN'), os.environ.get('REGEN_UITKOMST')
    return OwnNowcast(asked, result) if asked and result else None
