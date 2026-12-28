"""AC25 record layouts. The inverse uses no GLB parser or floating-point math.

A flat directory describes disjoint byte ranges, followed by each transformed
array in directory order and the untouched bytes in original order. Only
second-pass arrays may refer to an independent first-pass index stream.
"""

from __future__ import annotations

import struct
from array import array

from .core import BLOCK, ACAError, require

MAX_GROUP = 64 * BLOCK
MAX_SPANS = 8192
MAX_ROWS = BLOCK
MAX_ID_COUNT = 12 * MAX_ROWS
MAX_STRIDE = 252
MAX_LANES = 64
SPAN = struct.Struct("<IIIII4B")
U32 = struct.Struct("<I")
PLAIN, SPLIT, XOR, DELTA, TREND, STEP3, RANK, ADJACENT = range(8)
RANKED = (RANK, ADJACENT)
ORDER, NEAR, PARALLEL, FOLDED, ALIGNED = range(8, 13)
METHODS = (
    PLAIN,
    SPLIT,
    XOR,
    DELTA,
    TREND,
    STEP3,
    RANK,
    ADJACENT,
    ORDER,
    NEAR,
    PARALLEL,
    FOLDED,
    ALIGNED,
)
WIDTHS = (1, 2, 4)
WORD = {w: struct.Struct(fmt) for w, fmt in ((1, "<B"), (2, "<H"), (4, "<I"))}


def limit(size):
    return size + U32.size + SPAN.size * min(MAX_SPANS, size)


def id_width(count):
    return 1 if count <= 256 else 2 if count <= 65536 else 4


def _valid_length(length, rows, w, k, mode):
    if mode in RANKED:
        length -= int(mode == ADJACENT)
        return k == 1 and rows <= length <= rows * (1 + w) and (length - rows) % w == 0
    return length == rows * w * k and mode in METHODS


def _directory(src, size):
    count = U32.unpack_from(src)[0]
    pos = U32.size + SPAN.size * count
    require(1 <= count <= MAX_SPANS and pos <= len(src), "Invalid geometry directory")
    last = assigned = 0
    entries = []
    for i in range(count):
        off, n, u, ref, aux, w, k, mode, ids = SPAN.unpack_from(src, U32.size + i * SPAN.size)
        end = off + n * w * k
        require(
            last <= off < end <= size
            and w in WIDTHS
            and 1 <= k <= MAX_LANES
            and w * k <= MAX_STRIDE
            and 1 <= n <= MAX_ID_COUNT
            and mode in METHODS,
            "Invalid geometry span",
        )
        if u:
            require(
                1 <= u < n
                and u <= MAX_ROWS
                and not ref
                and ids <= ADJACENT
                and _valid_length(aux, n, id_width(u), 1, ids)
                and mode not in RANKED,
                "Invalid geometry dictionary",
            )
            length = aux + u * w * k
        else:
            require(not ids and (mode in RANKED or not aux), "Unexpected geometry substream")
            length = aux if mode in RANKED else end - off
            require(_valid_length(length, n, w, k, mode), "Invalid index stream length")
        if mode >= ORDER:
            require(
                w == 4
                and 1 <= k <= 4
                and (u or 0 < ref <= count)
                and (u or n <= MAX_ROWS)
                and (not u or (n % 3 == 0 and n <= 12 * u)),
                "Invalid geometry traversal",
            )
        else:
            require(not ref, "Unexpected geometry reference")
        require(length <= end - off and pos + length <= len(src), "Geometry stream out of bounds")
        entries.append((off, end, n, u, ref, aux, w, k, mode, ids, pos))
        pos += length
        assigned += end - off
        last = end
    require(pos + size - assigned == len(src), "Incorrect geometry payload size")
    for _, _, n, _, ref, *_ in entries:
        if ref:
            # The other span can occur anywhere in the directory. It cannot
            # depend on this span, use a dictionary or reference another span.
            _, _, m, d, other, _, _, lanes, codec, _, _ = entries[ref - 1]
            require(
                not d
                and not other
                and lanes == 1
                and codec <= ADJACENT
                and m % 3 == 0
                and m <= 12 * n,
                "Invalid geometry index reference",
            )
    return entries, pos


def _word(src, pos, n, w):
    return sum(src[pos + j * n] << (8 * j) for j in range(w))


def _unrank(src, n, w):
    """The next unused number, sixteen recent IDs and two short differences."""
    dst = bytearray(n * w)
    read = WORD[w].unpack_from
    put = WORD[w].pack_into
    front = last = at = 0
    mask = (1 << (8 * w)) - 1
    count = (len(src) - n) // w
    for i in range(n):
        tag = src[i]
        if not tag:
            value = front
        elif tag <= 16:
            require(tag <= i, "Missing recent geometry index")
            value = read(dst, (i - tag) * w)[0]
        elif tag < 255:
            q = tag - 17
            anchor = front if q & 1 else last
            value = (anchor + ((q >> 2) ^ -((q >> 1) & 1))) & mask
        else:
            require(at < count, "Missing geometry index")
            value = _word(src, n + at, count, w)
            at += 1
        put(dst, i * w, value)
        last = value
        front = (max(front, value + 1)) & mask
    require(at == count, "Trailing geometry indices")
    return bytes(dst)


def _slots(n, bits):
    return 1 << min(bits, max(5, (2 * n - 1).bit_length()))


def _adjacent(src, n, w):
    """Look up recent IDs and up to eight endpoints from preceding triangles."""
    flag = src[0]
    require(flag <= 1, "Invalid geometry neighbor selector")
    depth = 32 if flag else 16
    out = bytearray(n * w)
    read, write = WORD[w].unpack_from, WORD[w].pack_into
    count = (len(src) - 1 - n) // w
    mask = (1 << (8 * w)) - 1
    buckets = {}
    slot_mask = _slots(n, 15) - 1
    front = prev = last = at = 0

    def key(x):
        return (x ^ (x >> 16)) & slot_mask

    def join(a, b):
        i, j = key(a), key(b)
        first = buckets.get(i, ())
        if b not in first:
            buckets[i] = (b, *first[:7])
            buckets[j] = (a, *buckets.get(j, ())[:7])

    for i in range(n):
        tag = src[i + 1]
        if not tag:
            x = front
        elif tag <= depth:
            require(tag <= i, "Missing geometry neighbor")
            x = read(out, (i - tag) * w)[0]
        elif tag <= depth + 16:
            index = tag - depth - 1
            row = buckets.get(key(prev if index < 8 else last), ())
            require((index & 7) < len(row), "Missing geometry edge")
            x = row[index & 7]
        else:
            anchor = prev
            if tag == 255:
                require(at < count, "Missing geometry delta")
                z = _word(src, n + 1 + at, count, w)
                at += 1
            else:
                z = tag - depth - 17
                if flag:
                    if z & 1:
                        anchor = read(out, (i - 3) * w)[0] if i >= 3 else 0
                    z >>= 1
            x = (anchor + ((z >> 1) ^ -(z & 1))) & mask
        write(out, i * w, x)
        if i % 3 == 2:
            join(prev, x)
            join(last, prev)
            join(x, last)
        last, prev = prev, x
        if x >= front:
            front = (x + 1) & mask
    require(at == count, "Trailing geometry deltas")
    return bytes(out)


def _unplane(src, n, w, k, mode):
    if mode == ADJACENT:
        return _adjacent(src, n, w)
    if mode == PLAIN:
        return bytes(src)
    if mode == RANK:
        return _unrank(src, n, w)
    if mode == SPLIT:
        out = bytearray(len(src))
        stride = w * k
        for i in range(stride):
            out[i::stride] = src[i * n : (i + 1) * n]
        return bytes(out)
    mask = (1 << (8 * w)) - 1
    dst = bytearray(len(src))
    step = w * k
    read = WORD[w].unpack_from
    put = WORD[w].pack_into
    for j in range(k):
        a = b = 0
        for i in range(n):
            code = _word(src, j * w * n + i, n, w)
            at = i * step + j * w
            if mode == XOR:
                x = code ^ a
            else:
                guess = a
                if mode == TREND:
                    guess = 2 * a - b
                if mode == STEP3:
                    guess = read(dst, at - 3 * step)[0] if i >= 3 else 0
                x = (guess + ((code >> 1) ^ -(code & 1))) & mask
            put(dst, at, x)
            a, b = x, a
    return bytes(dst)


def _edge(a, b):
    if a > b:
        a, b = b, a
    key = (a << 20) | b
    # Each cache slot holds the exact two endpoints and the opposite ID.
    # Compare endpoints on every lookup, including after a collision.
    slot = ((a * 2654435761) ^ (b * 2246822519)) & 65535
    return key, slot


def _visit(indices, iw, n, mode):
    read = WORD[iw].unpack_from
    fresh = bytearray(n)
    slots = _slots(n, 16)
    edges = array("Q", [0]) * slots if mode >= PARALLEL else None
    last = n
    for t in range(0, len(indices), 3 * iw):
        a, b, c = (read(indices, t + i * iw)[0] for i in range(3))
        require(max(a, b, c) < n, "Geometry index out of range")
        cycle = ((a, b, c), (b, c, a), (c, a, b))
        for x, y, z in cycle:
            if fresh[x]:
                continue
            near = last if mode == ORDER else z if fresh[z] else y if fresh[y] else last
            u, v, r = near, n, n
            if edges is not None and fresh[y] and fresh[z]:
                key, slot = _edge(y, z)
                old = edges[slot & (slots - 1)]
                if old and (old >> 20) - 1 == key:
                    u, v, r = y, z, old & 0xFFFFF
            yield x, u, v, r
            fresh[x] = 1
            last = x
        if edges is not None:
            for x, y, z in cycle:
                key, slot = _edge(x, y)
                edges[slot & (slots - 1)] = ((key + 1) << 20) | z
    for i, flag in enumerate(fresh):
        if not flag:
            yield i, last, n, n
            last = i


def _fold(x):
    return x ^ 0x7FFFFFFF if x & 0x80000000 else x


def _predict32(a, b, c):
    # Exact a+b-c in a shared fixed-point representation, with a deterministic
    # fallback for exceptional exponents. Return the first value on overflow.
    coeffs = []
    high = low = 0
    for x in (a, b, c ^ 0x80000000):
        e = (x >> 23) & 255
        v = (x & 0x7FFFFF) | (0x800000 if e else 0)
        e = e or 1
        if v:
            high = max(high, e)
            if not low or e < low:
                low = e
        coeffs.append((e, -v if x >> 31 else v))
    if high == 255 or high - low > 31:
        return a
    value = sum(v << (31 + e - high) for e, v in coeffs if v)
    if not value:
        return 0
    sign = 0x80000000 if value < 0 else 0
    mag = abs(value)
    exponent = max(1, high - 31 + mag.bit_length() - 24)
    if exponent > 254:
        return a
    shift = exponent + 31 - high
    if shift > 0:
        q, r = divmod(mag, 1 << shift)
        half = 1 << (shift - 1)
        q += r > half or (r == half and bool(q & 1))
    else:
        q = mag << -shift
    out = ((exponent - 1) << 23) + q
    return a if out >= 0x7F800000 else sign | out


def _vertices(src, n, k, mode, indices, iw):
    out = bytearray(n * k * 4)
    fold = mode >= FOLDED
    for i, (x, a, b, c) in enumerate(_visit(indices, iw, n, mode)):
        for j in range(k):
            guess = 0
            if a < n:
                guess = U32.unpack_from(out, (a * k + j) * 4)[0]
                if fold:
                    guess = _fold(guess)
                if b < n:
                    s = U32.unpack_from(out, (b * k + j) * 4)[0]
                    z = U32.unpack_from(out, (c * k + j) * 4)[0]
                    if mode == ALIGNED:
                        guess = _fold(_predict32(_fold(guess), s, z))
                    else:
                        guess += (_fold(s) - _fold(z)) if fold else s - z
            code = _word(src, j * n * 4 + i, n, 4)
            value = (guess + ((code >> 1) ^ -(code & 1))) & 0xFFFFFFFF
            U32.pack_into(out, (x * k + j) * 4, _fold(value) if fold else value)
    return bytes(out)


def _restore(data, n, w, k, mode, indices, iw, kernels):
    if hasattr(kernels, "unmesh"):
        try:
            return kernels.unmesh(bytes(data), n, w, k, mode, indices, iw)
        except ValueError as exc:
            raise ACAError("Invalid native geometry stream") from exc
    if mode >= ORDER:
        return _vertices(data, n, k, mode, indices, iw)
    return _unplane(data, n, w, k, mode)


def _scatter(items, stride, indices, iw, kernels):
    if hasattr(kernels, "mesh_expand"):
        try:
            return kernels.mesh_expand(items, stride, indices, iw)
        except ValueError as exc:
            raise ACAError("Invalid native geometry dictionary") from exc
    result = bytearray(len(indices) // iw * stride)
    for i, (idx,) in enumerate(WORD[iw].iter_unpack(indices)):
        at = idx * stride
        require(at + stride <= len(items), "Invalid geometry dictionary index")
        result[i * stride : (i + 1) * stride] = items[at : at + stride]
    return bytes(result)


def inverse(data, size, kernels=None):
    require(1 <= size <= MAX_GROUP and 4 <= len(data) <= limit(size), "Bad geometry group size")
    if hasattr(kernels, "mesh_group"):
        try:
            return kernels.mesh_group(bytes(data), size)
        except ValueError as exc:
            raise ACAError("Invalid geometry group") from exc
    view = memoryview(data)
    spans, tail = _directory(view, size)
    restored = [None] * len(spans)
    for linked in (False, True):
        for i, (_, _, n, u, ref, aux, w, k, mode, ids, pos) in enumerate(spans):
            if bool(ref) != linked:
                continue
            indices = b""
            iw = 0
            if ref:
                indices = restored[ref - 1]
                iw = spans[ref - 1][6]
            if u:
                iw = id_width(u)
                indices = _restore(view[pos : pos + aux], n, iw, 1, ids, b"", 0, kernels)
                pos += aux
            length = aux if mode in RANKED else (u or n) * w * k
            points = _restore(
                view[pos : pos + length],
                u or n,
                w,
                k,
                mode,
                indices if mode >= ORDER else b"",
                iw if mode >= ORDER else 0,
                kernels,
            )
            restored[i] = _scatter(points, w * k, indices, iw, kernels) if u else points
    out = []
    last = 0
    for (off, end, *_), piece in zip(spans, restored, strict=True):
        require(len(piece) == end - off, "Incorrect geometry span size")
        out.extend((view[tail : tail + off - last], piece))
        tail += off - last
        last = end
    out.append(view[tail:])
    return b"".join(out)
