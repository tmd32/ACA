"""AC11, AC13 and AC14 reversible page and row layouts for small SQLite groups.

Only validated pages with canonical local cells enter this layout. No SQL is
executed. The decoder sees literal pages and a bounded acyclic set of streams.
"""

import struct
from collections import Counter

from . import indexes, integers
from . import templates as T
from .core import BLOCK, ACAError, require

MAX_GROUP = 8 * BLOCK
MAX_ROWS = 1_000_000
MAX_BASES = 300_000
MAX_FIELDS = 31
MAX_ID = (1 << 31) - 1
INDEX = 32
TIGHT = 64
REVERSE = 128
U32 = struct.Struct("<I")
U16 = struct.Struct(">H")
HEAD = struct.Struct("<BI")
# One-byte serial codes. 10 and 11 are reserved by the SQLite format.
SIZES = (*T.SERIAL, -1, -1, *((n - 12) // 2 for n in range(12, 128)))


def limit(size):
    return min(MAX_GROUP * 2, size * 2 + 65536)


def _int(n):
    # Canonical small non-negative integer in SQLite's serial type notation.
    if n < 2:
        return n + 8, b""
    width = 1 if n < 128 else 2 if n < 32768 else 3 if n < 8388608 else 4
    return width, n.to_bytes(width, "big")


def _var(v):
    if v < 128:
        return bytes((v,))
    b = bytearray((v & 127,))
    while v >= 128:
        v >>= 7
        b.append((v & 127) | 128)
    b.reverse()
    return bytes(b)


def _zigzag(dst, d):
    T._number(dst, 2 * d if d >= 0 else -2 * d - 1)


def _scan(page, table):
    """Return the physical cell order only if the whole page is representable."""
    n = int.from_bytes(page[3:5], "big")
    start = int.from_bytes(page[5:7], "big")
    if not n or not 8 + 2 * n <= start < len(page) or page[7] > 60:
        return
    ptrs = struct.unpack_from(f">{n}H", page, 8)
    order = sorted(range(n), key=ptrs.__getitem__)
    if ptrs[order[0]] != start or ptrs[order[-1]] >= len(page):
        return
    cells = []
    cols = None
    for j, ordinal in enumerate(order):
        off = ptrs[ordinal]
        stop = ptrs[order[j + 1]] if j + 1 < n else len(page)
        try:
            size, p = T._varint(page, off, stop)
            if (p - off > 1 and page[off] == 128) or not 2 <= size <= stop - p:
                return
            row = 0
            if table:
                row, a = T._varint(page, p, stop)
                if row > MAX_ID or (a - p > 1 and page[p] == 128):
                    return
                p = a
            end = p + size
            if end > stop:
                return
            k = page[p] - 1
            if not 1 <= k <= MAX_FIELDS or k >= size or (cols is not None and cols != k):
                return
            cols = k
            types = page[p + 1 : p + 1 + k]
            lengths = [SIZES[t] for t in types]
            if -1 in lengths or sum(lengths) != size - k - 1:
                return
        except ValueError, IndexError:
            return
        cells.append((ordinal, off, end, stop, row, p + 1, types, lengths))
    flags = (0 if table else INDEX) + cols
    if all(c[2] == c[3] for c in cells):
        flags |= TIGHT
    if all(c[0] == n - 1 - i for i, c in enumerate(cells)):
        flags |= REVERSE
    return flags, cells


def _locate(rows, types, body, lengths):
    """Find the candidate table row by its exactly represented trailing id."""
    code = types[-1]
    if len(types) < 2 or code not in (1, 2, 3, 4, 8, 9):
        return
    n = lengths[-1]
    cut = len(body) - n
    row = int.from_bytes(body[cut:], "big") if n else code - 8
    slot = rows.get(row)
    if slot is None or _int(row) != (code, body[cut:]):
        return
    return slot, cut


def _link(src, rows, types, body, lengths):
    """Match a prefix of an earlier table plus the exact integer rowid."""
    found = _locate(rows, types, body, lengths)
    if found is None:
        return
    slot, cut = found
    at = slot & 0xFFFFFF
    k = src[at - 1] - 1
    if (
        k >= len(types) - 1
        and src[at : at + len(types) - 1] == types[:-1]
        and src[at + k : at + k + cut] == body[:cut]
    ):
        return slot >> 24


class _Column:
    __slots__ = ("tags", "values", "last", "contexts")

    def __init__(self):
        self.tags = bytearray()
        self.values = bytearray()
        self.last = None
        self.contexts = {}

    def add(self, tag, v, key):
        # Encode frequent small integers in a single byte. Otherwise the
        # previous value, or the previous value for an adjacent key, may win.
        if tag == 1 and 2 <= v[0] < 128:
            self.tags.append(128 + v[0])
            return v[0]
        if tag in (8, 9):
            self.tags.append(128 + tag - 8)
            return tag - 8
        if len(v) >= 2:
            pair = (tag, v)
            if self.last == pair:
                self.tags.append(10)
            elif key >= 0 and self.contexts.get(key) == pair:
                self.tags.append(11)
            else:
                self.tags.append(tag)
                self.values += v
            self.last = pair
            if key >= 0:
                self.contexts[key] = pair
        else:
            self.tags.append(tag)
            self.values += v
        return -1


def _spans(buf, at, types):
    for code in types:
        end = at + SIZES[code]
        yield code, buf[at:end]
        at = end


def _row_pair(src, bases, page, cell):
    _, _, end, _, _, pos, types, lengths = cell
    data = pos + len(types)
    found = _locate(bases, types, page[data:end], lengths)
    if found is None:
        return
    slot, _ = found
    at = slot & 0xFFFFFF
    n = src[at - 1] - 1
    base = list(_spans(src, at + n, src[at : at + n]))
    target = list(_spans(page, data, types[:-1]))
    return slot >> 24, base, target


def _learn_map(src, bases, page, cells):
    """Infer one field order from at most twelve probes, then check every actual hit."""
    width = len(cells[0][6]) - 1
    if len(cells) < 6 or not 1 <= width <= indexes.MAX_MAPPING:
        return
    votes = [Counter() for _ in range(width)]
    count = min(len(cells), 12)
    for i in range(count):
        pair = _row_pair(src, bases, page, cells[i * (len(cells) - 1) // (count - 1)])
        if pair:
            _, base, target = pair
            for seen, field in zip(votes, target, strict=True):
                seen.update(j for j, candidate in enumerate(base) if candidate == field)
    mapping = bytearray()
    for seen in votes:
        if not seen:
            return
        pos, support = seen.most_common(1)[0]
        if support < 3:
            return
        mapping.append(pos)
    if mapping != bytes(range(width)):
        return bytes(mapping)


def _map_links(src, bases, page, cells, mapping):
    for cell in cells:
        pair = _row_pair(src, bases, page, cell)
        if pair:
            row, base, target = pair
            if all(j < len(base) and base[j] == v for j, v in zip(mapping, target, strict=True)):
                yield row
                continue
        yield None


def _index_page(model, src, bases, page, flags, cells, links, positions):
    key = flags & 63
    if key not in model.columns:
        model.columns[key] = [_Column() for _ in cells[0][6]]
    if model.ranked_page(flags & REVERSE, cells, links):
        return
    model.perm += positions
    holes = links.count(None)
    mapped = False
    if holes >= 6 and holes * 3 >= len(cells):
        mapping = _learn_map(src, bases, page, cells)
        if mapping is not None:
            extended = list(_map_links(src, bases, page, cells, mapping))
            missing = extended.count(None)
            if missing + 5 < holes:
                model.refs.append(1)
                model.refs.extend(mapping)
                model.mapped_pages += 1
                model.mapped_rows += len(extended) - missing
                model.gain += holes - missing
                mapped = True
                links = extended
    if not mapped:
        model.refs.append(0)
    for cell, link in zip(cells, links, strict=True):
        if link is not None:
            delta = link - model.previous
            T._number(model.refs, 1 + (2 * delta if delta >= 0 else -2 * delta - 1))
            model.previous = link
        else:
            model.refs.append(0)
            pos, types, lengths = cell[5:]
            start = pos + len(types)
            preceding = -1
            for col, tag, size in zip(model.columns[key], types, lengths, strict=True):
                preceding = col.add(tag, page[start : start + size], preceding)
                start += size


def transform(data, width):
    return next(variants(data, width, ranked=False), None)


def variants(data, width, *, ranked=True, integer_columns=False):
    """Share both page scans when trying the ordinary and projected streams."""
    projection = indexes.Projection() if ranked else None
    if width not in T.PAGES or not width <= len(data) <= MAX_GROUP:
        return None
    pages = len(data) // width
    tags = bytearray(pages)
    raw, headers, padding, perm, ids, refs = [bytearray() for _ in range(6)]
    streams = {}
    stats = Counter()
    bases = {}
    previous_id = previous_ref = 0
    # Two passes ensure an index may point to a table elsewhere in the group
    # without ever having to follow an index-to-index dependency.
    for table in (True, False):
        if projection and not table:
            projection.tables(stats["bases"], perm)
        for i in range(pages):
            base = i * width
            if data[base] != (13 if table else 10):
                continue
            page = data[base : base + width]
            prepared = _scan(page, table)
            if not prepared:
                continue
            flags, cells = prepared
            n = len(cells)
            if stats["rows"] + n > MAX_ROWS or (table and stats["bases"] + n > MAX_BASES):
                continue
            tags[i] = flags
            stats["pages"] += 1
            stats["rows"] += n
            headers += page[:8]
            padding += page[8 + 2 * n : cells[0][1]]
            key = flags & 63
            if key not in streams:
                streams[key] = [_Column() for _ in cells[0][6]]
            cols = streams[key]
            prev = n
            page_start = stats["bases"]
            if projection and not table:
                links = []
                start_perm = len(perm)
            for ordinal, _off, end, stop, row, pos, types, lengths in cells:
                if not flags & REVERSE:
                    _zigzag(perm, ordinal - prev)
                    prev = ordinal
                if not flags & TIGHT:
                    T._number(padding, stop - end)
                    padding += page[end:stop]
                at = pos + len(types)
                if table:
                    if projection:
                        indexes.append_key(
                            projection.keys, data, base + pos, stats["bases"], page_start + ordinal
                        )
                    bases[row] = (stats["bases"] << 24) | (base + pos)
                    stats["bases"] += 1
                    _zigzag(ids, row - previous_id)
                    previous_id = row
                else:
                    link = _link(data, bases, types, page[at:end], lengths)
                    if projection:
                        links.append(link)
                    if link is not None:
                        delta = link - previous_ref
                        T._number(refs, 1 + (2 * delta if delta >= 0 else -2 * delta - 1))
                        previous_ref = link
                        stats["links"] += 1
                        continue
                    refs.append(0)
                preceding = -1
                for col, tag, size in zip(cols, types, lengths, strict=True):
                    preceding = col.add(tag, page[at : at + size], preceding)
                    at += size
            if projection and not table:
                _index_page(projection, data, bases, page, flags, cells, links, perm[start_perm:])
    if not stats["pages"] or stats["pages"] * width * 5 < len(data):
        return None
    for i, flags in enumerate(tags):
        if not flags:
            raw += data[i * width : i * width + width]
    raw += data[pages * width :]
    out = bytearray(HEAD.pack(width.bit_length() - 1, stats["bases"]))
    out += tags

    def put(buf, mode=None):
        out.extend(U32.pack(len(buf) + int(mode is not None)))
        if mode is not None:
            out.append(mode)
        out.extend(buf)

    for buf in (raw, headers, padding):
        put(buf)
    start = len(out)
    stats["covered_bytes"] = stats["pages"] * width

    def finish(positions, references, columns, meta):
        del out[start:]
        for buf in (positions, ids, references):
            put(buf)
        offset = len(out)
        predicted = meta.get("context_predictions", 0)
        for kind in sorted(columns):
            for col in columns[kind]:
                put(col.tags)
                put(col.values)
                predicted += col.tags.count(10) + col.tags.count(11)
        if len(out) <= limit(len(data)):
            yield bytes(out), dict(meta, field_predictions=predicted)
        if not integer_columns:
            return
        del out[offset:]
        # AC14 can model either an ordinary or projected set of columns.
        out[0] = (width.bit_length() - 1) | (128 if "ranked_pages" in meta else 0)
        count = rows = direct = saved = 0
        for kind in sorted(columns):
            preceding = None
            for col in columns[kind]:
                candidate = integers.candidate(col.tags, col.values, preceding)
                if candidate is None:
                    put(col.tags, integers.PLAIN)
                    put(col.values)
                else:
                    mode, codes, extra, gain = candidate
                    put(codes, mode)
                    put(extra)
                    count += 1
                    rows += len(codes)
                    direct += int(mode == integers.DIRECT)
                    saved += gain
                    predicted -= col.tags.count(10) + col.tags.count(11)
                preceding = col.tags
        if count and saved >= 48 and len(out) <= limit(len(data)):
            yield (
                bytes(out),
                dict(
                    meta,
                    field_predictions=predicted,
                    integer_columns=count,
                    integer_rows=rows,
                    direct_columns=direct,
                ),
            )
        out[0] = width.bit_length() - 1

    yield from finish(perm, refs, streams, stats)
    if projection:
        # All table columns are shared. Unmatched index cells retain their bytes.
        streams.update(projection.columns)
        predicted = indexes.predict(streams)
        if not (projection.pages or projection.mapped_pages or predicted):
            return
        if predicted:
            projection.refs[0] |= 2
        stats["links"] += projection.gain
        yield from finish(
            projection.perm,
            projection.refs,
            streams,
            dict(
                stats,
                context_predictions=predicted,
                ranked_pages=projection.pages,
                ranked_rows=projection.rows,
                mapped_pages=projection.mapped_pages,
                mapped_rows=projection.mapped_rows,
            ),
        )


class _Reader:
    __slots__ = ("buf", "pos", "end")

    def __init__(self, buf):
        self.buf = buf
        self.pos = 0
        self.end = len(buf)

    def take(self, n):
        i = self.pos
        require(0 <= n <= self.end - i, "Short page stream")
        self.pos += n
        return self.buf[i : self.pos]

    def child(self):
        return _Reader(self.take(U32.unpack(self.take(4))[0]))

    def byte(self):
        require(self.pos < self.end, "Short page tag")
        i = self.pos
        self.pos += 1
        return self.buf[i]

    def number(self):
        n = 0
        for shift in (0, 7, 14, 21, 28):
            v = self.byte()
            require(shift < 28 or v < 16, "Page number overflow")
            n |= (v & 127) << shift
            if v < 128:
                require(v or not shift, "Noncanonical page number")
                return n
        raise ACAError("Excess page number")

    def done(self):
        require(self.pos == self.end, "Unused page stream")


def _unzig(n):
    return (n >> 1) ^ -(n & 1)


class _Decoder:
    __slots__ = ("tags", "body", "last", "contexts", "recent", "mode")

    def __init__(self, src, numeric=False):
        self.tags = src.child()
        self.body = src.child()
        self.mode = self.tags.byte() if numeric else integers.PLAIN
        require(self.mode <= integers.DIRECT, "Unknown integer column mode")
        if self.mode:
            require(self.tags.pos < self.tags.end, "Empty integer column")
        self.last = 0 if self.mode else None
        self.contexts = {}
        self.recent = bytearray(128)

    def field(self, key, predict=False):
        tag = self.tags.byte()
        if self.mode:
            if tag == integers.NULL:
                return 0, b"", -1
            if tag == integers.WIDE:
                tag = self.body.number() + integers.NULL
                require(tag <= integers.MASK, "Integer code overflow")
            value = (_unzig(tag) + self.last) & integers.MASK
            if self.mode == integers.DELTA:
                self.last = value
            if value < 1 << 31:
                t, v = _int(value)
                return t, v, value if value < 128 else -1
            value -= 1 << 32
            width = 1 if value >= -128 else 2 if value >= -32768 else 3 if value >= -8388608 else 4
            return width, value.to_bytes(width, "big", signed=True), -1
        if predict and tag == 9:
            require(key >= 0 and self.recent[key] != 0, "Missing compact field history")
            tag = self.recent[key]
        if tag >= 128:
            if predict and key >= 0:
                self.recent[key] = tag
            tag -= 128
            if tag < 2:
                return tag + 8, b"", tag
            return 1, bytes((tag,)), tag
        if tag in (10, 11):
            pair = self.last if tag == 10 else self.contexts.get(key)
            require(pair is not None, "Missing field history")
        else:
            n = SIZES[tag]
            v = self.body.take(n)
            if n < 2:
                return tag, v, -1
            pair = tag, v
        self.last = pair
        if key >= 0:
            self.contexts[key] = pair
            if predict:
                self.recent[key] = 11
        return pair[0], pair[1], -1


def inverse(data, size, kernels=None, *, ranked=False, integer_columns=False):
    require(
        0 < size <= MAX_GROUP and HEAD.size <= len(data) <= limit(size), "Invalid page model bounds"
    )
    method = "unintegers" if integer_columns else "unranked" if ranked else "unrows"
    reader = getattr(kernels, method, None)
    if reader:
        try:
            return reader(data, size)
        except ValueError as exc:
            raise ACAError("Invalid page model") from exc
    src = _Reader(data)
    log, expected = HEAD.unpack(src.take(HEAD.size))
    if integer_columns:
        ranked = bool(log & 128)
        log &= 127
    require(9 <= log <= 16 and expected <= MAX_BASES, "Invalid page model header")
    width = 1 << log
    tags = src.take(size // width)
    shapes = {tag & 63 for tag in tags if tag}
    require(shapes and not shapes.intersection({0, INDEX}), "Invalid page type")
    raw, headers, padding, perm, ids, refs = parts = [src.child() for _ in range(6)]
    streams = {}
    for shape in sorted(shapes):
        streams[shape] = [_Decoder(src, integer_columns) for _ in range(shape & 31)]
    if integer_columns:
        require(
            any(col.mode for group in streams.values() for col in group), "Missing integer column"
        )
    src.done()
    output = bytearray(size)
    bases = []
    previous_id = previous_ref = rows = 0
    rank_keys = []
    by_rank = ranks = ()
    mode = refs.byte() if ranked else 0
    require(mode <= 3, "Unknown index projection")
    ordered, predict = mode & 1, bool(mode & 2)
    predicted = False
    if predict:
        predicted = any(
            not col.mode and 9 in col.tags.buf for group in streams.values() for col in group
        )
        require(predicted, "Empty compact field model")
    projected = mapped = False
    for table in (True, False):
        for i, flags in enumerate(tags):
            base = i * width
            if not flags:
                if table:
                    output[base : base + width] = raw.take(width)
                continue
            if bool(flags & INDEX) == table:
                continue
            head = headers.take(8)
            n = U16.unpack_from(head, 3)[0]
            pos = U16.unpack_from(head, 5)[0]
            rows += n
            require(
                head[0] == (13 if table else 10)
                and 0 < n
                and rows <= MAX_ROWS
                and n * 2 + 8 <= pos < width
                and head[7] <= 60,
                "Invalid page header",
            )
            if table:
                require(len(bases) + n <= expected, "Excess row bases")
            output[base : base + 8] = head
            first = base + 8 + 2 * n
            output[first : base + pos] = padding.take(base + pos - first)
            prior = n
            page_start = len(bases)
            cols = streams[flags & 63]
            k = len(cols)
            code = refs.number() if ranked and not table else 0
            first_rank = code - 2
            mapping = None
            mapped_link = False
            if code == 1:
                require(2 <= k <= indexes.MAX_MAPPING + 1, "Bad index field count")
                mapping = refs.take(k - 1)
                require(max(mapping) < MAX_FIELDS, "Bad index field number")
            if first_rank >= 0:
                require(k >= 2 and first_rank + n <= len(by_rank), "Bad index rank interval")
                projected = True
            for j in range(n):
                if flags & REVERSE:
                    ordinal = n - j - 1
                else:
                    delta = perm.number()
                    if not delta and first_rank >= 0:
                        require(j and previous_ref + 1 < len(ranks), "Bad adjacent row")
                        ordinal = ranks[previous_ref + 1] - first_rank
                    else:
                        ordinal = prior + _unzig(delta)
                require(0 <= ordinal < n and pos < width, "Bad cell position")
                idx = base + 8 + 2 * ordinal
                require(not output[idx] and not output[idx + 1], "Duplicate cell pointer")
                U16.pack_into(output, idx, pos)
                prior = ordinal
                ref = 0 if table or first_rank >= 0 else refs.number()
                if first_rank >= 0 or ref:
                    if first_rank >= 0:
                        previous_ref = by_rank[first_rank + ordinal]
                    else:
                        previous_ref += _unzig(ref - 1)
                    require(k >= 2 and 0 <= previous_ref < len(bases), "Invalid index link")
                    row, at = bases[previous_ref]
                    count = output[at - 1] - 1
                    t, v = _int(row)
                    start = at + count
                    if mapping is not None:
                        require(max(mapping) < count, "Missing index field")
                        cols_at = list(_spans(output, start, output[at:start]))
                        types = bytes(cols_at[q][0] for q in mapping) + bytes((t,))
                        body = b"".join(cols_at[q][1] for q in mapping) + v
                        mapped = mapped_link = True
                    else:
                        require(k - 1 <= count, "Index prefix too long")
                        prefix = output[at : at + k - 1]
                        types = prefix + bytes((t,))
                        body = output[start : start + sum(SIZES[v] for v in prefix)] + v
                else:
                    types = bytearray()
                    body = bytearray()
                    key = -1
                    for col in cols:
                        t, v, key = col.field(key, predict)
                        types.append(t)
                        body += v
                cell = _var(k + 1 + len(body))
                if table:
                    previous_id += _unzig(ids.number())
                    require(0 <= previous_id <= MAX_ID, "Invalid table id")
                    cell += _var(previous_id)
                    bases.append((previous_id, base + pos + len(cell) + 1))
                cell += bytes((k + 1,)) + types + body
                require(len(cell) <= width - pos, "Cell exceeds page")
                output[base + pos : base + pos + len(cell)] = cell
                if ordered and table:
                    indexes.append_key(
                        rank_keys, output, bases[-1][1], len(bases) - 1, page_start + ordinal
                    )
                pos += len(cell)
                if not flags & TIGHT:
                    hole = padding.number()
                    require(hole <= width - pos, "Gap exceeds page")
                    output[base + pos : base + pos + hole] = padding.take(hole)
                    pos += hole
            require(mapping is None or mapped_link, "Empty index mapping")
            require(pos == width, "Underfilled page")
        if table:
            require(len(bases) == expected, "Missing row bases")
            if ordered:
                by_rank, ranks = indexes.order(rank_keys, expected)
    require(
        ordered == projected and (not ranked or projected or mapped or predicted),
        "Missing index projection",
    )
    output[len(tags) * width :] = raw.take(size % width)
    for buf in parts:
        buf.done()
    for cols in streams.values():
        for col in cols:
            col.tags.done()
            col.body.done()
    return bytes(output)
