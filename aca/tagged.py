"""Move repeated short text fields into parallel streams before word coding."""

import re
import struct
from collections import Counter

from .core import BLOCK, require

MAX_META = 8 * BLOCK
MAX_GROUP = 128 * BLOCK
MAX_CLASSES = 60
MAX_PATTERN = 4096
MIN_GROUP = 256 * 1024
HEAD = struct.Struct("<BB")
ITEM = struct.Struct("<HHI")
LENGTH = struct.Struct("<I")
TAG = re.compile(
    rb"<([A-Za-z_][0-9A-Za-z_:.-]{0,63})(?:[ \t][^>\n]{0,255})?>([^<\x00]{1,1024}+)</\1>"
)


def _fields(data):
    for m in TAG.finditer(data):
        a = m.start()
        prev = data.rfind(b"\n", max(0, a - 33), a)
        if prev >= 0 and not data[prev + 1 : a].strip(b" \t"):
            a = prev + 1
        yield a, m.start(2), m.end(2), m.end()


def transform(data):
    """Only select short, recurring scalar elements. Long free text stays together."""
    if not MIN_GROUP <= len(data) <= MAX_GROUP or data.count(b"</") < 16:
        return None
    marker = next((b for b in (b"\r", b"\x1e", b"\x1f", b"\x00") if b not in data), None)
    if marker is None:
        return None
    freq = Counter()
    costs = Counter()
    for start, a, b, end in _fields(data):
        key = data[start:a], data[b:end]
        if len(freq) >= MAX_PATTERN and key not in freq:
            continue
        freq[key] += 1
        costs[key] += b - a + 1
    n = HEAD.size
    tags = {}
    for pair, count in freq.most_common():
        if len(tags) == MAX_CLASSES or count < 8:
            break
        amount = ITEM.size + len(pair[0]) + len(pair[1]) + costs[pair]
        if amount > len(data) // 12 or amount + n > min(MAX_META, len(data) // 5):
            continue
        tags[pair] = len(tags)
        n += amount
    if not tags:
        return None
    columns = [bytearray() for _ in tags]
    spine = bytearray()
    last = fields = covered = 0
    for start, a, b, end in _fields(data):
        i = tags.get((data[start:a], data[b:end]))
        if i is None:
            continue
        columns[i] += data[a:b]
        columns[i] += marker
        spine += data[last:start]
        spine.extend((marker[0], 35 + i))
        last = end
        fields += 1
        covered += end - start
    if covered * 100 < len(data) * 2 or n + len(spine) + len(data) - last >= len(data):
        return None
    meta = bytearray(HEAD.pack(marker[0], len(tags)))
    for (prefix, tail), buf in zip(tags, columns, strict=True):
        meta += ITEM.pack(len(prefix), len(tail), len(buf))
        meta += prefix
        meta += tail
        meta += buf
    require(n == len(meta), "Inconsistent text field length")
    return b"".join((meta, spine, memoryview(data)[last:])), dict(
        fields=fields, keys=len(tags), covered_bytes=covered, metadata_bytes=n
    )


def inverse(data, size):
    require(HEAD.size <= len(data) < size <= MAX_GROUP, "Bad tagged group size")
    mark, count = HEAD.unpack_from(data)
    require(1 <= count <= MAX_CLASSES, "Invalid text stream count")
    marker = bytes([mark])
    pos = HEAD.size
    slots = []
    for _ in range(count):
        require(pos + ITEM.size <= len(data), "Short text field")
        a, b, n = ITEM.unpack_from(data, pos)
        pos += ITEM.size
        require(
            0 < a <= 360 and 0 < b <= 68 and n > 0 and pos + a + b + n <= min(len(data), MAX_META),
            "Invalid text field lengths",
        )
        slots.append(
            [data[pos : pos + a], data[pos + a : pos + a + b], pos + a + b, pos + a + b + n]
        )
        pos += a + b + n
    out = bytearray()
    while pos < len(data):
        at = data.find(marker, pos)
        if at < 0:
            at = len(data)
        require(at - pos <= size - len(out), "Excess text literals")
        out += data[pos:at]
        if at == len(data):
            break
        require(at + 1 < len(data), "Short text reference")
        idx = data[at + 1] - 35
        require(0 <= idx < count, "Invalid text reference")
        prefix, tail, i, stop = slots[idx]
        j = data.find(marker, i, stop)
        require(j >= i and len(prefix) + j - i + len(tail) <= size - len(out), "Invalid text value")
        out += prefix
        out += data[i:j]
        out += tail
        slots[idx][2] = j + 1
        pos = at + 2
    require(len(out) == size and all(s[2] == s[3] for s in slots), "Unconsumed text data")
    return bytes(out)
