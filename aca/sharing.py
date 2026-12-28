"""Bounded cross-file matching and one-hop structure stream reuse for ACA5."""

from __future__ import annotations

import re
from collections import Counter, OrderedDict
from compression import zstd
from dataclasses import dataclass
from zlib import crc32

from .core import BLOCK, require
from .structures import JSON, SQLITE, U32, reverse_structure

CROSS, SHARED = 9, 10
CROSS_CODECS = (CROSS, SHARED)
MIN_BYTES = 128
KEYS = re.compile(rb'"([^"\\\x00-\x1f]{1,96})"\s{0,32}:')
TOKENS = re.compile(rb"[A-Za-z_./-]{5,32}")


def signature(data):
    """Sample up to 24 KiB. Keys and content sketches never leave the encoder."""
    keys, words, chunks = Counter(), Counter(), set()
    for start in sorted({0, max(0, len(data) // 2 - 4096), max(0, len(data) - 8192)}):
        part = data[start : start + 8192]
        keys.update(KEYS.findall(part))
        words.update(TOKENS.findall(part))
        chunks.update(crc32(part[i : i + 32]) for i in range(0, len(part) - 31, 128))
    return (
        len(data),
        frozenset(k for k, _ in keys.most_common(32)),
        frozenset(k for k, _ in words.most_common(48)),
        frozenset(chunks),
    )


def similarity(a, b):
    score = min(a[0], b[0]) / max(a[0], b[0])
    for weight, x, y in zip((6, 2, 5), a[1:], b[1:], strict=True):
        if x and y:
            score += weight * len(x & y) / max(len(x), len(y))
    return score


class Index:
    """Only the positions and fingerprints of independent literals are indexed."""

    def __init__(self):
        self.rows = OrderedDict()

    def add(self, pos, group, owner, sketch):
        if sketch is None:
            return
        self.rows[pos] = (group, owner, sketch)
        if len(self.rows) > 128:
            self.rows.popitem(last=False)

    def find(self, group, owner, sketch):
        if sketch is None:
            return None
        choices = (
            (similarity(sketch, other), pos)
            for pos, (g, origin, other) in self.rows.items()
            if group == g and owner != origin
        )
        return max(choices, default=(0, None))[1]

    def local(self, group, owner):
        return any(
            group == g and owner != origin and owner[1] == origin[1]
            for g, origin, _ in self.rows.values()
        )


def frame(data, size, base=None):
    """Return one bounded Zstd frame with an optional raw prefix."""
    opts = {zstd.DecompressionParameter.window_log_max: 23 if base is not None else 22}
    prefix = zstd.ZstdDict(base, is_raw=True).as_prefix if base is not None else None
    dec = zstd.ZstdDecompressor(zstd_dict=prefix, options=opts)
    result = dec.decompress(data, size + 1)
    require(len(result) <= size and dec.eof and not dec.unused_data, "Invalid shared frame")
    return result


def unpack_structure(payload, size):
    n = payload[0]
    require(n in (2, 3) and n + 1 < len(payload), "Bad structure parent")
    return payload[1 : 1 + n], frame(payload[1 + n :], 3 * size + 8192)


def _parts(code, body):
    if not ((len(code) == 2 and code[0] == JSON) or (len(code) == 3 and code[0] == SQLITE)):
        return []
    count = code[-1]
    if not count:
        return []
    pos = 4 * (count + 1)
    require(count <= 128 and pos <= len(body), "Invalid shared column count")
    result = []
    for i in range(count + 1):
        n = U32.unpack_from(body, i * 4)[0]
        require(0 < n <= len(body) - pos, "Invalid shared stream length")
        result.append(memoryview(body)[pos : pos + n])
        pos += n
    require(pos == len(body), "Excess shared column data")
    return result


def _strip(code, body, parent):
    """Elide byte-identical streams, even if the column order has changed."""
    basecode, base = parent
    pieces = _parts(code, body)
    if not pieces or code[0] != basecode[0]:
        return b"", body, 0
    slots = {s: i for i, s in enumerate(_parts(basecode, base)) if len(s) >= 16}
    changes = bytearray()
    rest = [body[: 4 * len(pieces)]]
    omitted = 0
    for i, s in enumerate(pieces):
        slot = slots.pop(s, None)
        if slot is None:
            rest.append(s)
        else:
            omitted += len(s)
            changes.extend((i, slot))
    if not changes:
        return b"", body, 0
    return bytes(changes), b"".join(rest), omitted


def _fill(code, body, parent, links, limit):
    if not links:
        return body
    basecode, base = parent
    require(
        code[0] == basecode[0] and code[0] in (JSON, SQLITE) and 1 <= code[-1] <= 128,
        "Invalid shared stream type",
    )
    parts = _parts(basecode, base)
    count = code[-1] + 1
    pos = 4 * count
    require(pos <= len(body), "Missing shared stream lengths")
    slots = dict(zip(links[::2], links[1::2], strict=True))
    require(
        len(slots) == len(links) // 2 == len(set(slots.values()))
        and max(slots) < count
        and max(slots.values()) < len(parts),
        "Invalid shared stream reference",
    )
    out = bytearray(body[:pos])
    for i in range(count):
        n = U32.unpack_from(body, 4 * i)[0]
        require(0 < n <= limit - len(out), "Shared structure exceeds block bounds")
        if i in slots:
            s = parts[slots[i]]
            require(len(s) == n, "Wrong parent stream length")
            out.extend(s)
        else:
            require(pos + n <= len(body), "Truncated shared stream")
            out.extend(body[pos : pos + n])
            pos += n
    require(pos == len(body), "Trailing shared stream bytes")
    return bytes(out)


@dataclass(slots=True)
class Parent:
    data: bytes
    structure: tuple[bytes, bytes] | None = None


def _compress(data, base, level):
    return zstd.compress(data, level=level, zstd_dict=zstd.ZstdDict(base, is_raw=True).as_prefix)


def try_share(data, literal, level, parent, structured):
    """A sharing decision never increases payload size. All links are inline."""
    codec, payload = literal
    best = literal
    saved_stream_bytes = 0
    if parent is not None:
        raw = _compress(data, parent.data, level)
        if len(raw) < len(payload):
            best = (CROSS, raw)
        if structured and parent.structure is not None:
            code, body = unpack_structure(payload, len(data))
            if code[0] == parent.structure[0][0]:
                links, rest, omitted = _strip(code, body, parent.structure)
                packed = (
                    bytes([len(code)])
                    + code
                    + bytes([len(links) // 2])
                    + links
                    + _compress(rest, parent.structure[1], level)
                )
                if len(packed) < len(best[1]):
                    best = (SHARED, packed)
                    saved_stream_bytes = omitted
    return (*best, len(payload) - len(best[1]), saved_stream_bytes)


def restore_shared(codec, payload, size, parent, kernels):
    require(parent is not None, "Missing cross-file parent")
    if codec == CROSS:
        require(
            isinstance(parent, bytes) and MIN_BYTES <= len(parent) <= BLOCK, "Bad prefix parent"
        )
        result = frame(payload, size, parent)
        require(len(result) == size, "Wrong prefix output length")
        return result
    n = payload[0]
    require(
        isinstance(parent, tuple) and n in (2, 3) and len(payload) > n + 2, "Bad shared structure"
    )
    code = payload[1 : n + 1]
    require(code[0] == parent[0][0], "Mismatched shared structure")
    count = payload[n + 1]
    pos = n + 2 + 2 * count
    require(count <= 129 and pos < len(payload), "Invalid stream map")
    limit = 3 * size + 8192
    rest = frame(payload[pos:], limit, parent[1])
    body = _fill(code, rest, parent, payload[n + 2 : pos], limit)
    return reverse_structure(body, code, size, kernels)
