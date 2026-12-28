"""AC18 UTF-8 scalar codes. Preserve the exact original bytes, including whitespace."""

import struct
from collections import Counter

from .core import BLOCK, ACAError, require

HEAD = struct.Struct("<HI")
MAX_GROUP = 64 * BLOCK
MAX_CHARS = 65535
SINGLE = 240
DOUBLE = SINGLE + (255 - SINGLE) * 256


def safe_cut(data, end):
    """Back up by at most three bytes if the last UTF-8 scalar needs more bytes.

    A cut only affects compression. Ill-formed input remains byte-exact and
    the strict transform below can still decline an entire group.
    """
    if not end or data[end - 1] < 128:
        return end
    pos = end - 1
    while pos and end - pos < 4 and data[pos] & 192 == 128:
        pos -= 1
    lead = data[pos]
    width = 2 if 194 <= lead < 224 else 3 if 224 <= lead < 240 else 4 if 240 <= lead <= 244 else 1
    return pos if end - pos < width else end


def aligned(blocks):
    """Keep file blocks independent even when a code point crosses the 1 MiB read."""
    tail = b""
    ordinal = 0
    for _, part in blocks:
        buf = tail + part
        while len(buf) >= BLOCK:
            end = safe_cut(buf, BLOCK)
            yield ordinal, buf[:end]
            ordinal += 1
            buf = buf[end:]
        tail = buf
    if tail:
        yield ordinal, tail


def aligned_stops(data, stops):
    """Do not orphan part of a character when a duplicate chunk is elided."""
    previous = 0
    for stop in stops:
        end = safe_cut(data, stop) if stop < len(data) else stop
        if end > previous:
            yield end
            previous = end


def probe(data):
    """Allow incomplete characters at the boundaries of sampled fragments."""
    s = data[: 1 << 16]
    if len(s) < 4096 or b"\x00" in s or s.isascii():
        return False
    t = s.decode("utf-8", "ignore")
    return len(t) * 100 <= 91 * len(s) and len(t.encode("utf-8")) >= len(s) - 32


def _codes(text):
    counts = Counter()
    for i in range(0, len(text), 65536):
        counts.update(text[i : i + 65536])
        if len(counts) > MAX_CHARS:
            return None
    # A short scalar must always fit in a code no longer than its UTF-8 bytes.
    # This guarantees that the native reader can expand in a single output buffer.
    rank = sorted(counts, key=lambda c: (-counts[c], c))
    remaining = rank
    order = []
    for cutoff, slots in ((128, SINGLE), (2048, DOUBLE - SINGLE)):
        free = slots - sum(ord(c) < cutoff for c in remaining)
        rest = []
        for c in remaining:
            if ord(c) < cutoff:
                order.append(c)
            elif free > 0:
                order.append(c)
                free -= 1
            else:
                rest.append(c)
        remaining = rest
    order.extend(remaining)
    return order


def code(i):
    if i < SINGLE:
        return bytes([i])
    if i < DOUBLE:
        return bytes([SINGLE + (i - SINGLE) // 256, (i - SINGLE) & 255])
    return b"\xff" + (i - DOUBLE).to_bytes(2, "little")


def _transform(data):
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    chars = _codes(text)
    if not chars:
        return None
    table = "".join(chars).encode("utf-8")
    mapping = {ord(c): code(i).decode("latin-1") for i, c in enumerate(chars)}
    result = HEAD.pack(len(chars), len(table)) + table + text.translate(mapping).encode("latin-1")
    return result if len(result) < len(data) else None


def transform(data, kernels=None, *, allow_short=False):
    if not (8192 if allow_short else 65536) <= len(data) <= MAX_GROUP or not probe(data):
        return None
    if len(data) < 65536 and not hasattr(kernels, "remap_ranks"):
        return _transform(data)
    return getattr(kernels, "encode_utf8", _transform)(data)


def inverse(data, size):
    require(HEAD.size < len(data) < size <= MAX_GROUP, "Invalid UTF-8 token group")
    count, length = HEAD.unpack_from(data)
    pos = HEAD.size + length
    require(0 < count <= length <= 4 * count and pos < len(data), "Invalid UTF-8 alphabet")
    try:
        text = data[HEAD.size : pos].decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ACAError("Invalid UTF-8 scalar") from exc
    require(len(text) == count, "UTF-8 alphabet length mismatch")
    table = [c.encode("utf-8") for c in text]
    require(
        all(len(c) >= 1 + (i >= SINGLE) + (i >= DOUBLE) for i, c in enumerate(table)),
        "UTF-8 code wider than scalar",
    )
    out = bytearray()
    while pos < len(data):
        v = data[pos]
        pos += 1
        if v == 255:
            require(pos + 2 <= len(data), "Short UTF-8 triple")
            v = DOUBLE + data[pos] + 256 * data[pos + 1]
            pos += 2
        elif v >= SINGLE:
            require(pos < len(data), "Short UTF-8 pair")
            v = SINGLE + (v - SINGLE) * 256 + data[pos]
            pos += 1
        require(v < count and len(out) + len(table[v]) <= size, "Bad UTF-8 reference")
        out += table[v]
    require(len(out) == size, "Short UTF-8 output")
    return bytes(out)


def propose(data, goal, kernels, *, allow_phrases=True):
    """Return the smallest complete candidate without timing the inverse."""
    from .ranked import trials

    return next(trials(data, "utf8", goal, kernels, allow_phrases=allow_phrases), None)
