"""The newest parsed file per source, in memory. Ingest swaps a whole object in; readers take a reference, so a
request never sees half an update."""
from __future__ import annotations

import datetime as dt
import threading
from dataclasses import dataclass, field


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


@dataclass
class Entry:
    value: object
    data_time: dt.datetime      # the time the data is about (radar issue time, observation time, warning snapshot)
    fetched: dt.datetime        # when this server read it
    filename: str


@dataclass
class Store:
    entries: dict[str, Entry] = field(default_factory=dict)
    errors: dict[str, tuple[dt.datetime, str]] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def put(self, kind: str, value, data_time: dt.datetime, filename: str) -> bool:
        """Keep the newest; an older file arriving late (a replayed notification) is ignored."""
        with self._lock:
            cur = self.entries.get(kind)
            if cur and cur.data_time > data_time:
                return False
            self.entries[kind] = Entry(value, data_time, utcnow(), filename)
            self.errors.pop(kind, None)
            return True

    def get(self, kind: str) -> Entry | None:
        return self.entries.get(kind)

    def fail(self, kind: str, message: str) -> None:
        with self._lock:
            self.errors[kind] = (utcnow(), message[:300])
