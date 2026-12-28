"""AC22. Integer predictors for the exact bit patterns of 32 and 64 bit words."""

from __future__ import annotations

import struct
import sys
from array import array
from collections import Counter
from compression import zstd

from .codecs import shuffle, unshuffle
from .core import BLOCK, ACAError, require

MAX_GROUP = 64 * BLOCK
MAX_LAG = 4096
PARAMS = struct.Struct("<BBBBH")
U16 = struct.Struct("<H")
U32 = struct.Struct("<I")
MASK = 128
COLUMNS = 32
HEADS = 2
LINE = 10
BINARY = 15
MAX_CHANNELS = 16
STATES = struct.Struct("<4I")
SYMBOLS = 252
FREQUENCIES = struct.Struct("<252H")
TOTAL = 8192
LOWER = 65536
ACROSS = (0, 0, 0, 0, 0, 1, 2, 1, 2, 3, 0)
ALONG = (0, 0, 1, 2, 3, 1, 1, 2, 2, 1, 0)


def _header_size(params):
    require(len(params) >= PARAMS.size, "Invalid numeric header")
    width, flags, op, _, lag = PARAMS.unpack_from(params)
    start = PARAMS.size
    if flags >> 4 == BINARY:
        start += U16.size
        require(len(params) >= start, "Missing numeric binary grid")
        unit = U16.unpack_from(params, PARAMS.size)[0]
        require(2 <= unit <= (230 if width == 4 else 1993), "Invalid numeric binary grid")
    if (op & ~(MASK | COLUMNS)) == LINE:
        require(width in (4, 8) and 1 <= lag <= MAX_CHANNELS, "Invalid linear model size")
        return start + 2 * width * lag
    return start


def _info(params, size):
    require(len(params) == _header_size(params), "Invalid numeric header")
    width, flags, op, shift, lag = PARAMS.unpack_from(params)
    phase = (flags & 15) >> 1
    columns = bool(op & COLUMNS)
    op &= ~(MASK | COLUMNS)
    require(
        width in (4, 8)
        and phase < width
        and (flags >> 4 == BINARY or flags >> 4 <= (10 if width == 4 else 5))
        and shift < 8 * width
        and op < len(ACROSS)
        and 1 <= lag <= MAX_LAG
        and (op or lag == 1)
        and (not columns or 2 <= lag <= MAX_CHANNELS)
        and (op < 5 or op == LINE or lag > 1)
        and phase + width <= size <= MAX_GROUP,
        "Invalid numeric predictor",
    )
    count, tail = divmod(size - phase, width)
    return width, phase, count, tail


def _decode(data, expected, kernels=None):
    # Verify the common frame contract before choosing a native or portable decoder.
    window_log = max(10, (expected - 1).bit_length())
    require(len(data) >= 6 and data[:4] == b"\x28\xb5\x2f\xfd", "Missing numeric Zstd header")
    if not (data[4] & 32):
        # RFC 8878 section 3.1.1.1.2. An omitted descriptor uses the content size.
        base = 1 << (10 + (data[5] >> 3))
        require(
            base + (base >> 3) * (data[5] & 7) <= 1 << window_log, "Oversize numeric Zstd window"
        )
    try:
        info = zstd.get_frame_info(data)
        require(
            not info.dictionary_id and info.decompressed_size == expected,
            "Invalid numeric Zstd length",
        )
        if hasattr(kernels, "frame_decode"):
            try:
                result = kernels.frame_decode(1, bytes(data), expected, False, b"")
            except ValueError as exc:
                raise ACAError("Invalid native numeric frame") from exc
            if result is not None:
                require(len(result) == expected, "Invalid numeric size")
                return result
        dec = zstd.ZstdDecompressor(
            options={zstd.DecompressionParameter.window_log_max: window_log}
        )
        result = dec.decompress(data, expected + 1)
    except zstd.ZstdError as exc:
        raise ACAError("Invalid numeric Zstd stream") from exc
    require(
        dec.eof and not dec.unused_data and len(result) == expected, "Incomplete numeric Zstd frame"
    )
    return result


def _codes(data, width, n, table):
    require(
        len(table) == FREQUENCIES.size and 20 <= len(data) <= 20 + n * (width + 2),
        "Invalid numeric stream",
    )
    slots = []
    for i, f in enumerate(FREQUENCIES.unpack(table)):
        extra = max(0, (i >> 2) - 1)
        require(not f or extra + 3 <= 8 * width, "Numeric symbol too large")
        require(f + len(slots) <= TOTAL, "Excess numeric frequency")
        head = (i - (extra << 2)) << extra
        slots.extend((f, j, head, extra) for j in range(f))
    require(len(slots) == TOTAL, "Incomplete numeric frequencies")
    limit = int.from_bytes(data[:4], "little")
    p = 4 + (limit + 7) // 8
    require(
        limit <= width * 8 * n
        and p <= len(data) - 16
        and (len(data) - p) % 2 == 0
        and (not (limit & 7) or not (data[p - 1] >> (limit & 7))),
        "Invalid numeric low bits",
    )
    states = list(STATES.unpack_from(data, p))
    require(min(states) >= LOWER, "Invalid initial numeric states")
    cursor = p + 16
    pos = 4
    left = buf = used = 0
    result = array("I" if width == 4 else "Q")
    for i in range(n):
        lane = i & 3
        x = states[lane]
        f, slot, head, extra = slots[x & (TOTAL - 1)]
        x = (x >> 13) * f + slot
        if x < LOWER:
            if cursor + 2 > len(data):
                raise ACAError("Truncated numeric stream")
            x = (x << 16) | data[cursor] | (data[cursor + 1] << 8)
            cursor += 2
        states[lane] = x
        while left < extra:
            if pos == p:
                raise ACAError("Truncated numeric low bits")
            buf |= data[pos] << left
            pos += 1
            left += 8
        result.append(head | (buf & ((1 << extra) - 1)))
        buf >>= extra
        left -= extra
        used += extra
    require(
        cursor == len(data) and used == limit and states == [LOWER] * 4 and buf == 0,
        "Invalid numeric termination",
    )
    return result


def _head_values(data, width, heads):
    require(4 <= len(data) <= 4 + width * len(heads), "Invalid numeric suffix data")
    limit = U32.unpack_from(data)[0]
    require(
        len(data) == 4 + (limit + 7) // 8 and (not limit % 8 or not data[-1] >> (limit % 8)),
        "Invalid numeric suffix length",
    )
    result = array("I" if width == 4 else "Q")
    pos = 4
    used = left = buf = 0
    for symbol in heads:
        extra = max(0, (symbol >> 2) - 1)
        require(extra + 3 <= 8 * width and used + extra <= limit, "Invalid numeric symbol")
        while left < extra:
            buf |= data[pos] << left
            left += 8
            pos += 1
        result.append(((symbol - (extra << 2)) << extra) | (buf & ((1 << extra) - 1)))
        used += extra
        buf >>= extra
        left -= extra
    require(used == limit and not buf, "Unused numeric suffix bits")
    return result


def _exchange(x, width, scale):
    """Swap disjoint integer and decimal bit patterns using exact integer arithmetic."""
    if not x:
        return x
    places = scale - 1
    m, bias = (23, 127) if width == 4 else (52, 1023)
    sign = 1 << (width * 8 - 1)
    mask = 2 * sign - 1
    unit = 1 << m
    d = 5**places

    def bits(q):
        e = q.bit_length() - d.bit_length()
        if (q << max(-e, 0)) < (d << max(e, 0)):
            e -= 1
        mantissa = ((q << (m - e)) + d // 2) // d
        return ((bias + e - places - 1) << m) + mantissa

    q = (-x) & mask if x & sign else x
    if q < unit:
        return (x & sign) | bits(q)
    a = x & (sign - 1)
    shift = bias + m - (a >> m) - places
    if 0 < shift < 64:
        prod = ((a & (unit - 1)) | unit) * d
        q = (prod + (1 << (shift - 1))) >> shift
        if 0 < q < unit and bits(q) == a:
            return -q & mask if x & sign else q
    return x


def _binary(x, width, unit):
    """Swap integers and exact grid points without converting to a float."""
    if not x:
        return 0
    m = 23 if width == 4 else 52
    sign = 1 << (width * 8 - 1)
    mask = 2 * sign - 1
    q = (-x & mask) if x & sign else x
    if q < (2 << m):
        k = q.bit_length() - 1
        return (x & sign) | (((unit + k - 1) << m) + (q << (m - k)))
    a = x & (sign - 1)
    k = (a >> m) - unit
    if 0 <= k <= m:
        shift = m - k
        if not a & ((1 << shift) - 1):
            q = ((a & ((1 << m) - 1)) | (1 << m)) >> shift
            return -q & mask if x & sign else q
    return x


def _restore(a, params):
    width, flags, op, shift, lag = PARAMS.unpack_from(params)
    mask = (1 << (8 * width)) - 1
    op &= ~COLUMNS
    start = PARAMS.size + (U16.size if flags >> 4 == BINARY else 0)
    if op == 1:
        for i in range(lag, len(a)):
            a[i] ^= a[i - lag]
    elif op >= 2:
        for i, q in enumerate(a):
            a[i] = ((q >> 1) ^ -(q & 1)) & mask
        if op == LINE:
            model = struct.unpack_from("<" + ("II" if width == 4 else "QQ") * lag, params, start)
            for i, q in enumerate(a):
                row, channel = divmod(i, lag)
                a[i] = (q + model[channel * 2] + model[channel * 2 + 1] * row) & mask
        for step in (1,) * ACROSS[op] + (lag,) * ALONG[op]:
            for i in range(step, len(a)):
                a[i] = (a[i] + a[i - step]) & mask
    if shift:
        for i, q in enumerate(a):
            a[i] = ((q << shift) | (q >> (8 * width - shift))) & mask
    if flags >> 4 == BINARY:
        unit = U16.unpack_from(params, PARAMS.size)[0]
        for i, q in enumerate(a):
            a[i] = _binary(q, width, unit)
    elif flags >> 4:
        for i, q in enumerate(a):
            a[i] = _exchange(q, width, flags >> 4)
    if bool(flags & 1) != (sys.byteorder == "big"):
        a.byteswap()
    return a.tobytes()


def _toggle_mask(p):
    return p[:2] + bytes([p[2] ^ MASK]) + p[3:]


def _fill(body, bitmap, pattern, total, kernels):
    w = len(pattern)
    if hasattr(kernels, "precision_fill"):
        try:
            return kernels.precision_fill(body, bitmap, pattern, total * w)
        except ValueError as exc:
            raise ACAError("Invalid native numeric mask") from exc
    result = bytearray(pattern * total)
    offset = 0
    for i, b in enumerate(bitmap):
        while b:
            bit = b & -b
            pos = (i * 8 + bit.bit_length() - 1) * w
            result[pos : pos + w] = body[offset : offset + w]
            b -= bit
            offset += w
    require(offset == len(body) and len(result) == total * w, "Incorrect numeric mask size")
    return bytes(result)


def _plane_frame(data, level):
    """Try complete frames on the same prediction without remapping the source."""
    if isinstance(level, int):
        return zstd.compress(data, level=level)
    return min((zstd.compress(data, level=k) for k in level), key=len)


def _split(body, w, kernels, level):
    if not hasattr(kernels, "precision_split") or len(body) < 256 * w:
        return None
    step = (len(body) // w - 64) // 7 * w
    sample = b"".join(body[i * step : i * step + w * 64] for i in range(8))
    pattern, hits = Counter(sample[i : i + w] for i in range(0, len(sample), w)).most_common(1)[0]
    if hits < 64:
        return None
    bits, active = kernels.precision_split(body, pattern)
    if not active or len(active) >= len(body):
        return None
    mask = _plane_frame(bits, level)
    return pattern + U32.pack(len(mask)) + mask, active


def inverse(frame, size, entropy, kernels=None):
    require(0 < len(frame) <= size <= MAX_GROUP, "Invalid numeric group")
    first = _header_size(frame)
    params = bytes(frame[:first])
    width, phase, count, tail = _info(params, size)
    at = first + phase + tail
    require(at < len(frame), "Missing numeric payload")
    table = b""
    total = count
    if params[2] & MASK:
        params = _toggle_mask(params)
        require(at + width + 4 < len(frame), "Missing numeric mask")
        pattern = bytes(frame[at : at + width])
        at += width
        length = U32.unpack_from(frame, at)[0]
        at += 4
        limit = (total + 7) // 8
        require(
            0 < length <= 2 * limit + 64 and at + length < len(frame), "Invalid numeric mask length"
        )
        bitmap = _decode(frame[at : at + length], limit, kernels)
        at += length
        require(not total % 8 or bitmap[-1] >> (total % 8) == 0, "Invalid numeric mask padding")
        count = int.from_bytes(bitmap, "little").bit_count()
        require(0 < count < total, "Invalid numeric mask count")
    extent = count * width
    require(entropy in (0, 1, HEADS), "Invalid numeric mode")
    channels = PARAMS.unpack_from(params)[4] if params[2] & COLUMNS else 1
    if entropy == HEADS:
        require(len(frame) - at >= 8, "Missing numeric symbols")
        length = U32.unpack_from(frame, at)[0]
        at += 4
        require(
            0 < length <= 2 * count + 64 and at + length + 4 <= len(frame),
            "Invalid numeric symbol size",
        )
        table = _decode(frame[at : at + length], count, kernels)
        if channels > 1:
            table = unshuffle(table, channels)
        body = bytes(frame[at + length :])
    elif entropy:
        require(channels == 1, "Unexpected numeric channels")
        require(len(frame) - at >= 2, "Missing numeric model")
        length = U16.unpack_from(frame, at)[0]
        at += 2
        require(
            0 < length <= FREQUENCIES.size + 64 and at + length + 20 <= len(frame),
            "Invalid numeric model size",
        )
        table = _decode(frame[at : at + length], FREQUENCIES.size)
        body = bytes(frame[at + length :])
    else:
        body = _decode(frame[at:], extent, kernels)
    if hasattr(kernels, "unprecision"):
        try:
            out = kernels.unprecision(body, params, table, extent, entropy == HEADS)
        except ValueError as exc:
            raise ACAError("Invalid native numeric stream") from exc
    else:
        if entropy == HEADS:
            values = _head_values(body, width, table)
        elif entropy:
            values = _codes(body, width, count, table)
        else:
            values = array("I" if width == 4 else "Q", unshuffle(body, width * channels))
            if sys.byteorder == "big":
                values.byteswap()
        out = _restore(values, params)
    require(len(out) == extent, "Incorrect numeric extent")
    if count != total:
        del body
        out = _fill(out, bitmap, pattern, total, kernels)
    if not phase and not tail:
        return out
    return b"".join(
        (frame[first : first + phase], out, frame[first + phase : first + phase + tail])
    )


def _heads(codes, width, gap, kernels, level):
    top = kernels.precision_ans(codes, width, True)
    n = len(codes) // width
    heads = top[:n]
    if gap > 1:
        heads = shuffle(heads, gap)
    body = _plane_frame(heads, level)
    return U32.pack(len(body)) + body + top[n:]


def _encode(data, params, entropy, kernels, level=12, mapped=None):
    w, phase, n, tail = _info(params, len(data))
    start = phase
    end = phase + n * w
    edges = data[:start] + data[end:]
    if params[2] & MASK:
        split = _split(data[start:end], w, kernels, level)
        if not split:
            return None
        header, active = split
        edges += header
        mapped = kernels.precision_map(active, _toggle_mask(params))
        del split, active
    elif mapped is None:
        mapped = kernels.precision_map(data[start:end], params)
    columns = PARAMS.unpack_from(params)[4] if params[2] & COLUMNS else 1
    if entropy == HEADS:
        return params + edges + _heads(mapped, w, columns, kernels, level)
    if entropy:
        require(columns == 1, "Unexpected numeric channels")
        coded = kernels.precision_ans(mapped, w)
        table = _plane_frame(coded[: FREQUENCIES.size], level if isinstance(level, tuple) else 9)
        return b"".join(
            (params, edges, U16.pack(len(table)), table, memoryview(coded)[FREQUENCIES.size :])
        )
    return params + edges + _plane_frame(shuffle(mapped, w * columns), level)


def _aligned(data, width, flags):
    phase = (flags & 15) >> 1
    return data[phase : phase + (len(data) - phase) // width * width]


def _scales(body, w, mode, kernels):
    # An exact match changes the word *and* outputs a small signed integer.
    # Sample three sections to avoid relying on the alignment of just a header.
    step = (len(body) // w - 32) // 2 * w
    raw = body[: 32 * w] + body[step : step + 32 * w] + body[-32 * w :]
    words = struct.Struct("<" + ("i" if w == 4 else "q") * 96)
    limit = 1 << (23 if w == 4 else 52)
    original = words.unpack(kernels.precision_map(raw, PARAMS.pack(w, mode, 0, 0, 1)))
    if sum(bool(x) for x in original) < 16:
        return
    best = 15
    for scale in range(1, 11 if w == 4 else 6):
        flags = mode | (scale << 4)
        data = kernels.precision_map(raw, PARAMS.pack(w, flags, 0, 0, 1))
        current = words.unpack(data)
        hits = sum(y != x and -limit < y < limit for x, y in zip(original, current, strict=True))
        if hits > best:
            yield flags, b""
            best = hits + 4
        if hits >= 90:
            break

    # For a normal word the coarsest exact power of two is determined by
    # the exponent and the trailing zero bits of the significand. Ignore
    # isolated off-grid words when estimating the common unit.
    m = 23 if w == 4 else 52
    sign = 1 << (8 * w - 1)
    samples = [x & (sign - 1) for x in original if x & (sign - 1)]
    if len(samples) < 16:
        return
    units = sorted((x >> m) - m + min((x & -x).bit_length() - 1, m) for x in samples)
    unit = units[len(units) // 32]
    if not 2 <= unit <= (230 if w == 4 else 1993):
        return
    hits = sum(unit <= x >> m <= unit + m for x in samples)
    if hits * 10 >= 9 * len(samples) and len({x >> m for x in samples}) > 1:
        yield mode | (BINARY << 4), U16.pack(unit)


def _measure(code, w, kernels):
    if hasattr(kernels, "precision_measure"):
        return kernels.precision_measure(code, w)
    ans = kernels.precision_ans(code, w)
    prefix = kernels.precision_ans(code, w, True)
    n = len(code) // w
    k = FREQUENCIES.size
    return ans[:k], prefix[:n], len(prefix) - n, len(ans) - k


def _starts(data, kernels):
    """Bound the alignment search, then check the leading candidates on a larger span."""
    segment = data[:32768]
    for w in (4, 8):
        scores = []
        for mode in range(2 * w):
            body = _aligned(segment, w, mode)
            split = _split(body, w, kernels, 1)
            for flags, extra in ((mode, b""), *_scales(body, w, mode, kernels)):
                best = len(body)
                for op, gap in ((2, 1), (0, 1), (2, 3)):
                    code = kernels.precision_map(body, PARAMS.pack(w, flags, op, 0, gap) + extra)
                    best = min(best, len(zstd.compress(shuffle(code, w), level=1)))
                # Byte order and phase can look the same to a byte shuffle.
                # Compare predicted magnitudes as well, including wide words
                # whose low bits are constant after format conversion.
                if best * 100 < len(body) * 99:
                    first, gradient, _, rotate = kernels.precision_lags(
                        body[:8192], PARAMS.pack(w, flags, 0, 0, 1) + extra
                    )
                    for op, lag, rot in dict.fromkeys(
                        (
                            (2, first, rotate),
                            (2, gradient, rotate),
                            (2, 1, rotate),
                            (5, gradient, rotate),
                        )
                    ):
                        code = kernels.precision_map(
                            body, PARAMS.pack(w, flags, op, rot, lag) + extra
                        )
                        table, _, _, cost = _measure(code, w, kernels)
                        best = min(
                            best,
                            len(zstd.compress(shuffle(code, w), level=1)),
                            cost + len(zstd.compress(table, level=1)) + 2,
                        )
                if split:
                    head, active = split
                    for op in (0, 1, 2):
                        code = kernels.precision_map(
                            active, PARAMS.pack(w, flags, op, 0, 1) + extra
                        )
                        best = min(best, len(head) + len(zstd.compress(shuffle(code, w), level=1)))
                scores.append((best + len(segment) - len(body) + len(extra), w, flags, extra))
        yield from sorted(scores)[:2]


def _line(data, params, kernels):
    """Estimate a modular constant and slope for each interleaved channel."""
    width, flags, opcode, shift, lag = PARAMS.unpack_from(params)
    # Sample up to 65 complete records evenly. One partial last record is
    # covered by the inverse like any other prefix of a channel cycle.
    stride = width * lag
    rows = len(data) // stride
    if rows < 2:
        return None
    count = min(65, rows)
    picks = [(rows - 1) * i // (count - 1) for i in range(count)]
    raw = b"".join(data[j * stride : j * stride + stride] for j in picks)
    ref = PARAMS.pack(width, flags, 0, shift, 1) + params[PARAMS.size :]
    samples = kernels.precision_map(raw, ref)
    unit = 1 << (width * 8)
    mask = unit - 1

    def signed(x):
        return ((x + unit // 2) & mask) - unit // 2

    def nearest(x, n):
        q = (abs(x) + n // 2) // n
        return -q if x < 0 else q

    model = bytearray(params)
    word = struct.Struct("<I" if width == 4 else "<Q")
    for lane in range(lag):
        values = [word.unpack_from(samples, r * stride + lane * width)[0] for r in range(count)]
        mid = count // 2
        slopes = sorted(
            nearest(signed(values[i + mid] - values[i]), picks[i + mid] - picks[i])
            for i in range(count - mid)
        )
        slope = slopes[len(slopes) // 2]
        offsets = sorted(
            signed(x - values[0] - slope * j) for x, j in zip(values, picks, strict=True)
        )
        model.extend(word.pack((values[0] + offsets[mid]) & mask))
        model.extend(word.pack(slope & mask))
    return bytes(model)


def _center(data, w, flags, rotate, kernels, extra=b""):
    """A constant predictor for a field with noise but no useful gradient."""
    word = struct.Struct("<I" if w == 4 else "<Q")
    # A one-bit left rotation moves a possibly random sign next to the low bits.
    # Measurements with a common sign usually prefer the unrotated word.
    step = max(1, (len(data) // w - 1) // 256) * w
    sample = b"".join(data[j : j + w] for j in range(0, min(len(data), 257 * step), step))
    numeric = kernels.precision_map(sample, PARAMS.pack(w, flags, 0, rotate, 1) + extra)
    values = sorted(v for (v,) in word.iter_unpack(numeric))
    return (
        PARAMS.pack(w, flags, LINE, rotate, 1)
        + extra
        + word.pack(values[len(values) // 2])
        + bytes(w)
    )


def _models(width, flags, d, kernels, extra=b""):
    def params(op, rot, lag):
        return PARAMS.pack(width, flags, op, rot, lag) + extra

    default = params(0, 0, 1)
    first, gradient, second, rotate = kernels.precision_lags(d, default)
    # Estimate complete separable derivatives. Most data needs only one
    # arithmetic path, so avoid paying for unusual stride and shift combinations.
    yield default
    yield params(1, 0, 1)
    for shift in (0, 8 * width - 1):
        yield _center(d, width, flags, shift, kernels, extra)
    for gap in dict.fromkeys((1, 2, 3, 4, first)):
        if gap <= MAX_CHANNELS and len(d) >= width * gap * 64:
            yield _line(d, params(LINE, 0, gap), kernels)
    for shift in dict.fromkeys((0, rotate)):
        if shift:
            yield params(0, shift, 1)
        for gap in dict.fromkeys((1, 2, 3, 4, first, gradient, second)):
            for op in (2, 3, 4):
                yield params(op, shift, gap)
        for gap in dict.fromkeys((first, gradient, second)):
            for op in (5, 6, 7, 8, 9):
                yield params(op, shift, gap)


def _screen(sample, kernels, deep=False):
    if sample.count(sample[:1]) == len(sample):
        return []
    ranked = sorted(_starts(sample, kernels))
    minimum = ranked[0][0]
    # An effectively uniform prefix gives little evidence for a word layout.
    if minimum * 100 > 99 * min(len(sample), 32768):
        return []
    results = []
    for score, w, flags, grid in ranked:
        if score > minimum * 1.12:
            continue
        data = _aligned(sample, w, flags)
        layouts = [(data, 0, False)]
        split = _split(data, w, kernels, 3)
        if split and len(split[1]) >= 256:
            layouts.append((split[1], len(split[0]), True))
        for active, extra, masked in layouts:
            skip = len(sample) - len(data) + extra
            # Bias-free byte planes can cut across exponent and sign bits.
            # Offsets separated by a byte only permute the resulting lanes.
            if not flags >> 4 and score * 2 > min(len(sample), 32768):
                for rotate in range(1, 8):
                    base = PARAMS.pack(w, flags, 0, rotate, 1)
                    code = kernels.precision_map(active, base)
                    price = len(zstd.compress(shuffle(code, w), level=3))
                    results.append(
                        (skip + len(base) + price, _toggle_mask(base) if masked else base, 0)
                    )
            for p in _models(w, flags, active, kernels, grid):
                code = kernels.precision_map(active, p)
                gap = PARAMS.unpack_from(p)[4]
                if masked:
                    p = _toggle_mask(p)
                header = skip + len(p)
                table, prefix, suffix, ans_size = _measure(code, w, kernels)
                cost = ans_size + len(zstd.compress(table, level=1)) + 2
                results.append((header + cost, p, 1))
                for lanes in (1, gap) if 2 <= gap <= MAX_CHANNELS else (1,):
                    config = p if lanes == 1 else p[:2] + bytes([p[2] | COLUMNS]) + p[3:]
                    price = len(zstd.compress(shuffle(code, w * lanes), level=3))
                    results.append((header + price, config, 0))
                    symbols = prefix if lanes == 1 else shuffle(prefix, lanes)
                    high = len(zstd.compress(symbols, level=3))
                    results.append((header + 4 + suffix + high, config, HEADS))
    boundary = len(zstd.compress(sample, level=6))
    if not results or min(results)[0] * 100 >= boundary * (100 if deep else 99):
        return []
    return sorted(results)


def _refit(data, params, kernels):
    """Recalculate an intercept or ramp in group coordinates."""
    w, flags, op, rotate, gap = PARAMS.unpack_from(params)
    if (op & ~COLUMNS) != LINE:
        return None
    active = _aligned(memoryview(data), w, flags)
    stop = len(params) - 2 * w * gap
    if gap == 1 and not any(params[-w:]):
        return _center(active, w, flags, rotate, kernels, params[PARAMS.size : stop])
    return _line(active, params[:stop], kernels)


def trials(data, goal, kernels):
    if len(data) < 16384 or len(data) > MAX_GROUP or not hasattr(kernels, "precision_lags"):
        return
    deep = goal == "smallest"
    interior = False
    for sample in _probes(data):
        options = _screen(sample, kernels, deep)
        if options:
            break
        interior = True
    else:
        return
    from .solid import PRECISION_ZSTD

    for entropy in (0, 1, HEADS):
        candidates = [x for x in options if x[2] == entropy]
        for i, (score, p, _) in enumerate(candidates[: 3 if deep else 1]):
            # Retain close alternatives within a coding family. A new layout
            # can have a strong local prefix and lose on the complete group.
            if score * 100 > options[0][0] * 112 or (i and score * 100 > candidates[0][0] * 103):
                break
            width, flags, op, shift, gap = PARAMS.unpack_from(p)
            kind = PRECISION_ZSTD + entropy
            # Higher levels can produce bigger frames on separated byte lanes.
            # Include Balanced's levels on the same unrounded words in Deep.
            level = (1, 9, 12, 19) if deep else (1, 9)
            # A trajectory fitted in the middle of a file starts on another
            # row or even another lane. On deep runs check the whole-group
            # fit against the original sample instead of assuming stationarity.
            fresh = (
                _refit(data, p, kernels)
                if len(data) > len(sample) and (interior or deep and not i)
                else None
            )
            stream = _encode(
                data, fresh if fresh and interior and not deep else p, entropy, kernels, level
            )
            if deep and fresh and fresh != p:
                refined = _encode(data, fresh, entropy, kernels, level)
                if refined and (not stream or len(refined) < len(stream)):
                    stream = refined
                del refined
            if stream is None:
                continue
            masked = bool(op & MASK)
            columns = bool(op & COLUMNS)
            op &= ~(MASK | COLUMNS)
            metrics = dict(
                feature="precision",
                masked_groups=int(masked),
                transformed_bytes=len(data),
                word_count=(len(data) - ((flags & 15) >> 1)) // width,
                decimal_groups=int(0 < flags >> 4 < BINARY),
                binary_groups=int(flags >> 4 == BINARY),
                entropy_groups=int(entropy == 1),
                prefix_groups=int(entropy == HEADS),
                channel_groups=int(columns),
                shifted_groups=int(shift > 0),
                grid_groups=int(5 <= op <= 9),
                linear_groups=int(op == LINE),
                strided_groups=int(op in (1, 2, 3, 4) and gap > 1),
                wide_groups=int(width == 8),
            )
            yield kind, stream, metrics


def _probes(data):
    limit = 128 * 1024
    yield data[:limit]
    if len(data) > limit * 2:
        start = ((len(data) - limit) // 2) & ~7
        yield data[start : start + limit]
        if len(data) > 3 * limit:
            tail = (len(data) - limit) & ~7
            yield data[tail : tail + limit]


def probe(data, kernels):
    if len(data) < 16384 or not hasattr(kernels, "precision_lags"):
        return None
    estimates = []
    for index, sample in enumerate(_probes(data)):
        # Look at the tail only when the first two windows provided no signal.
        if index > 1 and estimates:
            break
        rows = _screen(sample, kernels, True)
        if rows:
            size, p, entropy = rows[0]
            w, f, op, rot, lag = PARAMS.unpack_from(p)
            estimates.append(
                dict(
                    width=w,
                    big_endian=bool(f & 1),
                    phase=(f & 15) >> 1,
                    decimal_places=(f >> 4) - 1 if 0 < f >> 4 < BINARY else None,
                    binary_exponent=U16.unpack_from(p, PARAMS.size)[0] - (127 if w == 4 else 1023)
                    if f >> 4 == BINARY
                    else None,
                    order=op & ~(MASK | COLUMNS),
                    channels=lag if op & COLUMNS else 1,
                    masked=bool(op & MASK),
                    rotate=rot,
                    lag=lag,
                    coding=("zstd", "ans", "heads")[entropy],
                    trial_bytes=size,
                    baseline_bytes=len(zstd.compress(sample, level=6)),
                    sample_bytes=len(sample),
                )
            )
    if not estimates:
        return None
    best = min(estimates, key=lambda x: x["trial_bytes"] / x["baseline_bytes"])
    stable = len(estimates) == (2 if len(data) > 256 * 1024 else 1) and all(
        all(x[key] == best[key] for key in ("width", "phase", "big_endian"))
        and x["trial_bytes"] * 100 <= x["baseline_bytes"] * 96
        for x in estimates
    )
    return dict(best, stable=stable, windows=len(estimates))
