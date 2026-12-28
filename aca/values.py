"""AC15 preserves exact JSON lexemes in bounded, per-column dictionaries."""

import re
import struct
import sys
from array import array
from compression import zstd

from . import rules
from . import templates as T
from .core import BLOCK, require
from .structures import PAIR

MAX_GROUP = T.MAX_GROUP
limit = T.limit
MAX_WORDS = 262144
MAX_TOKEN = 65535
HEAD = struct.Struct("<HI")
BYTE, WORD, ESCAPE = 138, 139, 140


def inverse(data, size, kernels=None):
    return T.inverse(data, size, kernels, dictionaries=True)


class Reader:
    """Validate all lengths before indexing. Keep one offset per word, never per row."""

    __slots__ = ("count", "rows", "mode", "tokens", "offsets", "body", "cursor", "spills", "used")

    def __init__(self, mode, book, body, prior):
        require(len(book) >= HEAD.size, "Short token dictionary")
        count, rows = HEAD.unpack_from(book)
        extra = len(body) - rows
        require(
            0 < count <= rows <= T.MAX_ROWS
            and count + prior <= MAX_WORDS
            and (mode == BYTE) == (count <= 256)
            and (
                (mode == BYTE and extra == 0)
                or (mode == WORD and extra == rows)
                or (mode == ESCAPE and 0 <= extra <= rows * 2 and extra % 2 == 0)
            ),
            "Invalid token dictionary bounds",
        )
        at = HEAD.size
        offsets = array("I", [0])
        total = 0
        for _ in range(count):
            length = 0
            for shift in (0, 7, 14):
                require(at < len(book), "Missing token length")
                b = book[at]
                at += 1
                require(b and (shift != 14 or b <= 3), "Invalid token length")
                length |= (b & 127) << shift
                if b < 128:
                    break
            total += length
            require(total <= len(book) - at, "Short token table")
            offsets.append(total)
        require(total == len(book) - at, "Unused token bytes")
        self.count, self.rows, self.mode = count, rows, mode
        self.tokens, self.offsets, self.body = book[at:], offsets, body
        self.cursor = self.used = 0
        self.spills = extra // 2 if mode == ESCAPE else 0

    def read(self):
        i, body = self.cursor, self.body
        require(i < self.rows, "Missing token code")
        self.cursor += 1
        code = body[i]
        if self.mode == WORD:
            code += body[self.rows + i] << 8
        elif self.mode == ESCAPE and code == 255:
            require(self.used < self.spills, "Missing token escape")
            j = self.rows + self.used
            self.used += 1
            code += body[j] + (body[j + self.spills] << 8)
        require(code < self.count, "Invalid token code")
        return self.tokens[self.offsets[code] : self.offsets[code + 1]]

    def done(self):
        return self.cursor == self.rows and self.used == self.spills


def _planes(codes):
    # array('H') is a native unsigned short. The wire has an explicit low plane.
    if codes.itemsize != 2:
        return bytes(x & 255 for x in codes) + bytes(x >> 8 for x in codes)
    buf = codes.tobytes()
    lo = 0 if sys.byteorder == "little" else 1
    return buf[lo::2] + buf[1 - lo :: 2]


def _index(col, capacity):
    """Stop early on identifier-like columns and excessively large vocabularies."""
    ids, counts = {}, []
    codes = array("H")
    start = length = shift = 0
    for c in col.sizes:
        length |= (c & 127) << shift
        if c >= 128:
            shift += 7
            continue
        if not 0 < length <= MAX_TOKEN:
            return None
        token = bytes(col.data[start : start + length])
        index = ids.get(token)
        if index is None:
            if len(ids) >= capacity:
                return None
            index = ids[token] = len(ids)
            counts.append(0)
        counts[index] += 1
        codes.append(index)
        start += length
        length = shift = 0
    if len(ids) * 2 > len(codes):
        return None
    return list(ids), counts, codes


def _lane(mode, book, body):
    return T.LANE.pack(mode, len(book), len(body)) + book + body


def _candidates(tokens, counts, codes):
    size = len(tokens)
    order = range(size)
    orders = (
        sorted(order, key=counts.__getitem__, reverse=True),
        order,
        sorted(order, key=tokens.__getitem__),
    )
    visited = set()
    for permutation in orders:
        key = tuple(permutation)
        if key in visited:
            continue
        visited.add(key)
        index = [0] * size
        book = bytearray(HEAD.pack(size, len(codes)))
        for i, old in enumerate(permutation):
            T._number(book, len(tokens[old]))
            index[old] = i
        for old in permutation:
            book.extend(tokens[old])
        if size <= 256:
            yield _lane(BYTE, book, bytes(index[x] for x in codes))
            continue
        ranks = codes if permutation is order else array("H", (index[x] for x in codes))
        yield _lane(WORD, book, _planes(ranks))
        overflow = array("H")
        body = bytearray()
        for code in ranks:
            if code >= 255:
                overflow.append(code - 255)
                code = 255
            body.append(code)
        body.extend(_planes(overflow))
        yield _lane(ESCAPE, book, body)


def _cost(buf):
    return len(zstd.compress(buf, level=6))


class _Writer:
    def __init__(self):
        self.words = self.fields = self.columns = 0

    def __call__(self, col):
        base = col.dump(False, numeric=True)
        capacity = min(MAX_WORDS - self.words, 65535)
        if not capacity or len(col.sizes) < 128 or len(col.data) < 256:
            return base
        found = _index(col, capacity)
        if not found:
            return base
        best = base
        limit = _cost(base) - 15
        for candidate in _candidates(*found):
            size = _cost(candidate)
            if size < limit:
                best, limit = candidate, size
        if best is not base:
            self.columns += 1
            self.words += len(found[0])
            self.fields += len(found[2])
        return best


def _fold(data, layout):
    """Move a repeated inter-object separator into the template tail.

    The last object lacks that separator. Leave its entire byte range in
    the last literal gap. The caller gives up this layout after serialization.
    """
    if len(layout.tables) != 1 or not layout.separator or layout.stats["rows"] < 129:
        return
    key, (number, literals, columns) = next(iter(layout.tables.items()))
    for col, n in zip(columns, layout.lengths, strict=True):
        # JSON tokens are nonempty and lengths are unsigned LEB128.
        del col.data[-n:]
        del col.sizes[-((n.bit_length() + 6) // 7) :]
    layout.gap = T._Lane()
    layout.sequence = bytearray()
    if layout.first:
        layout.gap.add(data[: layout.first])
        layout.sequence.append(0)
    rows = layout.stats["rows"] - 1
    layout.sequence.extend(bytes([number]) * rows)
    layout.sequence.append(0)
    layout.gap.add(data[layout.last :])
    layout.tables[key] = (number, (*literals[:-1], literals[-1] + layout.separator), columns)
    layout.stats.update(rows=rows, covered_bytes=layout.last - layout.first)
    # The decimal and dictionary writers may visit the same object layout.
    layout.separator = b""


def _encode(data, layout):
    if not layout or layout.sql or layout.stats["rows"] < 128:
        return None
    _fold(data, layout)
    writer = _Writer()
    result = T.encode(layout, writer)
    if not writer.words or not result:
        return None
    body, stats = result
    stats.update(
        value_columns=writer.columns, dictionary_entries=writer.words, coded_tokens=writer.fields
    )
    return body, stats


# These expressions only partition bytes. Even a match in malformed input
# must be reconstructed exactly, including every gap and duplicate name.
_MEMBERS = re.compile(PAIR.pattern + rb"|(\[[ \t\r\n.0-9eE+,\-]{3,1024}+\])")
_NUMBER = re.compile(rb"-?[0-9]++(?:\.[0-9]++)?(?:[eE][+-]?[0-9]++)?")
_COMMA = re.compile(rb",[ \t\r\n]{0,16}+")


def _members(data):
    """Match common fields across unrelated objects and short numeric arrays."""
    for i, match in enumerate(_MEMBERS.finditer(data)):
        if i >= T.MAX_ROWS:
            return
        start, stop = match.span()
        if stop - start > BLOCK:
            continue
        if match.start(2) != -1:
            parts = [data[start : match.start(2)]]
            tokens = [match[2]]
            last = stop
        else:
            parts, tokens, last = [], [], start
            for item in _NUMBER.finditer(data, start, stop):
                parts.append(data[last : item.start()])
                tokens.append(item[0])
                last = item.end()
                if len(tokens) > 16:
                    break
            if not 2 <= len(tokens) <= 16:
                continue
        if comma := _COMMA.match(data, stop):
            stop = comma.end()
        parts.append(data[last:stop])
        yield start, stop, tuple(parts), tokens


def prepare(data, layout):
    """Consume a shared AC10 scan. Try individual keys if whole objects miss."""
    if not 64 <= len(data) <= MAX_GROUP:
        return None
    best = _encode(data, layout)
    if best and best[1]["covered_bytes"] * 4 >= len(data) * 3:
        return best
    keys = T._schemas(data, scan=_members, minimum=128)
    if keys:
        groups = T.collect_lanes(data, _members(data), keys)
        other = _encode(data, groups)
        if other and (not best or _cost(other[0]) < _cost(best[0])):
            other[1]["member_layout"] = 1
            return other
    return best


def transform(data, layout=None):
    return prepare(data, layout or T.collect(data, "json"))


def probe(data, table=None):
    """Charge the whole sampled frame before changing the archive version."""
    sample = data[: 192 * 1024]
    layout = T.collect(sample, "json")
    ceiling = _cost(sample)
    if table:
        key = "table_bytes" if table["selected"] else "control_bytes"
        ceiling = min(ceiling, table[key])
    if layout and (ordinary := T.encode(layout)):
        ceiling = min(ceiling, _cost(ordinary[0]))
    trial = prepare(sample, layout)
    if not trial:
        return None
    body, stats = trial
    require(inverse(body, len(sample), rules.kernels) == sample, "Invalid JSON dictionary probe")
    size = _cost(body)
    return dict(
        sample_bytes=len(sample),
        control_bytes=ceiling,
        values_bytes=size,
        value_columns=stats["value_columns"],
        selected=size + 16 < ceiling,
    )
