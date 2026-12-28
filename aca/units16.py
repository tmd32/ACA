"""AC19 byte-exact local dictionaries for aligned 16-bit units."""

import struct
import sys
from array import array
from collections import Counter
from compression import zstd

from .core import BLOCK, require

COUNT = struct.Struct("<H")
MAX_GROUP = 64 * BLOCK
MAX_SYMBOLS = 65536 - 255


def single_count(count):
    """K short ranks leave 256 * (256 - K) slots for longer ranks."""
    return min(256, (65536 - count) // 255)


def _transform(data):
    view = memoryview(data)[: len(data) & ~1]
    if sys.byteorder == "little":
        units = view.cast("H")
    else:
        units = array("H")
        units.frombytes(view)
        units.byteswap()
    counts = Counter(units)
    count = len(counts)
    if not 0 < count <= MAX_SYMBOLS:
        return None
    k = single_count(count)
    ordered = sorted(counts, key=lambda value: (-counts[value], value))
    if sum(counts[u] for u in ordered[:k]) <= COUNT.size + 2 * count:
        return None
    out = bytearray(COUNT.pack(count))
    codes = {}
    for i, value in enumerate(ordered):
        out += COUNT.pack(value)
        codes[value] = bytes([i]) if i < k else bytes([k + ((i - k) >> 8), (i - k) & 255])
    for value in units:
        out += codes[value]
    if len(data) & 1:
        out.append(data[-1])
    return bytes(out)


def probe(data, kernels=None, *, text=False, allow_alphabets=False):
    """Price the whole dictionary and its codes against a plain frame."""
    sample = data[:65536]
    if len(sample) < 4096:
        return False
    # Digit lists can look deceptively good as pairs at a low probe level.
    # Leave ordinary ASCII text to its text codecs. UTF-16 ASCII includes NULs.
    if text and b"\x00" not in sample and sample.isascii():
        return False
    candidate = getattr(kernels, "encode_units16", _transform)(sample)
    if not candidate:
        return False
    prior = len(zstd.compress(sample, level=4))
    if prior < 256:
        return False
    if 100 * len(zstd.compress(candidate, level=4)) <= 97 * prior:
        return True
    if not allow_alphabets or COUNT.unpack_from(candidate)[0] < 32:
        return False
    # The explicit AC19 table can dominate a small or diverse sample.
    # Price the AC20 header and body together before declining this family.
    from . import alphabets

    header, stream, _ = alphabets.project(candidate, "units16", len(sample), kernels)
    return 100 * (len(header) + len(zstd.compress(stream, level=4))) <= 97 * prior


def transform(data, kernels=None, *, allow_short=False):
    if not (8192 if allow_short else 65536) <= len(data) <= MAX_GROUP or not probe(
        data, kernels, allow_alphabets=allow_short
    ):
        return None
    return getattr(kernels, "encode_units16", _transform)(data)


def inverse(data, size):
    require(5 <= len(data) < size <= MAX_GROUP, "Invalid 16-bit unit length")
    count = COUNT.unpack_from(data)[0]
    end = len(data) - (size & 1)
    pos = COUNT.size + 2 * count
    require(0 < count <= MAX_SYMBOLS and pos + (size >> 1) <= end, "Invalid 16-bit alphabet")
    k = single_count(count)
    table = [data[i : i + 2] for i in range(COUNT.size, pos, 2)]
    out = bytearray()
    while pos < end:
        rank = data[pos]
        pos += 1
        if rank >= k:
            require(pos < end, "Truncated 16-bit code")
            rank = k + ((rank - k) << 8) + data[pos]
            pos += 1
        require(rank < count and len(out) + 2 <= size, "Invalid 16-bit code")
        out += table[rank]
    if size & 1:
        out.append(data[-1])
    require(len(out) == size, "Wrong 16-bit output size")
    return bytes(out)


def propose(data, goal, kernels, *, allow_phrases=True):
    """Return the smallest complete candidate without timing the inverse."""
    from .ranked import trials

    return next(trials(data, "units16", goal, kernels, allow_phrases=allow_phrases), None)
