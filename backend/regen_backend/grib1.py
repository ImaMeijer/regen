"""A small GRIB edition 1 reader, enough for the HARMONIE files of the KNMI (datasets harmonie_arome_cy43_p1 and
_p2a): grid-point data with simple packing on a regular lat-lon grid, with or without a bitmap. Pure numpy, so the
backend needs no ecCodes for HARMONIE. Field numbers are those of the HIRLAM/HARMONIE code table 253.

Decoding (WMO FM 92 GRIB edition 1): value = (R + X * 2**E) / 10**D, with R the reference value (an IBM float),
E the binary and D the decimal scale factor, and X the packed integer of `bits` bits."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

import numpy as np


def _u24(b, o: int) -> int:
    return int.from_bytes(b[o:o + 3], 'big')


def _s24(b, o: int) -> int:
    v = _u24(b, o)
    return -(v & 0x7FFFFF) if v & 0x800000 else v


def _s16(b, o: int) -> int:
    v = int.from_bytes(b[o:o + 2], 'big')
    return -(v & 0x7FFF) if v & 0x8000 else v


def ibm_float(b) -> float:
    """IBM single precision: sign bit, 7-bit exponent of 16 (bias 64), 24-bit fraction."""
    sign = -1.0 if b[0] & 0x80 else 1.0
    return sign * int.from_bytes(b[1:4], 'big') / float(1 << 24) * 16.0 ** ((b[0] & 0x7F) - 64)


@dataclass(frozen=True)
class Grid:
    """Regular lat-lon grid; row 0 is the first latitude (la1), column 0 the first longitude (lo1)."""
    ni: int
    nj: int
    la1: float
    lo1: float
    di: float
    dj: float          # signed: positive when rows go north

    def lat(self, j):
        return self.la1 + j * self.dj

    def lon(self, i):
        return self.lo1 + i * self.di


@dataclass
class Message:
    buf: memoryview
    table: int
    param: int
    ltype: int
    level: int
    p1: int
    p2: int
    tri: int           # time range indicator: 0 instant, 2 max/min between p1 and p2, 4 accumulated from p1 to p2
    grid: Grid
    _bds: int
    _bms: int | None
    _D: int

    @property
    def key(self) -> tuple[int, int, int, int]:
        return self.param, self.ltype, self.level, self.tri

    def values(self) -> np.ndarray:
        """(nj, ni) float32, NaN where the bitmap says missing."""
        b, q = self.buf, self._bds
        nbits = b[q + 10]
        E, R = _s16(b, q + 4), ibm_float(b[q + 6:q + 10])
        if b[q + 3] & 0xF0 & ~0x30:
            raise ValueError(f'GRIB1 field {self.key}: no simple grid-point packing (flags {b[q + 3]:08b})')
        n = self.grid.ni * self.grid.nj
        present = None
        if self._bms is not None:
            ln = _u24(b, self._bms)
            if int.from_bytes(b[self._bms + 4:self._bms + 6], 'big') != 0:
                raise ValueError('GRIB1: predefined bitmaps are not supported')
            present = np.unpackbits(np.frombuffer(b[self._bms + 6:self._bms + ln], np.uint8))[:n].astype(bool)
        count = int(present.sum()) if present is not None else n
        data = np.frombuffer(b[q + 11:q + _u24(b, q)], np.uint8)
        if nbits == 0:
            x = np.zeros(count, np.float64)
        elif nbits == 8:
            x = data[:count].astype(np.float64)
        elif nbits == 16:
            x = data[:count * 2].view('>u2').astype(np.float64)
        elif nbits == 24:
            t = data[:count * 3].reshape(-1, 3).astype(np.uint32)
            x = ((t[:, 0] << 16) | (t[:, 1] << 8) | t[:, 2]).astype(np.float64)
        else:
            bits = np.unpackbits(data)[:count * nbits].reshape(count, nbits)
            x = (bits.astype(np.uint64) << np.arange(nbits - 1, -1, -1, dtype=np.uint64)).sum(axis=1).astype(np.float64)
        vals = (R + x * 2.0 ** E) / 10.0 ** self._D
        if present is not None:
            full = np.full(n, np.nan)
            full[present] = vals
            vals = full
        return vals.reshape(self.grid.nj, self.grid.ni).astype(np.float32)


def messages(data: bytes) -> Iterator[Message]:
    """Every GRIB1 message in a byte string, headers parsed, values decoded only when asked."""
    buf = memoryview(data)
    off = 0
    while True:
        i = data.find(b'GRIB', off)
        if i < 0 or i + 8 > len(data):
            return
        total = _u24(buf, i + 4)
        if buf[i + 7] != 1:
            raise ValueError(f'GRIB edition {buf[i + 7]} at byte {i}, expected 1')
        m = buf[i:i + total]
        p = 8
        plen = _u24(m, p)
        pds = m[p:p + plen]
        flag = pds[7]
        q = p + plen
        if not flag & 0x80:
            raise ValueError('GRIB1 without a grid description is not supported')
        g = m[q:q + _u24(m, q)]
        if g[5] != 0:
            raise ValueError(f'GRIB1 grid type {g[5]}: only regular lat-lon (0) is supported')
        scan = g[27]
        if scan & 0x80 or scan & 0x20:
            raise ValueError(f'GRIB1 scanning mode {scan:08b} not supported')
        la1, lo1 = _s24(g, 10) / 1000, _s24(g, 13) / 1000
        di, dj = int.from_bytes(g[23:25], 'big') / 1000, int.from_bytes(g[25:27], 'big') / 1000
        grid = Grid(int.from_bytes(g[6:8], 'big'), int.from_bytes(g[8:10], 'big'), la1, lo1, di, dj if scan & 0x40 else -dj)
        q += len(g)
        bms = None
        if flag & 0x40:
            bms = q
            q += _u24(m, q)
        yield Message(m, pds[3], pds[8], pds[9], int.from_bytes(pds[10:12], 'big'), pds[18], pds[19], pds[20], grid,
                      q, bms, _s16(pds, 26))
        off = i + total
