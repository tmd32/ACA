"""AC23. Reproduce original DEFLATE bits without inflating an embedded file.

Only the encoder searches for DEFLATE blocks. Each selected body has an
absolute bit range and explicit Huffman lengths. Headers, padding, filenames,
checksums, unselected blocks and any other bytes are opaque gaps. No inner
filename is interpreted and a backreference never allocates an expansion.
"""

from __future__ import annotations

import re
import struct
from collections import Counter
from itertools import accumulate

from .core import BLOCK, ACAError, require

MAX_GROUP = 64 * BLOCK
MAX_LAYOUT = 128 * BLOCK
MAX_ROWS = 32768
MAX_CUTS = 65535
MIN_BITS = 256
TREE_BYTES = 160
ROW = struct.Struct("<IIII")
U32 = struct.Struct("<I")
JOINED = 1 << 31
LEN_BITS = (0,) * 8 + tuple(i for i in range(1, 6) for _ in range(4)) + (0,)
LEN_BASE = (*tuple(accumulate((0, *(1 << b for b in LEN_BITS[:-2])))), 255)
DIST_BITS = (0,) * 4 + tuple(i for i in range(1, 14) for _ in range(2))
DIST_BASE = tuple(accumulate((0, *(1 << b for b in DIST_BITS[:-1]))))
# The last value has a unique one-symbol representation. Keep a flag in the
# distance for encoders that instead used symbol 284 with five extra bits.
LENGTHS = tuple(max(i for i, base in enumerate(LEN_BASE) if base <= value) for value in range(256))


def limit(size):
    return min(MAX_LAYOUT, 3 * size)


def _codes(lengths):
    """Construct canonical, bit-reversed codes for a little-endian bit writer."""
    counts = Counter(lengths)
    counts[0] = 0
    first = [0] * 16
    for i in range(1, 16):
        first[i] = (first[i - 1] + counts[i - 1]) << 1
        require(first[i] + counts[i] <= 1 << i, "Oversubscribed DEFLATE codes")
    table = []
    for width in lengths:
        if width:
            code = first[width]
            first[width] += 1
            table.append((int(format(code, f"0{width}b")[::-1], 2), width))
        else:
            table.append((0, 0))
    return table


class _Writer:
    """Fill one bit interval, preserving both partially occupied edges."""

    def __init__(self, dest, start, end):
        self.dest = dest
        self.index, self.live = divmod(start, 8)
        self.buf = dest[self.index] if self.live else 0
        self.left = end - start

    def put(self, value, width):
        require(0 < width <= self.left, "Invalid DEFLATE token width")
        self.buf |= value << self.live
        self.left -= width
        self.live += width
        while self.live >= 8:
            self.dest[self.index] = self.buf & 255
            self.index += 1
            self.buf >>= 8
            self.live -= 8

    def finish(self):
        require(not self.left, "Wrong DEFLATE bit count")
        if self.live:
            self.dest[self.index] |= self.buf


def _put_match(writer, ll, dd, n, value):
    if value & 32768:
        require(n == 255, "Invalid long DEFLATE match")
        k = 27
    else:
        k = LENGTHS[n]
    writer.put(*ll[257 + k])
    if LEN_BITS[k]:
        writer.put(n - LEN_BASE[k], LEN_BITS[k])
    delta = value & 32767
    bits = max(0, delta.bit_length() - 2)
    j = (bits << 1) + (delta >> bits)
    writer.put(*dd[j])
    if bits:
        writer.put(delta - DIST_BASE[j], bits)


def _gap(dst, data, pos, start, end):
    """Copy gap bytes. Bits reserved for either adjacent body must be zero."""
    first, last = start // 8, (end + 7) // 8
    count = last - first
    require(0 <= count <= len(data) - pos, "Truncated DEFLATE gap")
    if start % 8:
        require(not data[pos] & ((1 << (start % 8)) - 1), "Nonzero gap prefix")
    if end % 8:
        require(not data[pos + count - 1] >> (end % 8), "Nonzero gap suffix")
    dst[first:last] = data[pos : pos + count]
    return pos + count


def _restore(body, size):
    count = U32.unpack_from(body)[0]
    require(0 < count <= MAX_ROWS, "Invalid DEFLATE block count")
    tables = U32.size + count * ROW.size
    pos = tables + TREE_BYTES * count
    require(pos <= len(body), "Missing DEFLATE tables")
    rows = body[U32.size : tables]
    out = bytearray(size)
    at = literals = pairs = 0
    for start, end, n, m in ROW.iter_unpack(rows):
        require(
            at <= start and start + MIN_BITS <= end <= 8 * size and n + m * 2 < end - start,
            "Invalid DEFLATE interval",
        )
        pos = _gap(out, body, pos, at, start)
        literals += n
        pairs += m
        at = end
    pos = _gap(out, body, pos, at, size * 8)
    runs = pos + literals
    lengths = len(body) - pairs * 3
    require(pairs <= lengths - runs <= pairs + literals // 255, "Invalid DEFLATE lane sizes")
    used = 0
    for start, end, n, m in ROW.iter_unpack(rows):
        seq = [v for b in body[tables : tables + TREE_BYTES] for v in (b & 15, b >> 4)]
        tables += TREE_BYTES
        ll = _codes(seq[:288])
        dd = _codes(seq[288:])
        writer = _Writer(out, start, end)
        stop = pos + n
        for _ in range(m):
            run = 0
            while True:
                require(runs < lengths, "Truncated DEFLATE literal run")
                b = body[runs]
                runs += 1
                run += b
                if b < 255:
                    break
            require(run <= stop - pos, "Long DEFLATE literal run")
            for x in body[pos : pos + run]:
                writer.put(*ll[x])
            pos += run
            lane = lengths + used
            d = body[lane + pairs] | (body[lane + 2 * pairs] << 8)
            _put_match(writer, ll, dd, body[lane], d)
            used += 1
        for x in body[pos:stop]:
            writer.put(*ll[x])
        pos = stop
        writer.put(*ll[256])
        writer.finish()
    require(runs == lengths, "Unused DEFLATE literal runs")
    return bytes(out)


def _connected(body, size):
    """Remove the optional table of 12-byte PNG chunk boundaries."""
    count = U32.unpack_from(body)[0]
    if not count & JOINED:
        return body, ()
    n = U32.unpack_from(body, 4)[0]
    end = 8 + 4 * n
    require(0 < n <= MAX_CUTS and end < len(body), "Invalid DEFLATE joins")
    cuts = []
    cursor = 0
    for (pos,) in U32.iter_unpack(memoryview(body)[8:end]):
        require(cursor <= pos <= size - 12, "Overlapping DEFLATE joins")
        cursor = pos + 12
        cuts.append(pos)
    return b"".join((U32.pack(count ^ JOINED), memoryview(body)[end:])), cuts


def _unjoin(data, cuts):
    if not cuts:
        return data
    # The removed boundary bytes follow the normalized stream in input order.
    source = memoryview(data)
    result = []
    cursor = 0
    tail = len(data) - 12 * len(cuts)
    for i, cut in enumerate(cuts):
        stop = cut - 12 * i
        result.append(source[cursor:stop])
        result.append(source[tail + 12 * i : tail + 12 * (i + 1)])
        cursor = stop
    result.append(source[cursor:tail])
    return b"".join(result)


def inverse(data, size, kernels=None):
    require(0 < size <= MAX_GROUP and 8 <= len(data) <= limit(size), "Invalid DEFLATE layout size")
    body, cuts = _connected(data, size)
    if hasattr(kernels, "undeflate"):
        try:
            result = kernels.undeflate(body, size)
        except ValueError as exc:
            raise ACAError("Invalid native DEFLATE layout") from exc
    else:
        result = _restore(memoryview(body), size)
    require(len(result) == size, "Wrong DEFLATE output size")
    return _unjoin(result, cuts)


# Locators only, never an instruction to extract an enclosed member.
_GZIP = b"\x1f\x8b\x08"
_LOCAL = b"PK\x03\x04"
_IDAT = b"IDAT"
_PNG = b"\x89PNG\r\n\x1a\n"
_ZLIB = re.compile(rb"\x78[\x01\x5e\x9c\xda]")
_BE = struct.Struct(">I")
_LE = struct.Struct("<H")


def _zlib(data, pos):
    return (
        pos + 2 <= len(data)
        and data[pos] & 15 == 8
        and data[pos] <= 0x78
        and not data[pos + 1] & 32
        and (data[pos] * 256 + data[pos + 1]) % 31 == 0
    )


def _gzip(data, pos):
    """Skip optional fields with bounded searches for the two NUL terminators."""
    if pos + 10 > len(data):
        return None
    flags = data[pos + 3]
    if flags & 224:
        return None
    p = pos + 10
    if flags & 4:
        if p + 2 > len(data):
            return None
        p += 2 + _LE.unpack_from(data, p)[0]
    for flag in (8, 16):
        if flags & flag:
            end = data.find(b"\x00", p, p + 65536)
            if end < 0:
                return None
            p = end + 1
    return p + (2 if flags & 2 else 0)


def _zip(data, pos):
    if pos + 30 > len(data) or data[pos + 6] & 1 or data[pos + 8 : pos + 10] != b"\x08\0":
        return None
    return pos + 30 + _LE.unpack_from(data, pos + 26)[0] + _LE.unpack_from(data, pos + 28)[0]


def _find(data, marker):
    pos = 0
    for _ in range(MAX_ROWS):
        pos = data.find(marker, pos)
        if pos < 0:
            break
        yield pos
        pos += len(marker)


def probe(data):
    """Cheap positive hints. The full group must still parse and win."""
    if _PNG in data or _zlib(data, 0):
        return True
    if any(_gzip(data, p) is not None for p in _find(data, _GZIP)):
        return True
    if any(_zip(data, p) is not None for p in _find(data, _LOCAL)):
        return True
    return any(_zlib(data, p + 4) for p in _find(data, _IDAT))


def _join(data):
    """Temporarily move CRC, next length and next IDAT marker to the end."""
    cuts = []
    pos = 4
    while len(cuts) < MAX_CUTS:
        index = data.find(_IDAT, pos)
        if index < 0:
            break
        pos = index + 4
        last = pos + _BE.unpack_from(data, index - 4)[0]
        if data[last + 8 : last + 12] != _IDAT:
            continue
        while len(cuts) < MAX_CUTS and data[last + 8 : last + 12] == _IDAT:
            cuts.append(last)
            pos = last + 12
            last = pos + _BE.unpack_from(data, last + 4)[0]
    if not cuts:
        return data, ()
    view = memoryview(data)
    parts = []
    trail = bytearray()
    start = 0
    for cut in cuts:
        parts.append(view[start:cut])
        trail += view[cut : cut + 12]
        start = cut + 12
    parts.extend((view[start:], trail))
    return b"".join(parts), cuts


def _locations(data):
    sites = set()
    for marker, offset in ((_GZIP, _gzip), (_LOCAL, _zip)):
        for pos in _find(data, marker):
            addr = offset(data, pos)
            if addr is not None and addr < len(data):
                sites.add(addr)
    if len(data) > 2 and _zlib(data, 0):
        sites.add(2)
    for p in _find(data, _IDAT):
        if p + 6 < len(data) and _zlib(data, p + 4):
            sites.add(p + 6)
    # Concatenated zlib members can appear without a surrounding container.
    if 2 in sites:
        for match in _ZLIB.finditer(data):
            if match.end() < len(data):
                sites.add(match.end())
            if len(sites) >= MAX_ROWS:
                break
    chosen = sorted(sites)[:MAX_ROWS]
    return struct.pack(f"<{len(chosen)}I", *chosen)


def transform(data, kernels):
    if (
        not 1024 <= len(data) <= MAX_GROUP
        or not hasattr(kernels, "deflate_tokens")
        or not probe(data)
    ):
        return None
    prepared, cuts = _join(data)
    sites = _locations(prepared)
    if not sites:
        return None
    body = kernels.deflate_tokens(prepared, sites)
    if not body:
        return None
    rows = U32.unpack_from(body)[0]
    view = memoryview(body)
    coded = matches = 0
    for start, end, _, n in ROW.iter_unpack(view[4 : 4 + rows * ROW.size]):
        coded += end - start
        matches += n
    if coded < 8 * max(512, len(data) // 40):
        return None
    if cuts:
        head = struct.pack(f"<{len(cuts) + 2}I", rows | JOINED, len(cuts), *cuts)
        if len(body) + len(head) - 4 > limit(len(data)):
            return None
        body = b"".join((head, view[4:]))
    return body, dict(
        feature="deflate",
        blocks=rows,
        payload_bits=coded,
        matches=matches,
        joins=len(cuts),
        transformed_bytes=len(body),
    )
