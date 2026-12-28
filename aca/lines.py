"""Fixed-width line classes inside a bounded AC11 signal tile."""

import struct
from collections import Counter
from compression import zstd

from .core import require

PARAMS = struct.Struct("<BBH")
HEADER = 3 * PARAMS.size
MAX_WIDTH = 255
MAX_TILES = 8
MAX_BYTES = 512 * 1024
PRINTABLE = bytes([9, 10, 13, *range(32, 127)])


def _transpose(body, width, unit, undo=False):
    if width == unit:
        return body
    rows = len(body) // width
    out = bytearray(len(body))
    for pos in range(0, width, unit):
        size = min(width - pos, unit)
        for k in range(size):
            a = pos * rows + k
            lane = slice(a, a + rows * size, size)
            table = slice(pos + k, None, width)
            if undo:
                out[table] = body[lane]
            else:
                out[lane] = body[table]
    return out


def _select(buf, width, cache):
    if width not in cache:
        if len(cache) >= MAX_TILES:
            return width
        sample = buf[: (384 * 1024 // width) * width]
        options = [width, *range(1, min(17, width))]
        cache[width] = min(
            options, key=lambda u: len(zstd.compress(_transpose(sample, width, u), level=19))
        )
    return cache[width]


def transform(data, cache):
    """Keep tail bytes and irregular lines in order. A 2-bit map replaces common LF bytes."""
    n = data.count(10)
    if not 128 <= n <= 65535 or len(data.translate(None, PRINTABLE)) * 32 > len(data):
        return None
    lines = data.split(b"\n")
    tail = lines.pop()
    freq = Counter(map(len, lines))
    slots = {}
    for width, count in freq.most_common(12):
        if 4 <= width <= MAX_WIDTH and count >= 32 and width * count * 18 >= len(data):
            slots[width] = len(slots) + 1
            if len(slots) == 3:
                break
    mapped = sum(freq[x] for x in slots)
    if sum(freq[x] * x for x in slots) * 2 < len(data) or mapped < HEADER + (n + 3) // 4:
        return None
    buffers = {w: bytearray() for w in slots}
    out = bytearray(HEADER + (n + 3) // 4)
    spare = mapped - len(out)
    literals = bytearray()
    for i, b in enumerate(lines):
        width = len(b)
        if width in slots:
            buffers[width] += b
            out[HEADER + (i >> 2)] |= slots[width] << (2 * (i & 3))
        else:
            literals += b
            literals.append(10)
    for width, buf in buffers.items():
        unit = _select(buf, width, cache)
        PARAMS.pack_into(out, (slots[width] - 1) * PARAMS.size, width, unit, freq[width])
        out += _transpose(buf, width, unit)
    out += literals
    out += tail
    out += bytes(spare)
    require(len(out) == len(data), "Invalid fixed-line tile expansion")
    if len(zstd.compress(out, level=6)) * 100 > 97 * len(zstd.compress(data, level=6)):
        return None
    return n, bytes(out)


def inverse(body, count):
    """Validate class sizes, reference counts, spare bits, padding and the literal tail."""
    n = len(body)
    header = HEADER + (count + 3) // 4
    require(128 <= count <= 65535 and header <= n <= MAX_BYTES, "Invalid line map")
    if count % 4:
        require(not body[header - 1] >> (2 * (count % 4)), "Excess line labels")
    runs = []
    pos = header
    mapped = 0
    for at in range(0, HEADER, PARAMS.size):
        w, u, c = PARAMS.unpack_from(body, at)
        if not w:
            require(not (u or c), "Incomplete line descriptor")
        else:
            require(4 <= w and 1 <= u <= w and c and c * w <= n - pos, "Invalid line class")
            mapped += c
        runs.append([w, _transpose(body[pos : pos + w * c], w, u, True) if w else b"", 0])
        pos += w * c
    end = n - (mapped - header)
    require(
        header <= mapped <= count and pos <= end and not any(body[end:]), "Invalid line padding"
    )
    out = bytearray()
    for i in range(count):
        slot = (body[HEADER + (i >> 2)] >> (2 * (i & 3))) & 3
        if slot:
            width, rows, index = runs[slot - 1]
            require(width and index + width <= len(rows), "Missing fixed-width line")
            out += rows[index : index + width]
            out.append(10)
            runs[slot - 1][2] += width
        else:
            k = body.find(b"\n", pos, end)
            require(k >= pos, "Missing irregular line")
            out += body[pos : k + 1]
            pos = k + 1
    require(
        all(len(rows) == cursor for _, rows, cursor in runs) and len(out) + end - pos == n,
        "Incomplete line tile",
    )
    out += body[pos:end]
    return bytes(out)
