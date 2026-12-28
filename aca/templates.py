"""ACA10 record and JSON templates. Operate on bytes, preserving the physical layout."""

import re
import struct
from collections import Counter
from compression import zstd
from dataclasses import dataclass

from .core import BLOCK, ACAError, require
from .structures import PAGES, PAIR

MAX_GROUP = 64 * BLOCK
MAX_LANES = 4096
MAX_SLOTS = 128
MAX_SCHEMA = 16384
MAX_ROWS = 2_000_000
SQLITE = b"SQLite format 3\0"
HEAD = struct.Struct("<cBI")
LANE = struct.Struct("<BII")
SHORT = struct.Struct("<H")
TOKEN = re.compile(rb'"(?:[^"\\]++|\\.)*+"|[{}]', re.DOTALL)
SPACE = re.compile(rb"[ \r\n\t]*+")
SERIAL = (0, 1, 2, 3, 4, 6, 8, 8, 0, 0)


def limit(size):
    return min(2 * size + 65536, 2 * MAX_GROUP)


def _varint(buf, at, stop):
    """SQLite big-endian varint with an eight-bit ninth byte."""
    value = 0
    for i in range(9):
        if at >= stop:
            raise ValueError
        v = buf[at]
        at += 1
        if i == 8:
            return value * 256 + v, at
        value = value * 128 + (v & 127)
        if v < 128:
            return value, at
    raise ValueError


def _cell(page, start, end, table, usable):
    size, pos = _varint(page, start, end)
    # Keep overflow cells, padding and freeblocks in their original byte stream.
    if size > (usable - 35 if table else (usable - 12) * 64 // 255 - 23):
        raise ValueError
    payload = _varint(page, pos, end)[1] if table else pos
    stop = payload + size
    if stop > end:
        raise ValueError
    header, i = _varint(page, payload, stop)
    body = payload + header
    if not i < body <= stop:
        raise ValueError
    fields = []
    types = []
    while i < body:
        code, after = _varint(page, i, body)
        if code in (10, 11) or len(types) >= 60:
            raise ValueError
        types.append(page[i:after])
        length = SERIAL[code] if code < 10 else (code - 12) // 2
        if length > stop - body:
            raise ValueError
        fields.append(length)
        i = after
    if sum(fields) != stop - body:
        raise ValueError
    values = [
        page[start:pos],
        page[pos:payload],
        page[payload : payload + header - sum(map(len, types))],
        *types,
    ]
    for length in fields:
        values.append(page[body : body + length])
        body += length
    return stop, (table, len(types), payload - pos), values


def records(data, width):
    """Walk local leaf cells in physical order. Invalid or partial cells stay literal."""
    if width not in PAGES:
        return
    reserved = 0
    for start in range(0, len(data) - width + 1, width):
        page = data[start : start + width]
        header = 100 if page.startswith(SQLITE) else 0
        if header:
            reserved = page[20]
        kind = page[header]
        if kind not in (10, 13):
            continue
        count = int.from_bytes(page[header + 3 : header + 5], "big")
        first = int.from_bytes(page[header + 5 : header + 7], "big") or 65536
        pos = header + 8
        usable = width - reserved
        if not count or not pos + 2 * count <= first < usable or page[header + 7] > 60:
            continue
        offsets = sorted(struct.unpack_from(f">{count}H", page, pos))
        if offsets[0] < first or offsets[-1] >= usable or len(set(offsets)) != count:
            continue
        offsets.append(usable)
        for i in range(count):
            at = offsets[i]
            try:
                end, shape, values = _cell(page, at, offsets[i + 1], kind == 13, usable)
            except ValueError:
                continue
            yield start + at, start + end, shape, values


def _object(data, start, stop):
    pos = SPACE.match(data, start + 1, stop).end()
    last = start
    literals = []
    values = []
    while pos < stop and len(values) < MAX_SLOTS:
        m = PAIR.match(data, pos, stop)
        if m is None:
            return None
        literals.append(data[last : m.start(2)])
        values.append(m[2])
        last = m.end()
        pos = SPACE.match(data, last, stop).end()
        if pos == stop:
            if len(values) < 2 or sum(map(len, literals)) + stop + 1 - last > MAX_SCHEMA:
                return None
            literals.append(data[last : stop + 1])
            return tuple(literals), values
        if data[pos] != 44:
            return None
        pos = SPACE.match(data, pos + 1, stop).end()
    return None


def objects(data, offset=0):
    """Find scalar leaf objects, including nested leaves, without reserializing JSON."""
    start = None
    for token in TOKEN.finditer(data, offset):
        c = data[token.start()]
        if c == 123:
            start = token.start()
        elif c == 125 and start is not None:
            if token.end() - start <= BLOCK:
                row = _object(data, start, token.start())
                if row:
                    yield start, token.end(), *row
            start = None


def _schemas(data, *, scan=objects, minimum=3):
    counts = Counter()
    remaining = 4 * BLOCK
    for _, _, key, _ in scan(data):
        if key not in counts:
            size = sum(map(len, key)) + len(key) * 16
            if size > remaining or len(counts) >= 8192:
                continue
            remaining -= size
        counts[key] += 1
    return {k for k, n in counts.most_common(255) if n >= minimum}


def _number(buf, n):
    while n >= 128:
        buf.append(128 | (n & 127))
        n >>= 7
    buf.append(n)


class _Lane:
    __slots__ = ("sizes", "data", "width")

    def __init__(self):
        self.sizes = bytearray()
        self.data = bytearray()
        self.width = None

    def add(self, part):
        n = len(part)
        if self.width is None:
            self.width = n
        elif self.width != n:
            self.width = 0
        _number(self.sizes, n)
        self.data.extend(part)

    def _decimal(self):
        """Only canonical unsigned JSON integer tokens can be printed from the deltas."""
        if len(self.sizes) < 16 or not self.data.isdigit():
            return None
        prev = start = 0
        body = bytearray()
        for n in self.sizes:
            if not 1 <= n <= 10 or (n > 1 and self.data[start] == 48):
                return None
            value = int(self.data[start : start + n])
            if value > 0xFFFFFFFF:
                return None
            delta = (value - prev) & 0xFFFFFFFF
            _number(body, ((delta << 1) ^ -(delta >> 31)) & 0xFFFFFFFF)
            prev = value
            start += n
        if start == len(self.data) and len(zstd.compress(body, level=3)) < len(
            zstd.compress(self.data, level=3)
        ):
            return LANE.pack(137, 0, len(body)) + body
        return None

    def dump(self, sql, numeric=False):
        if numeric and (encoded := self._decimal()) is not None:
            return encoded
        width = self.width or 0
        sizes, body = self.sizes, self.data
        if 1 <= width <= 127:
            sizes = b""
            if sql and width <= 8 and len(body) >= 256:
                # Compare the column and its big-endian modular first difference.
                def delta(n):
                    dst = bytearray()
                    previous = 0
                    mask = (1 << (width * 8)) - 1
                    for i in range(0, n, width):
                        v = int.from_bytes(body[i : i + width], "big")
                        dst.extend(((v - previous) & mask).to_bytes(width, "big"))
                        previous = v
                    return dst

                n = min(len(body), width * 2048)
                if (
                    len(zstd.compress(delta(n), level=2)) * 100
                    < len(zstd.compress(body[:n], level=2)) * 95
                ):
                    body = delta(len(body))
                    width |= 128
        else:
            width = 0
        return LANE.pack(width, len(sizes), len(body)) + sizes + body


@dataclass(slots=True)
class Layout:
    sql: bool
    size: int
    gap: _Lane
    sequence: bytearray
    tables: dict
    stats: dict
    # Keep only the edges of a uniformly separated JSON sequence. This lets
    # AC15 reuse the AC10 scan without retaining a Python object per row.
    first: int
    last: int
    lengths: tuple
    separator: bytes


def collect(data, kind, width=4096):
    if not 64 <= len(data) <= MAX_GROUP or kind not in ("sqlite", "json"):
        return None
    if kind == "sqlite":
        return collect_lanes(data, records(data, width), None)
    if choices := _schemas(data):
        return collect_lanes(data, objects(data), choices)
    return None


def collect_lanes(data, stream, choices, *, copies=None):
    sql = choices is None
    gap = _Lane()
    sequence = bytearray()
    tables = {}
    cursor = rows = covered = 0
    lanes = 1
    first = last = 0
    lengths = ()
    separator = b""
    for start, end, key, values in stream:
        if not sql and key not in choices:
            continue
        new = key not in tables
        if new:
            if (
                len(tables) >= (254 if copies is not None else 255)
                or lanes + len(values) > MAX_LANES
            ):
                continue
            literals = (b"",) * (len(values) + 1) if sql else key
            tables[key] = (len(tables) + 1, literals, [_Lane() for _ in values])
            lanes += len(values)
        if not sql:
            if not rows:
                first = start
            elif rows == 1 and 0 < start - cursor <= 128:
                separator = data[cursor:start]
            elif separator and (
                start - cursor != len(separator) or not data.startswith(separator, cursor)
            ):
                separator = b""
            last, last_values = start, values
        if start > cursor:
            gap.add(data[cursor:start])
            sequence.append(0)
        number, _, columns = tables[key]
        if copies is not None and copies.record(start, end, rows, len(values), new):
            sequence.append(255)
        else:
            sequence.append(number)
            for col, part in zip(columns, values, strict=True):
                col.add(part)
        covered += end - start
        cursor = end
        rows += 1
        if rows >= MAX_ROWS:
            break
    if rows < 3 or covered * 20 < len(data):
        return None
    if cursor < len(data):
        sequence.append(0)
        gap.add(data[cursor:])
    if copies is not None and copies.ids:
        separator = b""
    if separator:
        lengths = tuple(map(len, last_values))
    stats = dict(rows=rows, templates=len(tables), covered_bytes=covered)
    return Layout(sql, len(data), gap, sequence, tables, stats, first, last, lengths, separator)


def encode(layout, writer=None, *, spans=None):
    sql, gap, sequence, tables = layout.sql, layout.gap, layout.sequence, layout.tables
    out = bytearray(HEAD.pack(b"R" if sql else b"J", len(tables), len(sequence)))
    out.extend(sequence)
    out.extend(gap.dump(False))
    for _, literals, columns in tables.values():
        out.append(len(columns))
        for i, part in enumerate(literals):
            out.extend(SHORT.pack(len(part)))
            out.extend(part)
            if i < len(columns):
                col = columns[i]
                start = len(out)
                out.extend(writer(col) if writer else col.dump(sql, numeric=not sql))
                if spans is not None:
                    spans[col] = start, len(out)
    if len(out) > limit(layout.size):
        return None
    return bytes(out), layout.stats.copy()


def transform(data, kind, width=4096):
    if layout := collect(data, kind, width):
        return encode(layout)
    return None


def inverse(data, size, kernels=None, *, dictionaries=False, decimals=False, grids=False):
    require(0 < size <= MAX_GROUP and HEAD.size <= len(data) <= limit(size), "Bad template bounds")
    method = (
        "ungrids"
        if grids
        else "undecimals"
        if decimals
        else "unvalues"
        if dictionaries
        else "untemplate"
    )
    decoder = getattr(kernels, method, None)
    if decoder is not None:
        try:
            return decoder(data, size)
        except ValueError as exc:
            raise ACAError("Invalid template stream") from exc
    kind, n, length = HEAD.unpack_from(data)
    require(
        (kind == b"G" and n <= 254 if grids else kind in (b"R", b"J"))
        and n
        and 0 < length <= min(size, 2 * MAX_ROWS + 1),
        "Bad template header",
    )
    pos = HEAD.size
    buf = memoryview(data)

    def take(amount):
        nonlocal pos
        at = pos
        pos += amount
        require(pos <= len(data), "Truncated template stream")
        return buf[at:pos]

    def literal():
        return take(SHORT.unpack(take(2))[0])

    lanes = []
    words = 0

    def lane():
        nonlocal words
        mode, s, b = LANE.unpack(take(LANE.size))
        if (grids and mode in (141, 142)) or (decimals and mode == 141):
            from .decimals import Reader as DecimalReader

            require(lanes and len(lanes) < MAX_LANES, "Unexpected decimal column")
            lanes.append(
                [mode, None, None, 0, 0, DecimalReader(take(s), take(b), grid=mode == 142)]
            )
            return lanes[-1]
        if (dictionaries or decimals or grids) and 138 <= mode <= 140:
            from .values import Reader

            require(lanes and len(lanes) < MAX_LANES, "Unexpected dictionary column")
            reader = Reader(mode, take(s), take(b), words)
            words += reader.count
            lanes.append([mode, None, None, 0, 0, reader])
            return lanes[-1]
        require(
            len(lanes) < MAX_LANES
            and (mode == 0 or (not s and (mode < 128 or 129 <= mode <= 137))),
            "Bad template lane",
        )
        lanes.append([mode, take(s), take(b), 0, 0, 0])
        return lanes[-1]

    seq = take(length)
    copies = None
    if grids:
        from .grids import CopyReader

        copies = CopyReader.read(seq, take)
    gap = lane()
    table = []
    for _ in range(n):
        count = take(1)[0]
        require(1 <= count <= MAX_SLOTS, "Invalid template count")
        table.append(([(literal(), lane()) for _ in range(count)], literal()))
    require(pos == len(data), "Trailing template data")
    if grids:
        require(copies or any(c[0] == 142 for c in lanes), "Missing grid column or row references")
    elif decimals:
        require(kind == b"J" and any(c[0] == 141 for c in lanes), "Missing decimal column")
    elif dictionaries:
        require(kind == b"J" and words, "Missing JSON dictionary")
    out = bytearray()

    def put(part):
        require(len(part) <= size - len(out), "Template output overflow")
        out.extend(part)

    def extract(entry):
        mode, sizes, body, j, k, prev = entry
        if mode >= 138:
            put(prev.read())
            return
        if mode == 137:
            code = 0
            for shift in (0, 7, 14, 21, 28):
                require(k < len(body), "Missing numeric delta")
                value = body[k]
                k += 1
                require(shift < 28 or value < 16, "Invalid numeric delta")
                code |= (value & 127) << shift
                if value < 128:
                    break
            new = (prev + ((code >> 1) ^ -(code & 1))) & 0xFFFFFFFF
            put(str(new).encode("ascii"))
            entry[4:] = [k, new]
            return
        width = mode & 127
        if not width:
            for shift in (0, 7, 14, 21):
                require(j < len(sizes), "Missing column length")
                c = sizes[j]
                j += 1
                width |= (c & 127) << shift
                if c < 128:
                    break
            else:
                raise ACAError("Oversized column length")
            entry[3] = j
        require(width <= len(body) - k, "Short column")
        value = body[k : k + width]
        if mode & 128:
            v = (prev + int.from_bytes(value, "big")) & ((1 << (8 * width)) - 1)
            value = v.to_bytes(width, "big")
            entry[5] = v
        put(value)
        entry[4] = k + width

    used = set()
    for number in seq:
        before = len(out)
        if copies is not None and number == 255:
            start, count = copies.next()
            require(count <= size - len(out), "Row copy overflow")
            out.extend(out[start : start + count])
        elif number:
            require(number <= n, "Invalid template index")
            used.add(number)
            parts, tail = table[number - 1]
            for part, col in parts:
                put(part)
                extract(col)
            put(tail)
            if copies is not None:
                copies.remember(before, len(out))
        else:
            extract(gap)
        require(len(out) > before, "Empty template event")
    require(
        len(out) == size
        and (copies is None or copies.done())
        and len(used) == n
        and all(
            v.done() if mode >= 138 else j == len(s) and k == len(b)
            for mode, s, b, j, k, v in lanes
        ),
        "Unused template content",
    )
    return bytes(out)
