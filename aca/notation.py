"""Factor out decimal runs and changes in indentation before coding words."""

import re
import struct
import sys
from array import array
from compression import zstd

from . import rules, tagged
from .core import BLOCK, ACAError, require

HEAD = struct.Struct("<IIIIB")  # word output, layout output, integers, side frame, indent marker
MAX_ITEMS = 6 * BLOCK
TILE = 1024
STRIDES = (0, 1, 2, 4)
MARKS = (13, 9, 30, 31)
DECIMAL = re.compile(rb"0|[1-9][0-9]{0,8}")
INDENT = re.compile(rb"\n(?:    ){1,63}+(?! )")
SCALAR = 999_999_999


def capacity(count):
    return 4 * count + (count + TILE - 1) // TILE


def _scan(src, mark, numbers):
    """Split leading zeroes as individual zeroes. Long runs are exact nine-digit pieces."""
    previous = moved = 0
    values = array("I")
    body = bytearray()
    at = 0
    if mark:
        for m in INDENT.finditer(src):
            n = (m.end() - m.start() - 1) // 4
            delta = n - previous
            if -9 <= delta <= 9:
                body += memoryview(src)[at : m.start()]
                body.extend((mark, 45 + delta + (10 if delta >= 3 else 0)))
                at = m.end()
                previous = n
                moved += 1
        body += memoryview(src)[at:]
        src, body, at = bytes(body), bytearray(), 0
    if numbers:
        for m in DECIMAL.finditer(src):
            if len(values) >= MAX_ITEMS:
                return None
            values.append(int(m[0]))
            body += memoryview(src)[at : m.start()]
            body.append(48)
            at = m.end()
        body += memoryview(src)[at:]
        src = bytes(body)
    if sys.byteorder != "little":
        values.byteswap()
    return src, values.tobytes(), moved


def _lanes(raw):
    values = array("I", raw)
    if sys.byteorder != "little":
        values.byteswap()
    out = bytearray()
    for stride in STRIDES:
        if stride:
            result = array("I")
            for i, x in enumerate(values):
                z = x - (values[i - stride] if i >= stride else 0)
                result.append((z << 1) ^ -(z < 0))
            if sys.byteorder != "little":
                result.byteswap()
            buf = result.tobytes()
        else:
            buf = raw
        for i in range(4):
            out += buf[i::4]
    return bytes(out)


def _planes(raw):
    # Choose independently on short sequences. Store the predictor map inside the frame.
    scan = getattr(rules.kernels, "number_lanes", _lanes)
    tags = bytearray()
    lanes = [bytearray() for _ in range(4)]
    for at in range(0, len(raw), TILE * 4):
        block = raw[at : at + TILE * 4]
        size = len(block)
        options = scan(block)
        n = size // 4
        key = min(
            range(len(STRIDES)),
            key=lambda k: len(zstd.compress(options[k * size : (k + 1) * size], level=3)),
        )
        tags.append(STRIDES[key])
        start = key * size
        for i in range(4):
            lanes[i] += options[start + n * i : start + n * (i + 1)]
    return b"".join([tags, *lanes])


def transform(src, *, tagged_layout=False):
    """Leave binary or tiny inputs to other layouts. Return a body and a separate column."""
    if not 65536 <= len(src) <= tagged.MAX_GROUP:
        return None
    mark = 0
    if not tagged_layout and src.count(b"\n    ") * 512 >= len(src):
        mark = next((x for x in MARKS if x not in src), 0)
    # Count without building a list of every match in a potentially 128 MiB group.
    digits = len(src) - len(src.translate(None, b"0123456789"))
    numbers = digits * 96 >= len(src)
    if not mark and not numbers:
        return None
    scan = getattr(rules.kernels, "number_scan", _scan)
    result = scan(src, mark, numbers)
    if result is None and mark:
        result = scan(src, mark, False)
    if not result:
        return None
    body, raw, moved = result
    count = len(raw) // 4
    if len(body) >= len(src) or not (count or moved):
        return None
    if not moved:
        mark = 0
    columns = _planes(raw)
    require(len(columns) == capacity(count), "Inconsistent numeric lanes")
    stats = dict(numbers=count, indents=moved, column_bytes=len(columns))
    return body, columns, mark, stats


def prefix(middle, source, count, mark, packed):
    return HEAD.pack(middle, source, count, len(packed), mark) + packed


def header(frame, size):
    require(HEAD.size < len(frame) <= size <= tagged.MAX_GROUP, "Invalid numeric frame")
    middle, source, count, length, mark = HEAD.unpack_from(frame)
    require(
        4 < middle < source <= size
        and count <= min(middle, MAX_ITEMS)
        and bool(length) == bool(count)
        and (not mark or mark in MARKS and source == size)
        and (mark or count)
        and HEAD.size + length < len(frame),
        "Invalid numeric lengths",
    )
    return middle, source, count, length, mark


def unpack(frame, size):
    middle, source, count, length, mark = header(frame, size)
    start = HEAD.size + length
    raw = b""
    if count:
        column = memoryview(frame)[HEAD.size : start]
        expected = capacity(count)
        try:
            info = zstd.get_frame_info(column)
            require(info.decompressed_size == expected, "Invalid numeric column header")
            dec = zstd.ZstdDecompressor(options={zstd.DecompressionParameter.window_log_max: 25})
            raw = dec.decompress(column, expected + 1)
        except zstd.ZstdError as exc:
            raise ACAError("Invalid numeric column") from exc
        require(dec.eof and not dec.unused_data and len(raw) == expected, "Invalid numeric column")
    return middle, memoryview(frame)[start:], (source, count, mark, raw)


def inverse(body, size, source, count, mark, raw):
    require(
        4 < len(body) < source <= size <= tagged.MAX_GROUP
        and 0 <= count <= min(len(body), MAX_ITEMS)
        and (not mark or mark in MARKS and source == size)
        and len(raw) == capacity(count),
        "Invalid numeric layout",
    )
    first = (count + TILE - 1) // TILE
    hist = [0] * 4
    prev = items = at = 0
    out = bytearray()
    pattern = b"[" + (bytes([mark]) if mark else b"") + (b"0" if count else b"") + b"]"
    require(mark or count, "Empty numeric layout")
    for m in re.finditer(pattern, body):
        p = m.start()
        require(p >= at and p - at < source - len(out), "Excess numeric literal")
        out += memoryview(body)[at:p]
        at = p + 1
        if body[p] == mark and mark:
            require(
                at < len(body) and (36 <= body[at] <= 47 or 58 <= body[at] <= 64),
                "Bad indentation code",
            )
            prev += body[at] - (55 if body[at] > 47 else 45)
            at += 1
            require(1 <= prev <= 63 and len(out) + 1 + 4 * prev <= source, "Excess indentation")
            out += b"\n" + b"    " * prev
        else:
            require(items < count, "Excess numeric references")
            stride = raw[items // TILE]
            require(stride in STRIDES, "Invalid numeric predictor")
            k = first + items
            v = raw[k] | raw[k + count] << 8 | raw[k + 2 * count] << 16 | raw[k + 3 * count] << 24
            if stride:
                ref = hist[(items - stride) & 3] if items % TILE >= stride else 0
                v = ref + ((v >> 1) ^ -(v & 1))
            require(0 <= v <= SCALAR, "Invalid decimal")
            hist[items & 3] = v
            out += str(v).encode("ascii")
            items += 1
    require(items == count and len(out) + len(body) - at == source, "Incomplete numeric stream")
    out += body[at:]
    return tagged.inverse(out, size) if source < size else bytes(out)
