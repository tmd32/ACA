"""AC16 exact decimal columns. Arithmetic uses only bounded signed integers."""

import re
import struct
from array import array

from . import templates as T
from . import values as V
from .core import ACAError, require

MAX_GROUP = T.MAX_GROUP
limit = T.limit
MAX = 10**18 - 1
HEAD = struct.Struct("<IBBBII")
SUFFIX, QUOTED, NEG_ZERO = 32, 64, 128
EXPONENT = re.compile(rb"[eE][+-]?[0-9]{1,9}")
DIGITS = re.compile(rb"(-?)(0|[1-9][0-9]*)(?:\.([0-9]+))?(" + EXPONENT.pattern + rb")?\Z")
POW = tuple(10**i for i in range(18))
NULL, RAW = 254, 255
PLAIN, DELTA = 0, 16
TEST = 768


# The scale byte selects an integer predictor, never a host float conversion.
# Small corrections use units of the binary grid. Larger errors use the
# original decimal units, keeping arbitrary mismatches exact.
DIRECT, TO_BINARY, VIA_DECIMAL = 32, 64, 96
STEP, LAST, EDGE = 1 << 23, 33, 32


def _valid(scale):
    return (
        scale <= 17
        or scale == DIRECT
        or TO_BINARY <= scale <= TO_BINARY + 9
        or VIA_DECIMAL <= scale <= VIA_DECIMAL + 9
    )


def _round(x, unit):
    """Round to nearest, resolving an exact half toward positive infinity."""
    return (x + unit // 2) // unit


def _rank(x, unit):
    """Continuous signed rank at 24 bits of precision, clamped below 2**-10."""
    if not x:
        return 0
    mag = abs(x)
    e = mag.bit_length() - unit.bit_length()
    e += mag << max(0, -e) >= unit << max(0, e)
    v = min(LAST, 24 - e)
    if v < 0:
        return None
    n = _round(x << v, unit)
    if abs(n) == 2 * STEP:
        if not v:
            return None
        n //= 2
        v -= 1
    bias = (LAST - v) * STEP
    return n - bias if n < 0 else n + bias


def _point(scale, head):
    """Return the predicted numerator and power-of-two denominator exponent."""
    if TO_BINARY <= scale < VIA_DECIMAL:
        r = _rank(head, POW[scale - TO_BINARY])
        if r is None:
            return None
    else:
        r = head
    band = max(0, (abs(r) >> 23) - 1)
    if band > LAST:
        return None
    v = LAST - band
    n = r + band * STEP if r < 0 else r - band * STEP
    if scale >= VIA_DECIMAL:
        unit = POW[scale - VIA_DECIMAL]
        first = _round(n * unit, 1 << v)
        n, v = _round(first << (v + 29), unit), v + 29
    return n, v


def _reconstruct(scale, places, head, diff, shift=0):
    if shift:
        if places >= scale:
            return _round(head * POW[places - scale], 1 << shift) + diff
        return _round(head, POW[scale - places] << shift) + diff
    if scale <= 17:
        unit = POW[abs(places - scale)]
        if places >= scale:
            require(-(unit // 2) <= diff <= (unit - 1) // 2, "Invalid decimal remainder")
            return head * unit + diff
        require(not diff and not head % unit, "Inexact decimal prediction")
        return head // unit
    pred = _point(scale, head)
    require(pred is not None, "Invalid binary grid")
    n, v = pred
    if scale != DIRECT:
        if -EDGE <= diff < EDGE:
            n += diff
            diff = 0
        else:
            diff += EDGE if diff < 0 else -EDGE
    return _round(n * POW[places], 1 << v) + diff


def _binary(scale, m, d):
    unit = POW[d]
    if scale == DIRECT:
        head = _rank(m, unit)
    else:
        coarse = POW[scale & 31]
        head = _round(m * coarse, unit)
        if scale >= VIA_DECIMAL:
            head = _rank(head, coarse)
    if head is None or abs(head) > MAX:
        return None
    pred = _point(scale, head)
    if pred is None:
        return None
    n, v = pred
    if scale != DIRECT:
        closest = _round(m << v, unit)
        offset = closest - n
        if -EDGE <= offset < EDGE and _round(closest * unit, 1 << v) == m:
            return head, offset
    diff = m - _round(n * unit, 1 << v)
    if scale != DIRECT:
        diff += -EDGE if diff < 0 else EDGE
    if abs(diff) <= MAX:
        return head, diff
    return None


def inverse(data, size, kernels=None):
    return T.inverse(data, size, kernels, decimals=True)


class _Vector:
    __slots__ = ("delta", "mode", "plane", "rows", "at", "number", "data", "last")

    def __init__(self, mode, body, n):
        self.delta, self.mode = mode & DELTA, mode & 15
        require(mode < 32 and self.mode <= 12 and mode != DELTA, "Invalid decimal vector")
        self.rows, self.number, self.last = n, 0, 0
        self.data = body
        self.plane = 0 if self.mode < 2 else self.mode - (1 if self.mode < 10 else 9)
        self.at = self.plane * n
        if self.mode == 1 or self.mode >= 10:
            require(self.at <= len(body), "Short decimal vector")
        else:
            require(self.at == len(body), "Invalid decimal vector length")

    def number_at(self):
        value = 0
        for shift in range(0, 63, 7):
            require(self.at < len(self.data), "Truncated decimal code")
            c = self.data[self.at]
            self.at += 1
            require(not shift or c, "Nonminimal decimal code")
            value |= (c & 127) << shift
            if c < 128:
                return value
        raise ACAError("Oversized decimal code")

    def next(self):
        i = self.number
        require(i < self.rows, "Missing decimal value")
        self.number += 1
        if self.mode == 0:
            return 0
        if self.mode == 1:
            code = self.number_at()
        else:
            code = 0
            for plane in range(self.plane):
                code |= self.data[i + self.rows * plane] << (8 * plane)
            if self.mode >= 10 and code == (1 << (8 * self.plane)) - 1:
                code += self.number_at()
        require(code <= 4 * MAX, "Decimal code overflow")
        value = (code >> 1) ^ -(code & 1)
        if self.delta:
            value += self.last
        require(-MAX <= value <= MAX, "Decimal predictor overflow")
        self.last = value
        return value

    def done(self):
        return self.number == self.rows and self.at == len(self.data)


class Reader:
    __slots__ = ("scale", "shape", "extra", "at", "pos", "coarse", "residual", "precision", "shift")

    def __init__(self, metadata, body, *, grid=False):
        require(len(metadata) >= HEAD.size, "Short decimal header")
        count, scale, a, b, n, m = HEAD.unpack_from(metadata)
        require(
            0 < count <= T.MAX_ROWS
            and _valid(scale)
            and n + m == len(body)
            and len(metadata) >= HEAD.size + count,
            "Bad decimal dimensions",
        )
        start = HEAD.size
        self.precision = self.shift = 0
        if grid:
            start += 2
            require(len(metadata) >= start + count, "Short grid metadata")
            self.precision, self.shift = metadata[HEAD.size : start]
            require(
                (self.precision or self.shift)
                and self.precision <= 18
                and (not self.shift or (self.shift <= 30 and scale <= 9)),
                "Invalid grid dimensions",
            )
        self.shape = metadata[start : start + count]
        self.extra = metadata[start + count :]
        self.at = self.pos = 0
        self.scale = scale
        numbers = sum(tag < NULL for tag in self.shape)
        require(numbers > 0, "Missing decimal values")
        self.coarse = _Vector(a, body[:n], numbers)
        self.residual = _Vector(b, body[n:], numbers)

    def read(self):
        require(self.at < len(self.shape), "Missing decimal shape")
        tag = self.shape[self.at]
        self.at += 1
        if tag == NULL:
            return b"null"
        if tag == RAW:
            require(self.pos + 2 <= len(self.extra), "Missing decimal literal")
            size = T.SHORT.unpack_from(self.extra, self.pos)[0]
            offset = self.pos + 2
            self.pos = offset + size
            require(size and self.pos <= len(self.extra), "Invalid decimal literal")
            return self.extra[offset : self.pos]
        places = tag & 31
        trim = self.precision and not places
        if self.precision:
            places = (places or self.precision) - 1
        require(places <= 17, "Invalid decimal precision")
        head = self.coarse.next()
        diff = self.residual.next()
        value = _reconstruct(self.scale, places, head, diff, self.shift)
        require(
            -MAX <= value <= MAX and (not tag & NEG_ZERO or not value), "Invalid decimal magnitude"
        )
        if trim:
            while places and not value % 10:
                value //= 10
                places -= 1
        digits = str(abs(value)).encode("ascii")
        if places:
            digits = digits.rjust(places + 1, b"0")
            digits = digits[:-places] + b"." + digits[-places:]
        if value < 0 or tag & NEG_ZERO:
            digits = b"-" + digits
        if tag & SUFFIX:
            require(self.pos < len(self.extra), "Missing decimal exponent")
            n = self.extra[self.pos]
            start = self.pos + 1
            self.pos = start + n
            suffix = self.extra[start : self.pos]
            require(
                self.pos <= len(self.extra) and EXPONENT.fullmatch(suffix),
                "Invalid decimal exponent",
            )
            digits += suffix
        return b'"' + digits + b'"' if tag & QUOTED else digits

    def done(self):
        return (
            self.at == len(self.shape)
            and self.pos == len(self.extra)
            and self.coarse.done()
            and self.residual.done()
        )


def _fields(col):
    start = length = shift = 0
    src = memoryview(col.data)
    for c in col.sizes:
        length |= (c & 127) << shift
        if c < 128:
            yield src[start : start + length]
            start += length
            length = shift = 0
        else:
            shift += 7


def _parse(col):
    marks = col.data.count(46) + col.data.count(69) + col.data.count(101)
    if len(col.data) < 512 or marks < 48 or 8 * marks < len(col.sizes):
        return None
    shape, places = bytearray(), bytearray()
    numbers = array("q")
    exponents = 0
    for t in _fields(col):
        quoted = len(t) >= 2 and t[0] == t[-1] == 34
        core = t[1:-1] if quoted else t
        if len(core) <= 31 and (m := DIGITS.fullmatch(core)) and len(m[2]) + len(m[3] or b"") <= 18:
            fraction = m[3] or b""
            num = int(m[2] + fraction)
            d = len(fraction)
            tag = d | (NEG_ZERO if m[1] and not num else 0)
            if quoted:
                tag |= QUOTED
            if m[4]:
                tag |= SUFFIX
                exponents += 1
            shape.append(tag)
            numbers.append(-num if m[1] else num)
            places.append(d)
        elif t == b"null":
            shape.append(NULL)
        elif 0 < len(t) <= 65535:
            shape.append(RAW)
            if len(shape) >= 128 and len(numbers) * 4 < len(shape):
                return None
        else:
            return None
    if len(numbers) >= 128 and len(numbers) * 4 >= 3 * len(shape) and (max(places) or exponents):
        return shape, places, numbers
    return None


def _axes(p, places, numbers):
    coarse = array("q")
    residual = array("q")
    spill = array("I")
    allowance = max(4, len(numbers) // 16)
    for i, (d, m) in enumerate(zip(places, numbers, strict=True)):
        if p > 17:
            pair = _binary(p, m, d)
            if pair is not None:
                coarse.append(pair[0])
                residual.append(pair[1])
                continue
        elif d >= p:
            unit = POW[d - p]
            head = _round(m, unit)
            coarse.append(head)
            residual.append(m - head * unit)
            continue
        else:
            head = m * POW[p - d]
            if -MAX <= head <= MAX:
                coarse.append(head)
                residual.append(0)
                continue
        if len(spill) >= allowance:
            return None
        spill.append(i)
    return coarse, residual, spill


def _book(col, shape, spill):
    if not spill and RAW not in shape and not any(v < NULL and v & SUFFIX for v in shape):
        return shape
    book = shape.copy()
    numbers = 0
    rejected = iter(spill)
    target = next(rejected, None)
    for i, t in enumerate(_fields(col)):
        if shape[i] < NULL:
            if numbers == target:
                book[i] = RAW
                target = next(rejected, None)
            numbers += 1
        if book[i] == RAW:
            book.extend(T.SHORT.pack(len(t)))
            book.extend(t)
        elif book[i] < NULL and book[i] & SUFFIX:
            core = t[1:-1] if book[i] & QUOTED else t
            suffix = DIGITS.fullmatch(core)[4]
            book.append(len(suffix))
            book.extend(suffix)
    return book


def _planes(codes, width):
    import sys

    if codes.itemsize != 8:
        return b"".join(bytes((x >> (8 * i)) & 255 for x in codes) for i in range(width))
    body = codes.tobytes()
    start = 0 if sys.byteorder == "little" else 7
    step = 1 if start == 0 else -1
    return b"".join(body[start + i * step :: 8] for i in range(width))


def _vectors(values, quick):
    if min(values) == max(values) == 0:
        yield 0, b""
        return
    for flag in (PLAIN, DELTA):
        codes = array("Q")
        prev = 0
        for x in values:
            v = x - prev
            codes.append((v << 1) ^ (v >> 63))
            if flag:
                prev = x
        maximum = max(codes)
        width = (maximum.bit_length() + 7) // 8
        yield flag + 1 + width, _planes(codes, width)
        if width == 1:
            continue
        buf = bytearray()
        for v in codes:
            T._number(buf, v)
        yield flag + 1, buf
        if quick:
            continue
        for w in range(1, min(width, 4)):
            cap = (1 << (8 * w)) - 1
            extra = bytearray()
            for code in codes:
                if code >= cap:
                    T._number(extra, code - cap)
            if len(extra) * 2 <= len(codes):
                lo = array("Q", (min(code, cap) for code in codes))
                yield flag + 9 + w, _planes(lo, w) + extra


def _vector(values, quick=False):
    return min((V._cost(data), mode, data) for mode, data in _vectors(values, quick))


def _selection(places, numbers):
    n = len(numbers)
    count = min(TEST, n) // 4
    starts = ((n - count) * i // 3 for i in range(4))
    ds = bytearray()
    xs = array("q")
    for a in starts:
        ds.extend(places[a : a + count])
        xs.extend(numbers[a : a + count])
    scores = []
    upper = max(ds)
    options = [*range(upper + 1), DIRECT]
    if upper >= 5:
        for base in (TO_BINARY, VIA_DECIMAL):
            options.extend(base + i for i in range(min(upper, 9) + 1))
    for p in options:
        if pair := _axes(p, ds, xs):
            first, second, skip = pair
            cost = _vector(first, True)[0] + _vector(second, True)[0] + 16 * len(skip)
            scores.append((cost, p))
    return sorted(scores)


def _encode_column(col, base, parsed):
    shape, places, numbers = parsed
    best = base
    ceiling = V._cost(base) - 24
    chosen = None
    for _, p in _selection(places, numbers)[:2]:
        parts = _axes(p, places, numbers)
        if not parts:
            continue
        first, second, spill = parts
        _, a, x = _vector(first)
        _, b, y = _vector(second)
        header = HEAD.pack(len(shape), p, a, b, len(x), len(y))
        book = _book(col, shape, spill)
        body = V._lane(141, header + book, x + y)
        size = V._cost(body)
        if size < ceiling:
            ceiling = size
            best = body
            chosen = (p, len(first))
    return best, chosen


class _Writer:
    encode_column = staticmethod(_encode_column)

    def __init__(self, dictionaries):
        self.tokens = V._Writer() if dictionaries else None
        self.columns = self.fields = 0

    def __call__(self, col):
        if self.tokens:
            w = self.tokens
            prior = w.columns, w.words, w.fields
            base = w(col)
        else:
            base = col.dump(False, numeric=True)
        parsed = _parse(col)
        if not parsed:
            return base
        chosen, stats = self.encode_column(col, base, parsed)
        if stats:
            if self.tokens:
                w.columns, w.words, w.fields = prior
            self.columns += 1
            self.fields += stats[1]
        return chosen


class EncodedColumns:
    """Optional snapshot for comparing an AC17 candidate in the same group."""

    __slots__ = ("layout", "lanes")

    def __init__(self):
        self.layout = self.lanes = None

    def record(self, layout, spans, body):
        self.layout = layout
        view = memoryview(body)
        self.lanes = {col: view[a:b] for col, (a, b) in spans.items()}


def _encode(data, layout, dictionaries, saved=None):
    if not layout or layout.sql or layout.stats["rows"] < 128:
        return None
    V._fold(data, layout)
    writer = _Writer(dictionaries)
    spans = {} if saved is not None else None
    result = T.encode(layout, writer, spans=spans)
    if not result or not writer.columns:
        return None
    body, stats = result
    if saved is not None:
        saved.record(layout, spans, body)
    stats.update(decimal_columns=writer.columns, decimal_tokens=writer.fields)
    if writer.tokens and writer.tokens.words:
        w = writer.tokens
        stats.update(value_columns=w.columns, dictionary_entries=w.words, coded_tokens=w.fields)
    return body, stats


# Array rows may mix quoted string keys, numbers, booleans and null. These
# patterns only partition the original bytes. Strings are never unescaped.
_BRACKET = re.compile(rb'"(?:[^"\\]++|\\.)*+"|[\[\]]', re.DOTALL)
_ATOM = re.compile(rb'"(?:[^"\\]++|\\.)*+"|true|false|null|' + V._NUMBER.pattern, re.DOTALL)
_FLAT = re.compile(
    rb"(?<=[\[, \r\t\n])("
    + V._NUMBER.pattern
    + rb'|"'
    + V._NUMBER.pattern
    + rb'"|null)([ \r\t\n]{0,16}+,[ \r\t\n]{0,16}+)(?=[0-9n"\-])'
)


def _array(data, start, stop):
    pos = T.SPACE.match(data, start + 1, stop).end()
    last = start
    parts, tokens = [], []
    while pos < stop and len(tokens) < T.MAX_SLOTS:
        item = _ATOM.match(data, pos, stop)
        if item is None:
            return None
        parts.append(data[last:pos])
        tokens.append(item[0])
        last = item.end()
        pos = T.SPACE.match(data, last, stop).end()
        if pos == stop:
            if len(tokens) < 2 or sum(map(len, parts)) + stop + 1 - last > T.MAX_SCHEMA:
                return None
            parts.append(data[last : stop + 1])
            return tuple(parts), tokens
        if data[pos] != 44:
            return None
        pos = T.SPACE.match(data, pos + 1, stop).end()
    return None


def _arrays(data):
    start = None
    for item in _BRACKET.finditer(data):
        mark = data[item.start()]
        if mark == 91:
            start = item.start()
        elif mark == 93 and start is not None:
            if item.end() - start <= T.BLOCK and (row := _array(data, start, item.start())):
                yield start, item.end(), *row
            start = None


def _series(data):
    # A long flat vector has no short repeated row shape. Fold each separator
    # into the single-number schema and leave its final value in the gap.
    for i, item in enumerate(_FLAT.finditer(data)):
        if i >= T.MAX_ROWS:
            return
        if item.end() - item.start() <= 65535:
            yield item.start(), item.end(), (b"", item[2]), (item[1],)


def prepare(data, layout, dictionaries=True, *, saved=None):
    if not 64 <= len(data) <= MAX_GROUP or not plausible(data):
        return None
    best = _encode(data, layout, dictionaries, saved)
    coverage = layout.stats["covered_bytes"] if layout else 0
    for scan, label in (
        (V._members, "member_layout"),
        (_arrays, "array_layout"),
        (_series, "vector_layout"),
    ):
        if coverage * 4 >= len(data) * 3 and (best or scan is not V._members):
            break
        keys = T._schemas(data, scan=scan, minimum=128)
        if not keys:
            continue
        groups = T.collect_lanes(data, scan(data), keys)
        if not groups:
            continue
        coverage = max(coverage, groups.stats["covered_bytes"])
        candidate = EncodedColumns() if saved is not None else None
        other = _encode(data, groups, dictionaries, candidate)
        if other and (not best or V._cost(other[0]) < V._cost(best[0])):
            other[1][label] = 1
            best = other
            if candidate is not None:
                saved.layout, saved.lanes = candidate.layout, candidate.lanes
        del groups, candidate
    return best


def transform(data, layout=None, *, dictionaries=True):
    return prepare(data, layout or T.collect(data, "json"), dictionaries)


def plausible(data):
    """Avoid building JSON templates for texts, version strings and isolated floats."""
    if data.count(b".") + data.count(b"e") + data.count(b"E") < 48:
        return False
    hits = re.finditer(rb"[0-9](?:\.|[eE][+-]?)[0-9]", data)
    return any(i == 47 for i, _ in enumerate(hits))


def probe(data, table=None, tokens=None, *, dictionaries=True):
    """Charge complete frame overhead and require a margin over earlier JSON lanes."""
    from . import rules

    sample = data[: 192 * 1024]
    if not plausible(sample):
        return None
    layout = T.collect(sample, "json")
    ceiling = V._cost(sample)
    if table:
        key = "table_bytes" if table["selected"] else "control_bytes"
        ceiling = min(ceiling, table[key])
    if tokens:
        ceiling = min(ceiling, tokens["values_bytes"], tokens["control_bytes"])
    if layout and (plain := T.encode(layout)):
        ceiling = min(ceiling, V._cost(plain[0]))
    trial = prepare(sample, layout, dictionaries)
    if not trial:
        return None
    body, stats = trial
    require(inverse(body, len(sample), rules.kernels) == sample, "Invalid decimal probe")
    size = V._cost(body)
    return dict(
        sample_bytes=len(sample),
        control_bytes=ceiling,
        decimals_bytes=size,
        decimal_columns=stats["decimal_columns"],
        decimal_tokens=stats["decimal_tokens"],
        selected=size + max(48, ceiling // 50) < ceiling,
    )
