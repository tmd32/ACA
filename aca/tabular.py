"""Lossless columns for delimited records and JSON leaves. The parser is a proposal, never the decoder."""

import re
import struct
import sys
from array import array
from collections import Counter
from compression import zstd
from math import gcd

from .core import BLOCK, ACAError, require

MAX_GROUP = 8 * BLOCK
MAX_COLS = 64
MAX_ROWS = 524288
MAX_FIELDS = 3 * BLOCK
MAX_PARTS = 32
HEAD = struct.Struct("<BBBBII")
COL = struct.Struct("<BBI")
NUM = struct.Struct("<BBBBH")
U32 = struct.Struct("<I")
DELIMS = (b",", b"\t", b";", b"|", b"\x1f")
RAW, FIXED, CONST, LOOKUP, NUMBER, SCALED, RELATED, KEYED = range(8)
SPARSE = 0x82
QUOTED = 0x80
BY_KEY = struct.Struct("<IBB")
LINE = struct.Struct("<IBiq")
PREFIX = {NUMBER: 0, SCALED: 4, RELATED: LINE.size, KEYED: BY_KEY.size}
PRED_SCALE = 1 << 14
MAX_FACTOR = 1 << 30
MAX_SLOPE = 1 << 22
MAX_OFFSET = 1 << 48
MAX_SOURCE = (1 << 31) - 1
DEC = re.compile(rb"(-?)([0-9]{1,18})(?:([.,])([0-9]{1,17}))?")
MAX_INT = 10**18 - 1


def limit(size):
    return 2 * size + 16384


def _cells(line, sep):
    if b'"' not in line:
        return line.split(sep, MAX_COLS)
    cells = []
    begin = 0
    while len(cells) <= MAX_COLS:
        if line[begin : begin + 1] == b'"':
            at = begin + 1
            while True:
                at = line.find(b'"', at)
                if at < 0:
                    return []
                at += 1
                if line[at : at + 1] != b'"':
                    break
                at += 1
            if at != len(line) and line[at : at + 1] != sep:
                return []
        else:
            at = line.find(sep, begin)
            if at < 0:
                at = len(line)
        cells.append(line[begin:at])
        if at == len(line):
            return cells
        begin = at + 1
    return []


JOIN = b"\0"
TRAIL = re.compile(rb"[, \r\t\n]{0,128}+")


def _objects(data):
    # A group can begin inside a quoted token. Anchor on an opening object so
    # that a stray closing quote cannot hide all subsequent records.
    from .templates import objects

    if (offset := data.find(b"{")) >= 0:
        yield from objects(data, offset)


def _object_width(sample):
    """Find a recurrent number of scalar fields without assuming one exact spelling."""

    widths = Counter()
    sizes = Counter()
    for a, b, _, values in _objects(sample):
        n = len(values)
        if 2 * n + 1 <= MAX_COLS:
            widths[n] += 1
            sizes[n] += b - a
    for n, size in sizes.most_common(1):
        if widths[n] >= 24 and size * 5 >= len(sample) * 3:
            return 2 * n + 1
    return None


def _object_rows(data, width):
    """Interleave lexemes with literal key spans. Concatenation is the entire inverse."""
    rows = []
    covered = 0
    for a, b, literals, values in _objects(data):
        if 2 * len(values) + 1 != width:
            continue
        if len(rows) >= MAX_ROWS or (len(rows) + 1) * width > MAX_FIELDS:
            return None
        cells = []
        tail = b""
        for prefix, value in zip(literals[:-1], values, strict=True):
            # Keep both quote bytes in adjacent literals, even for escaped strings.
            quote = b'"' if value.startswith(b'"') else b""
            cells.append(tail + prefix + quote)
            cells.append(value[1:-1] if quote else value)
            tail = quote
        end = TRAIL.match(data, b).end()
        cells.append(tail + literals[-1] + data[b:end])
        rows.append((a, end, cells))
        covered += end - a
    if len(rows) >= 24 and covered * 5 >= len(data) * 3:
        return rows
    return None


def detect(data):
    sample = data[:131072]
    if not sample or b"\0" in sample:
        return None
    if sample.count(b"{") >= 24 and sample.count(b":") >= 48:
        if width := _object_width(sample):
            return JOIN, width, False
    if sample.count(b"\n") < 24:
        return None
    lines = sample.split(b"\n", 2049)[:-1]
    crlf = 2 * sum(line.endswith(b"\r") for line in lines) > len(lines)
    if crlf:
        lines = [r.removesuffix(b"\r") for r in lines]
    choices = []
    for sep in DELIMS:
        if sample.count(sep) * 10 < len(lines) * 7:
            continue
        hist = Counter(len(_cells(line, sep)) for line in lines)
        width, n = hist.most_common(1)[0]
        if (
            2 <= width <= MAX_COLS
            and n * 5 >= len(lines) * 4
            and (width > 2 or n * 10 >= len(lines) * 9)
        ):
            choices.append((n * min(width, 12), width, sep))
    if not choices:
        return None
    _, width, sep = max(choices)
    return sep, width, crlf


def _rows(data, layout):
    sep, width, crlf = layout
    if sep == JOIN:
        return _object_rows(data, width)
    start = 0
    rows = []
    for _ in range(MAX_ROWS + 1):
        i = data.find(b"\n", start)
        if i < 0:
            break
        if crlf and data[i - 1 : i] != b"\r":
            start = i + 1
            continue
        cells = _cells(data[start : i - int(crlf)], sep)
        if len(cells) == width:
            rows.append((start, i + 1, cells))
            if len(rows) * width > MAX_FIELDS:
                return None
        start = i + 1
    if len(rows) < 24 or len(rows) > MAX_ROWS:
        return None
    if sum(b - a for a, b, _ in rows) * 4 < len(data) * 3:
        return None
    # Keep the first complete line literal. This also covers a header or a partial record.
    return rows[1:] if len(rows) > 128 else rows


def _partition(rows, width):
    # A recurring low-cardinality field can identify interleaved record types.
    candidates = []
    n = min(8192, len(rows))
    distance = max(1, len(rows) // n)
    sample = rows[: n * distance : distance]
    for j in range(width):
        hist = Counter(r[2][j] for r in sample)
        if not 2 <= len(hist) <= MAX_PARTS or max(hist.values()) * 100 > n * 98:
            continue
        transitions = sum(rows[i][2][j] != rows[i - 1][2][j] for i in range(1, n))
        if transitions * 5 < n:
            continue
        candidates.append((transitions * 100 // n, -len(hist), -j))
    for _, _, k in sorted(candidates, reverse=True):
        index = {}
        groups = []
        ids = bytearray()
        for _, _, cells in rows:
            label = index.setdefault(cells[-k], len(index))
            if label >= MAX_PARTS:
                break
            if label == len(groups):
                groups.append([])
            groups[label].append(cells)
            ids.append(label)
        else:
            return groups, ids, -k
    return None


def _numeric(cells):
    # Fixed decimal point and optionally fixed padding. One exceptional spelling
    # is allowed, including an empty field or a missing-value marker.
    if len(cells) < 64:
        return None
    width = 0
    pad = 0
    prefix = 0
    digits = 0
    quoted = False
    exceptional = None
    total = 0
    values = []
    for cell in cells:
        matched = False
        enclosed = len(cell) >= 3 and cell[0] == 34 and cell[-1] == 34
        if m := DEC.fullmatch(cell[1:-1] if enclosed else cell):
            sign, integer, point, fraction = m.groups()
            count = len(integer)
            prec = len(fraction) if fraction else 0
            dot = point[0] if point else 0
            if count + prec <= 18:
                v = int(integer + fraction if fraction else integer)
                if not sign or v:
                    if not total:
                        prefix = dot
                        quoted = enclosed
                        digits = prec
                        width = count
                    if prefix == dot and digits == prec and quoted == enclosed:
                        if count != width:
                            width = 0
                        if count > 1 and integer[0] == 48:
                            pad = count
                        if pad and not width:
                            return None
                        total += 1
                        values.append(-v if sign else v)
                        matched = True
        if not matched:
            if exceptional is None:
                if len(cell) > 128:
                    return None
                exceptional = cell
            if cell != exceptional:
                return None
            values.append(None)
    if total * 5 < len(values) * 3:
        return None
    return values, (prefix, pad | (QUOTED if quoted else 0), digits, exceptional or b"")


def _numbers(items, props, order):
    dot, pad, digits, exception = props
    last = prev = 0
    out = array("Q")
    for x in items:
        if x is None:
            out.append(0)
            continue
        diff = x if not order else (x - last if order == 1 else x - 2 * last + prev)
        out.append(2 * diff + 1 if diff >= 0 else -2 * diff)
        prev, last = last, x
    bits = max(out).bit_length()
    width = max(1, (bits + 7) // 8)
    if sys.byteorder != "little":
        out.byteswap()
    body = out.tobytes()
    return (
        NUMBER,
        dot,
        NUM.pack(pad, digits, order, width, len(exception))
        + exception
        + b"".join(body[i::8] for i in range(width)),
    )


def _lookup(cells):
    words = {}
    codes = bytearray()
    for x in cells:
        i = words.setdefault(x, len(words))
        if i > 255:
            return None
        codes.append(i)
    return LOOKUP, len(words) - 1, b"\0".join(words) + b"\0" + bytes(codes)


def _literal(cells):
    first = cells[0]
    if cells.count(first) == len(cells):
        return CONST, 0, first
    if all(len(x) == len(first) for x in cells):
        return FIXED, 0, b"".join(cells)
    return RAW, 0, b"\0".join(cells) + b"\0"


def _normalize(values):
    unit = 0
    for x in values:
        if x:
            unit = gcd(unit, x)
            if unit == 1:
                return 1, values
    if not 1 < unit <= MAX_FACTOR:
        return 1, values
    return unit, [None if x is None else x // unit for x in values]


def _best_order(values, props):
    sample = values[:4096]

    def probe(k):
        return len(zstd.compress(_numbers(sample, props, k)[2], level=6))

    return min(range(3), key=probe)


def _learn(source, target):
    # Integer least squares. The stored line is only a predictor. Residuals are exact.
    n = x = y = xx = xy = yy = 0
    step = max(1, len(target) // 4096)
    for i in range(0, len(target), step):
        b = target[i]
        if b is None:
            continue
        a = source[i]
        n += 1
        x += a
        y += b
        xx += a * a
        xy += a * b
        yy += b * b
    if n < 96:
        return None
    var = n * xx - x * x
    cov = n * xy - x * y
    vy = n * yy - y * y
    if not var or not vy or 2 * cov * cov < var * vy:
        return None
    k = (PRED_SCALE * cov + var // 2) // var
    offset = (PRED_SCALE * y - k * x + n // 2) // n
    if not k or abs(k) > MAX_SLOPE or abs(offset) > MAX_OFFSET:
        return None
    return (cov * cov * 65536 // (var * vy), k, offset)


def _scaled(values, props, unit):
    mode, arg, b = _numbers(values, props, _best_order(values, props))
    return (SCALED, arg, U32.pack(unit) + b) if unit > 1 else (mode, arg, b)


def _related(values, props, unit, prior):
    learned = []
    for ref, source in prior.items():
        if record := _learn(source, values):
            score, slope, offset = record
            learned.append((score, ref, slope, offset))
    for _, ref, slope, offset in sorted(learned, reverse=True)[:2]:
        diffs = [
            None if y is None else y - (slope * x + offset) // PRED_SCALE
            for x, y in zip(prior[ref], values, strict=True)
        ]
        mode, arg, b = _numbers(diffs, props, _best_order(diffs, props))
        yield RELATED, arg, LINE.pack(unit, ref, slope, offset) + b


def _slot(token, bits):
    # The same bounded table is used on both sides. A collision simply changes
    # the prediction. It cannot suppress a residual or discard a row.
    key = 0
    for byte in token[-16:]:
        key = (key * 31 + byte) & 0xFFFFFFFF
    return ((key * 2654435761) & 0xFFFFFFFF) >> (32 - bits)


def _categories(cells):
    n = len(cells)
    if n < 384:
        return None
    sample = cells[:4096]
    values = len(set(sample))
    if values < 2 or values * 10 > len(sample) * 9:
        return None
    if sum(a != b for a, b in zip(sample, sample[1:], strict=False)) * 10 < len(sample):
        return None
    # Never allocate more than half a slot per input field, even on a hostile file.
    bits = min(16, (n // 2).bit_length() - 1, (values * 32 - 1).bit_length())
    known = {}
    indices = array("H")
    for token in cells:
        if (slot := known.get(token)) is None:
            if len(known) >= 1 << bits:
                return None
            slot = known[token] = _slot(token, bits)
        indices.append(slot)
    return bits, indices


def _keyed(values, props, unit, categories):
    for ref, (bits, keys) in categories.items():
        state = [0] * (1 << bits)
        deltas = []
        for value, slot in zip(values, keys, strict=True):
            if value is None:
                deltas.append(None)
            else:
                deltas.append(value - state[slot])
                state[slot] = value
        _, arg, b = _numbers(deltas, props, 0)
        yield KEYED, arg, BY_KEY.pack(unit, ref, bits) + b


def _sparse(mode, arg, body):
    """Saturate a two-byte code at 255 and store excesses in two shorter planes."""
    head = PREFIX[mode]
    _, _, _, width, exc = NUM.unpack_from(body, head)
    if width != 2:
        return None
    start = head + NUM.size + exc
    n = (len(body) - start) // 2
    low = bytearray(body[start : start + n])
    high = body[start + n :]
    if high.count(0) * 3 < n * 2:
        return None
    extra = bytearray()
    upper = bytearray()
    for i, hi in enumerate(high):
        if hi or low[i] == 255:
            excess = 256 * hi + low[i] - 255
            low[i] = 255
            extra.append(excess & 255)
            upper.append(excess >> 8)
    out = bytearray(body[:start])
    out[head + 3] = SPARSE
    return mode, arg, bytes(out + low + extra + upper)


def _column(cells, features, prior=None, index=0, categories=None):
    base = _literal(cells)
    if base[0] == CONST:
        return base

    def q(b):
        return len(zstd.compress(b, level=6))

    best = q(base[2])
    result = base
    if len(cells) >= 48 and "lookup" in features:
        variant = _lookup(cells)
        if variant and (cost := q(variant[2])) * 100 <= best * 98:
            best, result = cost, variant
    if "number" in features and len(cells) >= 64 and best > len(cells) // 10:
        if _numeric(cells[:128]) and (numeric := _numeric(cells)):
            values, props = numeric
            unit, values = _normalize(values) if "scale" in features else (1, values)
            variant = _scaled(values, props, unit)
            if (cost := q(variant[2])) * 100 <= best * 98:
                best, result = cost, variant
            if all(x is None or abs(x) <= MAX_SOURCE for x in values):
                if prior and "related" in features:
                    for candidate in _related(values, props, unit, prior):
                        cost = q(candidate[2])
                        if cost * 100 <= best * 98:
                            best, result = cost, candidate
                if categories and "keyed" in features:
                    for candidate in _keyed(values, props, unit, categories):
                        cost = q(candidate[2])
                        if cost * 100 <= best * 97:
                            best, result = cost, candidate
                if prior is not None and result[0] >= NUMBER:
                    if len(prior) >= 12:
                        prior.pop(next(iter(prior)))
                    prior[index] = array("i", (x or 0 for x in values))
            if result[0] >= NUMBER and "sparse" in features:
                if (variant := _sparse(*result)) and q(variant[2]) * 100 <= best * 99:
                    result = variant
    if categories is not None and result[0] < NUMBER and "keyed" in features:
        if entry := _categories(cells):
            if len(categories) >= 3:
                categories.pop(next(iter(categories)))
            categories[index] = entry
    return result


FEATURES = ("lookup", "number", "partition", "scale", "related", "keyed", "sparse")


def propose(data, features=FEATURES):
    if not 2048 <= len(data) <= MAX_GROUP or b"\0" in data:
        return
    if not (layout := detect(data)):
        return
    rows = _rows(data, layout)
    if not rows:
        return
    sep, width, crlf = layout

    def enc(groups, ids, key):
        slots = bytearray()
        start = 0

        def skip(stop):
            if stop > start:
                slots.append(255)
                slots.extend(U32.pack(stop - start))
                slots.extend(data[start:stop])

        for (a, b, _), i in zip(rows, ids, strict=True):
            skip(a)
            slots.append(i)
            start = b
        skip(len(data))
        out = (
            bytearray(HEAD.pack(sep[0], int(crlf), width, len(groups), len(rows), len(slots)))
            + slots
        )
        count = Counter()
        for group in groups:
            prior = {}
            categories = {}
            for j in range(width):
                mode, arg, b = _column([r[j] for r in group], features, prior, j, categories)
                out.extend(COL.pack(mode, arg, len(b)))
                out.extend(b)
                count[mode] += 1
                if mode >= NUMBER and b[PREFIX[mode] + 3] == SPARSE:
                    count[SPARSE] += 1
        if len(out) > limit(len(data)):
            return None
        return bytes(out), dict(
            object_rows=len(rows) if sep == JOIN else 0,
            rows=len(rows),
            fields=len(rows) * width,
            partitions=len(groups),
            numeric_columns=count[NUMBER] + count[SCALED] + count[RELATED] + count[KEYED],
            sparse_columns=count[SPARSE],
            keyed_columns=count[KEYED],
            scale_columns=count[SCALED],
            related_columns=count[RELATED],
            lookup_columns=count[LOOKUP],
            constant_columns=count[CONST],
            fixed_columns=count[FIXED],
            covered_bytes=sum(b - a for a, b, _ in rows),
            partitioned_rows=len(rows) if key >= 0 else 0,
        )

    if r := enc([[r[2] for r in rows]], bytes(len(rows)), -1):
        yield r
    if "partition" in features and (parts := _partition(rows, width)):
        if r := enc(*parts):
            yield r


def _render(value, dot, pad, digits):
    text = str(abs(value)).encode()
    count = max(1, len(text) - digits)
    require(count + digits <= 18 and (not pad or count <= pad), "Invalid numeric width")
    text = text.zfill((pad or count) + digits)
    if digits:
        text = text[:-digits] + bytes((dot,)) + text[-digits:]
    return b"-" + text if value < 0 else text


def _read_cells(mode, arg, b, n, state, index):
    if mode == RAW:
        require(not arg, "Invalid field flag")
        pos = 0
        for _ in range(n):
            j = b.find(b"\0", pos)
            require(j >= 0, "Truncated column")
            state[index] = b[pos:j]
            yield state[index]
            pos = j + 1
        require(pos == len(b), "Trailing column data")
    elif mode == CONST or mode == FIXED:
        require(not arg and (mode == CONST or len(b) % n == 0), "Invalid fixed field")
        width = len(b) // n
        for i in range(n):
            state[index] = b if mode == CONST else b[width * i : width * (i + 1)]
            yield state[index]
    elif mode == LOOKUP:
        require(n < len(b), "Truncated lookup table")
        words = []
        start = 0
        for _ in range(arg + 1):
            i = b.find(b"\0", start, len(b) - n)
            require(i >= 0, "Truncated dictionary")
            words.append(b[start:i])
            start = i + 1
        require(start == len(b) - n, "Invalid lookup length")
        for i in range(start, len(b)):
            require(b[i] <= arg, "Unknown field code")
            state[index] = words[b[i]]
            yield state[index]
    else:
        unit, ref, slope, offset = 1, None, 0, 0
        if mode == KEYED:
            require(len(b) >= BY_KEY.size, "Truncated keyed model")
            unit, ref, bits = BY_KEY.unpack_from(b)
            b = b[BY_KEY.size :]
            require(
                ref < index
                and isinstance(state[ref], bytes)
                and 1 <= unit <= MAX_FACTOR
                and 4 <= bits <= 16
                and 2 << bits <= n,
                "Invalid keyed column",
            )
            history = array("i", [0]) * (1 << bits)
        elif mode == RELATED:
            require(len(b) >= LINE.size, "Truncated model")
            unit, ref, slope, offset = LINE.unpack_from(b)
            b = b[LINE.size :]
            require(
                ref < index
                and isinstance(state[ref], int)
                and 1 <= unit <= MAX_FACTOR
                and abs(slope) <= MAX_SLOPE
                and abs(offset) <= MAX_OFFSET,
                "Invalid related column",
            )
        elif mode == SCALED:
            require(len(b) >= 4, "Truncated scale")
            unit = U32.unpack_from(b)[0]
            b = b[4:]
            require(2 <= unit <= MAX_FACTOR, "Invalid numeric scale")
        else:
            require(mode == NUMBER, "Unknown column type")
        require(len(b) >= NUM.size, "Missing numeric header")
        pad, digits, order, width, exc = NUM.unpack_from(b)
        quoted = pad & QUOTED
        pad &= ~QUOTED
        pos = NUM.size + exc
        require(
            pad + digits <= 18
            and digits <= 17
            and (arg in (44, 46) if digits else not arg)
            and order <= 2
            and (mode != KEYED or not order)
            and exc <= 128
            and pos <= len(b),
            "Invalid decimal column",
        )
        remaining = len(b) - pos
        if width == SPARSE:
            extra = remaining - n
            require(0 < extra <= 2 * n and not extra % 2, "Invalid sparse length")
            escapes = extra // 2
            used = 0
        else:
            require(1 <= width <= 8 and n * width == remaining, "Invalid plane length")
        exception = b[NUM.size : pos]
        prev = last = 0
        for j in range(n):
            if width == SPARSE:
                code = b[pos + j]
                if code == 255:
                    require(used < escapes, "Missing wide number")
                    at = pos + n + used
                    code += b[at] + 256 * b[at + escapes]
                    require(code <= 65535, "Oversized number")
                    used += 1
            else:
                code = 0
                for i in range(width - 1, -1, -1):
                    code = code * 256 + b[pos + i * n + j]
            if not code:
                state[index] = 0
                yield exception
                continue
            require(code <= 8 * MAX_INT + 1, "Numeric residual overflow")
            code -= 1
            raw = (code >> 1) ^ -(code & 1)
            value = raw if not order else raw + last if order == 1 else raw + 2 * last - prev
            require(abs(value) <= MAX_INT, "Decimal overflow")
            prev, last = last, value
            if mode == KEYED:
                key = _slot(state[ref], bits)
                value += history[key]
                require(abs(value) <= MAX_SOURCE, "Key history overflow")
                history[key] = value
            elif ref is not None:
                x = state[ref]
                require(abs(x) <= MAX_SOURCE, "Out of range reference")
                value += (x * slope + offset) // PRED_SCALE
            require(abs(value) <= MAX_INT // unit, "Invalid scaled decimal")
            state[index] = value
            text = _render(value * unit, arg, pad, digits)
            yield b'"' + text + b'"' if quoted else text
        if width == SPARSE:
            require(used == escapes, "Trailing wide numbers")


def _slots(stream, parts):
    i = 0
    while i < len(stream):
        x = stream[i]
        i += 1
        if x == 255:
            require(i + 4 <= len(stream), "Missing literal length")
            n = U32.unpack_from(stream, i)[0]
            i += 4
            require(0 < n <= len(stream) - i, "Invalid literal span")
            yield None, stream[i : i + n]
            i += n
        else:
            require(x < parts, "Invalid record partition")
            yield x, None


def inverse(data, size, kernels=None):
    require(0 < size <= MAX_GROUP and HEAD.size < len(data) <= limit(size), "Invalid grid length")
    if hasattr(kernels, "untable"):
        try:
            return kernels.untable(data, size)
        except ValueError as exc:
            raise ACAError("Invalid native table") from exc
    sep, crlf, width, parts, rows, n = HEAD.unpack_from(data)
    require(
        (bytes((sep,)) in DELIMS or (not sep and not crlf and width >= 5 and width % 2))
        and crlf <= 1
        and 2 <= width <= MAX_COLS
        and 1 <= parts <= MAX_PARTS
        and 1 <= rows <= MAX_ROWS
        and rows * width <= MAX_FIELDS
        and rows * (width + crlf) <= size
        and rows <= n <= len(data) - HEAD.size,
        "Invalid grid header",
    )
    counts = [0] * parts
    at = HEAD.size + n
    slots = data[HEAD.size : at]
    for group, _ in _slots(slots, parts):
        if group is not None:
            counts[group] += 1
    require(all(counts) and sum(counts) == rows, "Invalid partition counts")
    readers = []
    for count in counts:
        cols = []
        state = [None] * width
        for j in range(width):
            require(at + COL.size <= len(data), "Truncated column header")
            mode, arg, length = COL.unpack_from(data, at)
            at += COL.size
            require(at + length <= len(data), "Truncated column data")
            cols.append(_read_cells(mode, arg, data[at : at + length], count, state, j))
            at += length
        readers.append(cols)
    require(at == len(data), "Trailing grid data")
    out = bytearray()
    for group, literal in _slots(slots, parts):
        if group is None:
            require(len(out) + len(literal) <= size, "Long literal row")
            out += literal
            continue
        for j, col in enumerate(readers[group]):
            value = next(col)
            require(len(out) + len(value) + bool(sep) <= size, "Excess table data")
            out += value
            if sep:
                out.append(sep if j + 1 < width else 13 if crlf else 10)
        if crlf:
            require(len(out) < size, "Excess newline")
            out.append(10)
    require(len(out) == size, "Short table output")
    for cols in readers:
        for col in cols:
            require(next(col, None) is None, "Extra field")
    return bytes(out)
