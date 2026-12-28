"""AC20 sorted alphabets. Keep hot rank ranges distinct and code their gaps."""

import struct
from compression import zstd

from . import phrases, units16, utf8
from .core import BLOCK, ACAError, require

HEADER = struct.Struct("<BHI")
SCALAR, LE, BE = range(3)
RAW = 4
BAND = 512
MAX_TABLE = 256 << 10
MAX_GROUP = 64 * BLOCK


def _bands(count, layout, k):
    """Never change the byte width of a rank. Restart at each 512-entry boundary."""
    start = 0
    for end in (k, utf8.DOUBLE, count) if layout == SCALAR else (k, count):
        end = min(count, end)
        while start < end:
            stop = min(end, start + BAND)
            yield start, stop
            start = stop


def _gaps(values, layout, k):
    permutation = [0] * len(values)
    out = bytearray()
    for start, stop in _bands(len(values), layout, k):
        previous = -1
        for rank, old in enumerate(sorted(range(start, stop), key=values.__getitem__), start):
            v = values[old]
            gap = v - previous - 1
            while gap >= 128:
                out.append(128 | (gap & 127))
                gap >>= 7
            out.append(gap)
            permutation[old] = rank
            previous = v
    return bytes(out), permutation


def _remap(tokens, start, tail, layout, k, permutation, kernels):
    count = len(permutation)
    mapping = struct.pack(f"<{count}H", *permutation)
    if count <= k:
        translation = bytes(permutation) + bytes(range(count, 256))
        end = len(tokens) - tail
        return tokens[start:end].translate(translation) + tokens[end:]
    if hasattr(kernels, "remap_ranks"):
        return kernels.remap_ranks(tokens, start, tail, layout, mapping)
    out = bytearray()
    end = len(tokens) - tail
    i = start
    while i < end:
        rank = tokens[i]
        i += 1
        if layout == SCALAR and rank == 255:
            rank = utf8.DOUBLE + tokens[i] + 256 * tokens[i + 1]
            i += 2
        elif rank >= k:
            rank = k + ((rank - k) << 8) + tokens[i]
            i += 1
        mapped = permutation[rank]
        if layout == SCALAR:
            out += utf8.code(mapped)
        elif mapped < k:
            out.append(mapped)
        else:
            out.append(k + ((mapped - k) >> 8))
            out.append((mapped - k) & 255)
    out += tokens[end:]
    return bytes(out)


def _candidate(values, layout, k):
    gaps, order = _gaps(values, layout, k)
    packed = zstd.compress(gaps, level=17)
    flag = layout
    if len(gaps) <= len(packed):
        packed = gaps
        flag |= RAW
    return HEADER.pack(flag, len(values), len(packed)) + packed, order, layout


def project(tokens, feature, size, kernels=None):
    """Reorder an encoder's valid rank stream. Try both unit byte orders by size."""
    count = units16.COUNT.unpack_from(tokens)[0]
    if feature == "utf8":
        k = utf8.SINGLE
        start = utf8.HEAD.size + utf8.HEAD.unpack_from(tokens)[1]
        values = list(map(ord, tokens[utf8.HEAD.size : start].decode("utf-8")))
        table, order, layout = _candidate(values, SCALAR, k)
        tail = 0
    else:
        k = units16.single_count(count)
        start = units16.COUNT.size + 2 * count
        tail = size & 1
        little = struct.unpack_from(f"<{count}H", tokens, 2)
        big = struct.unpack_from(f">{count}H", tokens, 2)
        table, order, layout = min(
            (_candidate(little, LE, k), _candidate(big, BE, k)), key=lambda item: len(item[0])
        )
    stream = _remap(tokens, start, tail, layout, k, order, kernels)
    require(len(stream) + start == len(tokens), "Rank width changed")
    return table, stream, k


def _unpack(data, count, raw):
    if raw:
        require(count <= len(data) <= 3 * count, "Invalid alphabet length")
        return data
    try:
        info = zstd.get_frame_info(data)
        require(
            not info.dictionary_id
            and info.decompressed_size is not None
            and count <= info.decompressed_size <= 3 * count,
            "Invalid alphabet size",
        )
        dec = zstd.ZstdDecompressor(options={zstd.DecompressionParameter.window_log_max: 18})
        out = dec.decompress(data, 3 * count + 1)
    except zstd.ZstdError as exc:
        raise ACAError("Invalid compressed alphabet") from exc
    require(
        dec.eof and not dec.unused_data and len(out) == info.decompressed_size,
        "Incomplete alphabet",
    )
    return out


def _recover(data, count, layout):
    k = utf8.SINGLE if layout == SCALAR else units16.single_count(count)
    table = bytearray()
    pos = 0
    for start, stop in _bands(count, layout, k):
        next_value = 0
        for rank in range(start, stop):
            gap = 0
            for shift in (0, 7, 14):
                require(pos < len(data), "Truncated alphabet")
                x = data[pos]
                pos += 1
                gap |= (x & 127) << shift
                if x < 128:
                    require(not shift or x, "Redundant gap byte")
                    break
            else:
                raise ACAError("Overlong alphabet gap")
            value = next_value + gap
            if layout == SCALAR:
                require(
                    value < 0x110000 and not 0xD800 <= value < 0xE000, "Invalid alphabet scalar"
                )
                symbol = chr(value).encode("utf-8")
                require(len(symbol) >= 1 + (rank >= k) + (rank >= utf8.DOUBLE), "Wide rank")
                table += symbol
            else:
                require(value < 65536, "Invalid alphabet unit")
                table += value.to_bytes(2, "little" if layout == LE else "big")
            next_value = value + 1
    require(pos == len(data), "Trailing alphabet bytes")
    if layout == SCALAR:
        return utf8.HEAD.pack(count, len(table)) + table
    return units16.COUNT.pack(count) + table


def inverse(frame, size, ans, kernels=None):
    """Read the bounded side table, then reuse the AC18 or AC19 expansion."""
    from .solid import ZSTD, _inflate

    require(HEADER.size < len(frame) <= size <= MAX_GROUP, "Invalid alphabet bounds")
    flag, count, length = HEADER.unpack_from(frame)
    layout = flag & ~RAW
    start = HEADER.size + length
    require(
        layout <= BE
        and 0 < count <= (utf8.MAX_CHARS if layout == SCALAR else units16.MAX_SYMBOLS)
        and 0 < length <= MAX_TABLE
        and start < len(frame),
        "Invalid alphabet header",
    )
    gaps = _unpack(frame[HEADER.size : start], count, flag & RAW)
    header = _recover(gaps, count, layout)
    limit = size - len(header)
    require(limit > 1, "Excess alphabet")
    body = (
        phrases.decode_tokens(frame[start:], limit, kernels)
        if ans
        else _inflate(frame[start:], limit - 1, ZSTD, wide=True)
    )
    if layout == SCALAR:
        inverse_rank = getattr(kernels, "unutf8", utf8.inverse)
    else:
        inverse_rank = getattr(kernels, "ununits16", units16.inverse)
    return inverse_rank(header + body, size)
