"""Lossless scalar streams for similar keys across many JSON shapes.

Recognizers operate on bytes. Optional column-local Unicode pages require
strict UTF-8. No parser, locale, normalization or external dictionary is needed.
"""

import codecs
import re
import struct
from collections import Counter

from .core import BLOCK, ACAError, require
from .structures import PAIR

MAX_GROUP = 64 * BLOCK
MAX_KEYS = 8192
MAX_FIELDS = 2_000_000
MAX_PREFIX = 512
HEAD = struct.Struct("<BBI")
RULE = struct.Struct("<BBH")
U32 = struct.Struct("<I")
WINDOW = 1 << 31
CONTROL = re.compile(rb"[\x01-\x1f]")


def limit(n):
    return min(2 * MAX_GROUP, n * 2 + 256 * (MAX_PREFIX + 8))


def _prefixes(data):
    # A quote at the start of a string means the closing quote can be shared too.
    for i, m in enumerate(PAIR.finditer(data)):
        if i >= MAX_FIELDS:
            return
        a = m.start()
        q = int(data[m.start(2)] == 34)
        v = m.start(2) + q
        if v - a <= MAX_PREFIX:
            yield a, v, m.end(), q, data[a:v]


def transform(data):
    if not 64 <= len(data) <= MAX_GROUP:
        return None
    freq = Counter()
    for *_, key in _prefixes(data):
        if len(freq) < MAX_KEYS or key in freq:
            freq[key] += 1
    rules = {}
    stems = {}
    header = bytearray()
    # Merge related names. Very short values often share a stem with a
    # longer name or a variant even when object key sets differ.
    for key, uses in freq.most_common(255):
        if uses < 3:
            break
        stem = key[1:5]
        col = stems.setdefault(stem, len(stems))
        q = int(key[-1] == 34)
        rules[key] = (len(rules) + 1, col)
        header += RULE.pack(col, q, len(key))
        header += key
    if not rules:
        return None
    streams = [bytearray() for _ in stems]
    spine = bytearray()
    fields = covered = end = 0
    for start, value, stop, quote, key in _prefixes(data):
        found = rules.get(key)
        if not found:
            continue
        marker, idx = found
        part = data[value : stop - quote]
        # A raw NUL is not in PAIR's value alphabet. Never use it as a delimiter
        # unless it is absent from the entire substituted value.
        if 0 in part:
            continue
        spine += data[end:start].replace(b"\0", b"\0\0")
        spine.extend((0, marker))
        streams[idx].extend(part)
        streams[idx].append(0)
        fields += 1
        covered += stop - start
        end = stop
    if not fields or covered * 20 < len(data):
        return None
    spine += data[end:].replace(b"\0", b"\0\0")
    out = bytearray(HEAD.pack(len(rules), len(stems), len(spine)))
    out += header
    out += spine
    for stream in streams:
        out += U32.pack(len(stream))
        out += stream
    if len(out) > limit(len(data)):
        return None
    return bytes(out), dict(
        fields=fields, keys=len(rules), streams=len(stems), covered_bytes=covered
    )


def _narrow(stream):
    """Use a one-byte residual within the last active 128-code-point page."""
    if stream.isascii() or CONTROL.search(stream):
        return None
    page = 0
    out = bytearray()
    decode = codecs.getincrementaldecoder("utf8")().decode
    try:
        for start in range(0, len(stream), 65536):
            end = start + 65536
            for c in decode(stream[start:end], final=end >= len(stream)):
                cp = ord(c)
                if cp < 128:
                    out.append(cp)
                    continue
                p = cp >> 7
                if p != page:
                    if p < 30:
                        out.append(p)
                    elif p < 256:
                        out.extend((30, p))
                    else:
                        out.extend((31, 1 + p // 255, 1 + p % 255))
                    page = p
                out.append(128 | (cp & 127))
            if len(out) >= len(stream):
                return None
    except UnicodeDecodeError:
        return None
    return out


def alternatives(body, stats):
    """The raw-column candidate stays in the race, including for valid UTF-8."""
    yield b"", body, stats
    count, cols, n = HEAD.unpack_from(body)
    pos = HEAD.size
    for _ in range(count):
        pos += RULE.size + RULE.unpack_from(body, pos)[2]
    pos += n
    start = 0
    out = bytearray()
    windows = 0
    for _ in range(cols):
        amount = U32.unpack_from(body, pos)[0]
        end = pos + 4 + amount
        if amount >= 256:
            compact = _narrow(body[pos + 4 : end])
            if compact:
                out += memoryview(body)[start:pos]
                out += U32.pack(WINDOW | len(compact))
                out += compact
                windows += 1
                start = end
        pos = end
    if windows:
        out += memoryview(body)[start:]
        yield (
            b"",
            bytes(out),
            dict(stats, window_columns=windows, narrowed_bytes=len(body) - len(out)),
        )


def _widen(data, a, b, page, out, cap):
    """Decode a single value. The current page is local to its column, across values."""
    while a < b:
        v = data[a]
        a += 1
        if 32 <= v < 128:
            require(len(out) < cap, "Excess scalar data")
            out.append(v)
            continue
        if v < 32:
            if v == 31:
                require(a + 2 < b, "Short wide page")
                p = (data[a] - 1) * 255 + data[a + 1] - 1
                require(p >= 256, "Invalid wide page")
                a += 2
            elif v == 30:
                require(a + 1 < b and data[a] >= 30, "Invalid short page")
                p = data[a]
                a += 1
            else:
                p = v
            require(
                a < b and data[a] >= 128 and p != page and p <= 0x21FF and not 0x1B0 <= p < 0x1C0,
                "Invalid scalar page",
            )
            page = p
            v = data[a]
            a += 1
        require(page > 0, "Missing scalar page")
        char = chr((page << 7) + (v & 127)).encode("utf8")
        require(len(char) <= cap - len(out), "Excess scalar data")
        out += char
    return page


def inverse(data, size, kernels=None):
    require(
        0 < size <= MAX_GROUP and HEAD.size <= len(data) <= limit(size), "Invalid key stream size"
    )
    if hasattr(kernels, "unkeys"):
        try:
            return kernels.unkeys(data, size)
        except ValueError as exc:
            raise ACAError("Invalid key streams") from exc
    count, cols, n = HEAD.unpack_from(data)
    require(0 < cols <= count and 2 <= n <= 2 * size, "Invalid key header")
    pos = HEAD.size
    rules = []
    for _ in range(count):
        require(pos + RULE.size <= len(data), "Missing key rule")
        col, q, length = RULE.unpack_from(data, pos)
        pos += RULE.size
        require(
            col < cols and q <= 1 and 0 < length <= MAX_PREFIX and length <= len(data) - pos,
            "Bad key rule",
        )
        rules.append((col, data[pos : pos + length], b'"' if q else b""))
        pos += length
    require(n <= len(data) - pos, "Short key skeleton")
    cur = pos
    end = pos = pos + n
    streams = []
    pages = []
    for _ in range(cols):
        require(pos + 4 <= len(data), "Missing stream length")
        amount = U32.unpack_from(data, pos)[0]
        pages.append(0 if amount & WINDOW else None)
        amount &= WINDOW - 1
        pos += 4
        require(0 < amount <= len(data) - pos, "Bad stream size")
        streams.append([pos, pos + amount])
        pos += amount
    require(pos == len(data), "Trailing key stream bytes")
    out = bytearray()
    used = bytearray(count)
    fields = 0
    while cur < end:
        mark = data.find(b"\0", cur, end)
        if mark < 0:
            mark = end
        require(mark - cur <= size - len(out), "Too many key literals")
        out += data[cur:mark]
        if mark == end:
            break
        require(mark + 1 < end and len(out) < size, "Short key marker")
        tag = data[mark + 1]
        cur = mark + 2
        if not tag:
            out.append(0)
            continue
        fields += 1
        require(tag <= count and fields <= MAX_FIELDS, "Invalid key marker")
        used[tag - 1] = 1
        col, pre, tail = rules[tag - 1]
        a, b = streams[col]
        stop = data.find(b"\0", a, b)
        cap = size - len(tail)
        require(stop >= 0 and len(pre) <= cap - len(out), "Invalid scalar value")
        out += pre
        if pages[col] is None:
            require(stop - a <= cap - len(out), "Excess scalar data")
            out += data[a:stop]
        else:
            pages[col] = _widen(data, a, stop, pages[col], out, cap)
        out += tail
        streams[col][0] = stop + 1
    require(all(used) and len(out) == size and all(a == b for a, b in streams), "Unused key data")
    return bytes(out)
