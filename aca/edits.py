"""AC21. Reconstruct shifted versions from literal bytes in one checked group.

The writer alone searches for anchors. Every target names a range in an
independent literal stream. No edit script can refer to another script.
"""

import struct
from compression import zstd

from .codecs import unshuffle
from .core import BLOCK, ACAError, require

MIN_BLOCK = 2048
MAX_GROUP = 128 * BLOCK
MAX_SIDE = 32 * BLOCK
MAX_PATCHES = 4096
MAX_RUNS = 32768
HEADER = struct.Struct("<BII")
COUNT = struct.Struct("<H")
ROW = struct.Struct("<IIIII")
PATCH = struct.Struct("<BBBI")
ORDER = struct.Struct("<HH")
U32 = struct.Struct("<I")
LINEAR, JUMPS, ROWS = range(3)
RAW, GAPS, BUCKETS, RUNS, SPLIT, BANDS = range(6)
STRIDES = (2, 3, 4, 6, 8, 12, 16, 20, 24, 28, 32, 40, 48, 56, 64)


def _integer(buf, pos):
    v = 0
    for shift in (0, 7, 14, 21):
        require(pos < len(buf), "Truncated edit integer")
        b = buf[pos]
        pos += 1
        v |= (b & 127) << shift
        if b < 128:
            require(not shift or b, "Noncanonical edit integer")
            return v, pos
    raise ACAError("Overlong edit integer")


def _signed(v):
    return (v >> 1) ^ -(v & 1)


def _lines(data):
    """Return offsets after each row, including an unterminated last row."""
    stops = [0]
    while stops[-1] < len(data):
        pos = data.find(b"\n", stops[-1])
        stops.append(len(data) if pos < 0 else pos + 1)
        if len(stops) > MAX_RUNS + 1:
            return None
    return stops


def _rows(base, src, out):
    require(len(src) >= ORDER.size, "Missing edit rows")
    width, count = ORDER.unpack_from(src)
    require(0 < count <= MAX_RUNS, "Invalid edit row count")
    if width:
        require(len(base) % width == 0 and count * width == len(out), "Invalid edit stride")
        offsets = range(0, len(base) + 1, width)
    else:
        offsets = _lines(base)
    require(offsets and 1 < len(offsets) <= MAX_RUNS + 1, "Invalid edit row base")
    bits = max(1, (len(offsets) - 2).bit_length())
    at = ORDER.size
    pos = at + (count * bits + 7) // 8
    require(pos <= len(src), "Short edit order")
    queue = used = written = 0
    for _ in range(count):
        while used < bits:
            queue |= src[at] << used
            used += 8
            at += 1
        rank = queue & ((1 << bits) - 1)
        queue >>= bits
        used -= bits
        require(rank < len(offsets) - 1, "Invalid edit row reference")
        start = offsets[rank]
        length = offsets[rank + 1] - start
        amount = length
        if not width:
            v, pos = _integer(src, pos)
            amount += _signed(v)
        require(0 < amount <= len(out) - written, "Invalid edit row length")
        copied = min(amount, length)
        out[written : written + copied] = base[start : start + copied]
        written += amount
    require(pos == len(src) and not queue and written == len(out), "Invalid edit row end")


def _prediction(base, size, kind, src):
    out = bytearray(size)
    if kind == LINEAR:
        require(not src, "Extra linear edit data")
        take = min(size, len(base))
        out[:take] = base[:take]
    elif kind == JUMPS:
        pos = bias = written = count = 0
        while pos < len(src):
            length, pos = _integer(src, pos)
            code, pos = _integer(src, pos)
            bias += _signed(code)
            count += 1
            end = written + length
            a = max(written, -bias)
            b = min(end, len(base) - bias)
            require(
                count <= MAX_RUNS and a < b and end <= size,
                "Invalid edit jump",
            )
            out[a:b] = base[a + bias : b + bias]
            written = end
        require(written == size, "Incomplete edit map")
    elif kind == ROWS:
        _rows(base, src, out)
    else:
        raise ACAError("Unknown edit map")
    return out


def _bands(body, size):
    require(body and 1 <= body[0] <= 16, "Invalid tile width")
    shift = body[0]
    tiles = ((size - 1) >> shift) + 1
    require(1 + tiles <= len(body), "Missing tile counts")
    counts = body[1 : 1 + tiles]
    runs = sum(counts)
    require(runs <= (size + 1) // 2, "Excess edit runs")
    lengths = pos = 1 + tiles
    total = 0
    for _ in range(runs):
        length, pos = _integer(body, pos)
        total += length
        require(length and total <= size, "Invalid tile length")
    values = pos + (runs * shift + 7) // 8
    require(values + total == len(body), "Invalid tile data")
    delta = bytearray(size)
    stop = used = queue = 0
    for tile, count in enumerate(counts):
        for _ in range(count):
            length, lengths = _integer(body, lengths)
            while used < shift:
                queue |= body[pos] << used
                pos += 1
                used += 8
            start = (tile << shift) | (queue & ((1 << shift) - 1))
            queue >>= shift
            used -= shift
            require((not stop or start > stop) and start + length <= size, "Invalid tile run")
            stop = start + length
            delta[start:stop] = body[values : values + length]
            values += length
    require(not queue and 0 not in body[values - total :], "Invalid tile padding or values")
    return delta


def _sparse(body, size, code):
    if code == BANDS:
        return _bands(body, size)
    delta = bytearray(size)
    if code == BUCKETS:
        blocks = (size + 255) // 256
        require(blocks <= len(body), "Missing edit buckets")
        count = sum(body[:blocks])
        require(len(body) == blocks + 2 * count, "Invalid edit buckets")
        pos = blocks
        for block in range(blocks):
            last = -1
            for _ in range(body[block]):
                low = body[pos]
                offset = block * 256 + low
                val = body[pos + count]
                require(low > last and offset < size and val, "Invalid bucket index")
                delta[offset] = val
                last = low
                pos += 1
        return delta
    require(code in (GAPS, RUNS, SPLIT) and len(body) >= 4, "Invalid sparse edits")
    count = U32.unpack_from(body)[0]
    require(count <= size, "Excess edit locations")
    pos = 4
    if code == GAPS:
        end = len(body) - count
        require(4 + count <= end, "Missing edit values")
        offset = 0
        for i in range(count):
            gap, pos = _integer(body, pos)
            offset += gap
            val = body[end + i]
            require(pos <= end and offset < size and val, "Invalid edit location")
            delta[offset] = val
            offset += 1
        require(pos == end, "Extra edit locations")
        return delta
    # Runs store all gaps, optional low bytes, all lengths, then nonzero values.
    for _ in range(count):
        _, pos = _integer(body, pos)
    low = pos
    if code == SPLIT:
        pos += count
    lengths = pos
    for _ in range(count):
        _, pos = _integer(body, pos)
    require(pos <= len(body), "Missing edit run data")
    at = 4
    offset = 0
    for i in range(count):
        gap, at = _integer(body, at)
        if code == SPLIT:
            gap = (gap << 8) | body[low + i]
        n, lengths = _integer(body, lengths)
        offset += gap
        require(
            (i == 0 or gap) and 0 < n <= size - offset and n <= len(body) - pos,
            "Invalid edit run",
        )
        delta[offset : offset + n] = body[pos : pos + n]
        offset += n
        pos += n
    require(pos == len(body) and 0 not in body[lengths:], "Invalid edit run end")
    return delta


def _columns(body, size, width):
    require(width in STRIDES and len(body) >= 12, "Invalid edit lanes")
    mask = int.from_bytes(body[:8], "little")
    require(0 < mask < (1 << width), "Invalid edit column mask")
    positions = [i for i in range(width) if mask >> i & 1]
    pos = 8 + sum((size - i - 1) // width + 1 for i in positions)
    require(pos + 4 <= len(body), "Short edit columns")
    delta = _sparse(body[pos:], size, GAPS)
    off = 8
    for i in positions:
        amount = (size - i - 1) // width + 1
        require(not any(delta[i::width]), "Overlapping edit column")
        delta[i::width] = body[off : off + amount]
        off += amount
    return delta


def _restore(base, size, script):
    require(len(script) >= PATCH.size and len(script) <= 2 * size + 64, "Invalid edit script")
    kind, word, code, n = PATCH.unpack_from(script)
    start = PATCH.size + n
    require(start <= len(script) and word in (1, 2, 4), "Invalid edit header")
    out = _prediction(base, size, kind, script[PATCH.size : start])
    delta = memoryview(script)[start:]
    if code >= 96:
        delta = _columns(delta, size, code - 96)
    elif code == RAW or code >= 16 and code - 16 in STRIDES:
        require(len(delta) == size, "Invalid full edit residual")
        if code:
            delta = unshuffle(delta, code - 16)
    else:
        delta = _sparse(delta, size, code)
    i = 0
    if word > 1:
        mask = (1 << (word * 8)) - 1
        for i in range(0, size - word + 1, word):
            x = int.from_bytes(out[i : i + word], "little")
            d = _signed(int.from_bytes(delta[i : i + word], "little"))
            out[i : i + word] = ((x + d) & mask).to_bytes(word, "little")
        i = size - size % word
    for j in range(i, size):
        out[j] = (out[j] + delta[j]) & 255
    return out


def assemble(literals, side, size):
    """Portable inverse. The C path uses the same source and destination bounds."""
    require(
        MIN_BLOCK <= len(literals) < size <= MAX_GROUP and COUNT.size <= len(side) <= MAX_SIDE,
        "Invalid edit stream sizes",
    )
    number = COUNT.unpack_from(side)[0]
    require(0 < number <= MAX_PATCHES, "Invalid edit count")
    pos = COUNT.size
    src = 0
    out = bytearray()
    for _ in range(number):
        require(pos + ROW.size <= len(side), "Truncated edit row")
        target, reference, n, m, length = ROW.unpack_from(side, pos)
        pos += ROW.size
        copy = target - len(out)
        require(
            copy >= 0
            and target + m <= size
            and src + copy <= len(literals)
            and reference + n <= src + copy
            and MIN_BLOCK <= n <= BLOCK
            and MIN_BLOCK <= m <= BLOCK
            and n <= 2 * m
            and m <= 2 * n
            and PATCH.size <= length <= 2 * m + 64
            and length <= len(side) - pos,
            "Invalid edit range",
        )
        out += literals[src : src + copy]
        src += copy
        out += _restore(literals[reference : reference + n], m, side[pos : pos + length])
        pos += length
    require(pos == len(side) and len(out) + len(literals) - src == size, "Incomplete edit stream")
    out += literals[src:]
    return bytes(out)


def layout(frame, size):
    """Check the nonrecursive base method and bound the two pieces before allocation."""
    from . import solid

    require(HEADER.size < len(frame) <= size <= MAX_GROUP, "Invalid edit group")
    kind, raw, stored = HEADER.unpack_from(frame)
    offset = HEADER.size + (32 if kind else 0)
    part = offset + stored
    require(
        kind <= solid.METHOD_LIMIT[solid.MAGIC20]
        and kind not in (solid.DICT_ZSTD, solid.DICT_MAPPED)
        and MIN_BLOCK <= raw <= size - MIN_BLOCK
        and 0 < stored <= raw
        and (kind or stored == raw)
        and part < len(frame),
        "Invalid edit base",
    )
    return kind, raw, stored, offset


def _inflate(data, cap, *, window_log=25):
    try:
        info = zstd.get_frame_info(data)
        require(
            not info.dictionary_id
            and info.decompressed_size is not None
            and 2 <= info.decompressed_size <= cap,
            "Invalid edit stream length",
        )
        decoder = zstd.ZstdDecompressor(
            options={zstd.DecompressionParameter.window_log_max: window_log}
        )
        side = decoder.decompress(data, cap + 1)
    except zstd.ZstdError as exc:
        raise ACAError("Invalid edit stream frame") from exc
    require(
        decoder.eof and not decoder.unused_data and len(side) == info.decompressed_size,
        "Invalid edit stream end",
    )
    return side


def inverse(frame, size, *, direct=True, telemetry=None):
    from . import rules, solid

    kind, raw, stored, offset = layout(frame, size)
    cut = offset + stored
    # All literal bytes appear in the checked outer result. Only a compressed
    # nested frame needs an independent digest for its existing inverse.
    literals = bytes(frame[offset:cut])
    if kind:
        literals = bytes(
            solid.expand(
                kind,
                literals,
                raw,
                bytes(frame[HEADER.size : offset]),
                wide=True,
                direct=direct,
                telemetry=telemetry,
            )
        )
    side = _inflate(frame[cut:], min(MAX_SIDE, 3 * (size - raw)))
    if direct and hasattr(rules.kernels, "assemble_edits"):
        try:
            return rules.kernels.assemble_edits(literals, side, size)
        except ValueError as exc:
            raise ACAError("Invalid native edit frame") from exc
    return assemble(literals, side, size)
