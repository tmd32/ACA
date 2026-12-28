"""Bounded per-tile predictors for heterogeneous data. No external schema."""

import re
import struct
import sys
from array import array
from collections import Counter
from compression import zstd

from . import lines, rules
from .core import BLOCK, ACAError, require

MAX_GROUP = 64 * BLOCK
TILE = BLOCK // 2
ITEM = struct.Struct("<BH")
CALL = re.compile(rb"[\xe8\xe9]")
RAW, BRANCH, STEP, MEAN, GRADIENT, MEDIAN = range(6)
MAX_STRIDE = 4096
BIG = 8
ODD = 16
RECORD = 32
LINES = 36
PRINTABLE = bytes([9, 10, 13, *range(32, 127)])


def limit(n):
    return n + ITEM.size * ((n + TILE - 1) // TILE)


def _code(data, undo):
    # Always advance five bytes, even on a non-canonical high byte. This
    # prevents an overlapping code from changing the decoder's decision.
    out = bytearray(data)
    i = 0
    while match := CALL.search(data, i):
        pos = match.end()
        if pos + 4 > len(data):
            break
        if data[pos + 3] in (0, 255):
            val = int.from_bytes(data[pos : pos + 4], "little")
            val = (val + (-pos if undo else pos)) & 0x1FFFFFF
            if val >> 24:
                val |= 0xFE000000
            out[pos : pos + 4] = val.to_bytes(4, "little")
        i = pos + 4
    return bytes(out)


def _words(data, start, big):
    stop = len(data) - (len(data) - start) % 2
    a = array("H", data[start:stop])
    if (sys.byteorder == "big") != big:
        a.byteswap()
    return a


def _pixels(data, code, gap, undo):
    start = int(bool(code & ODD))
    big = bool(code & BIG)
    mode = code & 7
    n = (len(data) - start) // 2
    end = start + 2 * n
    if undo:
        a = array("H", [0]) * n
    else:
        a = _words(data, start, big)
        out = bytearray(data)
    left = 0
    for i in range(n):
        pred = left
        if gap and i > gap:
            top = a[i - gap]
            if mode == MEAN:
                pred = (left + top) // 2
            else:
                pred = left + top - a[i - gap - 1]
                if mode == MEDIAN:
                    pred = max(min(left, top), min(max(left, top), pred))
        if undo:
            value = data[start + i] + 256 * data[start + n + i]
            left = (pred + ((value >> 1) ^ -(value & 1))) & 65535
            a[i] = left
        else:
            left = a[i]
            diff = (left - pred) & 65535
            value = ((diff << 1) ^ -(diff >> 15)) & 65535
            out[start + i] = value & 255
            out[start + n + i] = value >> 8
    if not undo:
        return bytes(out)
    if (sys.byteorder == "big") != big:
        a.byteswap()
    return data[:start] + a.tobytes() + data[end:]


def _period(buf):
    # Use an odd sample step, separate from the 16-bit row predictor.
    where = range(128, len(buf), 61)

    def score(k):
        s = 0
        for i in where:
            x = abs(buf[i] - buf[i - k])
            s += 8 if not x else 5 if x < 4 else int(x < 32)
        return s

    scores = [0] + [score(i) for i in range(1, 129)]
    high, baseline = max(scores), sum(scores) // 128
    if high * 10 <= baseline * 13 or high * 5 <= len(where) * 3:
        return 0
    for i in range(1, 129):
        if scores[i] * 4 >= high * 3 and (i > 64 or scores[2 * i] * 2 > high):
            return i
    return 0


def _fields(data, unit, width, phase, undo):
    # Slice whole units out of records. Carry the leading and trailing fragments literally.
    rows = (len(data) - phase) // width
    end = phase + rows * width
    out = bytearray(data)
    for j in range(0, width, unit):
        for k in range(unit):
            start = phase + j * rows + k
            lane = slice(start, start + rows * unit, unit)
            table = slice(phase + j + k, end, width)
            if undo:
                out[table] = data[lane]
            else:
                out[lane] = data[table]
    return bytes(out)


def _field_candidate(data, probe, offset, base):
    # Require a clear short-range period and measurable savings. The full
    # compressed frame (including all descriptors) will still have to win.
    if not data or len(probe.translate(None, PRINTABLE)) * 16 < len(probe):
        return None
    width = getattr(rules.kernels, "period", _period)(probe)
    if width < 4:
        return None
    results = []
    for exponent, unit in enumerate((1, 2, 4, 8)):
        if width % unit or width == unit:
            continue
        code = RECORD + exponent
        values = []
        for phase in range(unit):
            param = width + (phase << 8)
            trial = apply(probe, code, param, kernels=rules.kernels)
            values.append((len(zstd.compress(trial, level=4)), (phase + offset) % unit))
        score, phase = min(values)
        if score * 100 <= base * 98:
            results.append((score, code, width + (phase << 8)))
    if not results:
        return None
    # A short probe may favor byte planes even when intact words work
    # better on a large frame. Validate promising widths on the whole tile.
    control = len(zstd.compress(data, level=13))
    result = (control, RAW, 0)
    for _, code, param in results:
        trial = apply(data, code, param, kernels=rules.kernels)
        result = min(result, (len(zstd.compress(trial, level=13)), code, param))
    return result[1:] if result[0] * 100 <= control * 98 else None


def apply(data, code, gap, undo=False, kernels=None):
    method = code & 7
    if code == LINES:
        require(undo, "Expected an encoded line tile")
        if hasattr(kernels, "unlines"):
            try:
                return kernels.unlines(data, gap)
            except ValueError as exc:
                raise ACAError("Invalid line tile") from exc
        return lines.inverse(data, gap)
    if code == RAW and not gap:
        return data
    records = RECORD <= code <= RECORD + 3
    if records:
        unit = 1 << (code - RECORD)
        width, phase = gap & 255, gap >> 8
        require(
            4 <= width <= 128
            and width > unit
            and width % unit == 0
            and 0 <= phase < unit
            and phase + width <= len(data),
            "Invalid record tile",
        )
    require(
        records
        or (code == BRANCH and gap == 0)
        or (
            0 <= code < 32
            and STEP <= method <= MEDIAN
            and ((method == STEP and not gap) or (method != STEP and 1 <= gap <= MAX_STRIDE))
            and len(data) >= 2 + bool(code & ODD)
        ),
        "Invalid tile predictor",
    )
    if hasattr(kernels, "signal"):
        try:
            return kernels.signal(data, code, gap, undo)
        except ValueError as exc:
            raise ACAError("Invalid signal tile") from exc
    if records:
        return _fields(data, unit, width, phase, undo)
    if method == BRANCH:
        return _code(data, undo)
    return _pixels(data, code, gap, undo)


def _changes(a, step, where):
    return sum(abs(((a[i] - a[i - step] + 32768) & 65535) - 32768) for i in where)


def _proposals(data):
    if data.count(232) + data.count(233) >= len(data) // 320:
        yield BRANCH, 0
    costs = []
    for odd in (0, 1):
        for big in (False, True):
            a = _words(data, odd, big)
            where = range(1, len(a), 43)
            score = _changes(a, 1, where)
            costs.append((score, odd * ODD + int(big) * BIG, a))
    best, flags, a = min(costs)
    if not best or best > len(range(1, len(a), 43)) * 4096:
        return
    yield STEP | flags, 0
    # Use a bounded cross-section, then verify a strong row predictor
    # against the entire probe. Include non-power-of-two pitches.
    if len(a) < 8192:
        return
    where = range(MAX_STRIDE, len(a), max(1, (len(a) - MAX_STRIDE) // 96))
    if hasattr(rules.kernels, "pitch"):
        gap = rules.kernels.pitch(data, int(bool(flags & ODD)), int(bool(flags & BIG)))
    else:
        gap = min(range(16, MAX_STRIDE + 1), key=lambda step: _changes(a, step, where))
    if _changes(a, gap, where) > 3 * _changes(a, 1, where):
        return
    for mode in (MEAN, GRADIENT, MEDIAN):
        yield mode | flags, gap


def _pick(data):
    if len(data) < 16384:
        return RAW, 0
    size = min(len(data), 65536)
    start = (len(data) - size) // 4 * 2
    probe = data[start : start + size]
    base = len(zstd.compress(probe, level=4))
    if base * 32 < len(probe):
        return RAW, 0
    chosen = (base, RAW, 0)
    for code, gap in _proposals(probe):
        cost = len(zstd.compress(apply(probe, code, gap, kernels=rules.kernels), level=4))
        if cost * 100 < base * 99 and cost < chosen[0]:
            chosen = (cost, code, gap)
    if chosen[1] == RAW and len(data) >= 65536:
        fields = _field_candidate(data, probe, start, base)
        if fields:
            return fields
    return chosen[1:]


def transform(data):
    if not 16384 <= len(data) <= MAX_GROUP:
        return None
    header = bytearray()
    tiles = []
    stats = Counter()
    cache = {}
    for i in range(0, len(data), TILE):
        part = data[i : i + TILE]
        row_layout = lines.transform(part, cache)
        if row_layout:
            gap, body = row_layout
            header += ITEM.pack(LINES, gap)
            stats["covered_bytes"] += len(part)
            stats["line_tiles"] += 1
            tiles.append(body)
            continue
        code, gap = _pick(part)
        header += ITEM.pack(code, gap)
        if code:
            stats["covered_bytes"] += len(part)
            if code >= RECORD:
                stats["record_tiles"] += 1
            else:
                stats[
                    "branch_tiles" if code == BRANCH else "grid_tiles" if gap else "step_tiles"
                ] += 1
        tiles.append(apply(part, code, gap, kernels=rules.kernels))
    if not stats:
        return None
    return bytes(header) + b"".join(tiles), dict(stats)


def alternatives(data, transformed, metrics):
    """Keep the other tile models available when a local line trial overfits."""
    n = len(transformed) - len(data)
    yield transformed[:n], memoryview(transformed)[n:], metrics
    if "line_tiles" not in metrics or not any(
        key in metrics for key in ("branch_tiles", "step_tiles", "record_tiles", "grid_tiles")
    ):
        return
    trial = bytearray(transformed)
    stats = metrics.copy()
    stats["omitted_line_tiles"] = stats.pop("line_tiles")
    for i in range(0, n, ITEM.size):
        code, _ = ITEM.unpack_from(transformed, i)
        if code == LINES:
            at = i // ITEM.size * TILE
            size = min(TILE, len(data) - at)
            trial[n + at : n + at + size] = memoryview(data)[at : at + size]
            ITEM.pack_into(trial, i, RAW, 0)
            stats["covered_bytes"] -= size
    yield bytes(trial[:n]), memoryview(trial)[n:], stats


def inverse(data, size, kernels=None):
    require(0 < size <= MAX_GROUP and len(data) == limit(size), "Invalid signal group length")
    start = len(data) - size
    out = []
    for idx in range(0, start, ITEM.size):
        code, gap = ITEM.unpack_from(data, idx)
        i = start + idx // ITEM.size * TILE
        out.append(apply(data[i : i + TILE], code, gap, True, kernels))
    return b"".join(out)
