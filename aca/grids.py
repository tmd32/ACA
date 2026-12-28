"""AC17 exact decimal grids and backward references to complete JSON rows.

All coordinates and metadata come from bytes in one solid group. Neither the
reader nor the writer needs a JSON parser or a floating-point implementation.
"""

import struct
from array import array
from collections import Counter

from . import decimals as D
from . import templates as T
from . import values as V
from .core import BLOCK, require

MAX_GROUP = T.MAX_GROUP
limit = T.limit
REFERENCE = struct.Struct("<IBI")
MAX_KEYS = 262144
MAX_KEY_BYTES = 12 * BLOCK
MAX_ROW_BYTES = 4096
COPY = 255


def inverse(data, size, kernels=None):
    return T.inverse(data, size, kernels, grids=True)


class CopyReader:
    """Only ordinary template events can be sources. Gaps and copies never are."""

    def __init__(self, refs):
        self.refs = refs
        self.spans = array("I")

    @classmethod
    def read(cls, events, take):
        count, mode, n = REFERENCE.unpack(take(REFERENCE.size))
        seq = bytes(events)
        require(
            len(seq) - seq.count(0) <= T.MAX_ROWS and count == seq.count(COPY),
            "Invalid row reference count",
        )
        if not count:
            require(not mode and not n, "Unexpected row reference data")
            return None
        return cls(D._Vector(mode, take(n), count))

    def remember(self, start, end):
        self.spans.append(start)
        self.spans.append(end - start)

    def next(self):
        i = self.refs.next() * 2
        require(0 <= i < len(self.spans), "Invalid backward row reference")
        return self.spans[i], self.spans[i + 1]

    def done(self):
        return self.refs.done()


class _Copies:
    def __init__(self, raw):
        self.raw = raw
        self.ids = array("I")
        self.seen = {}
        self.saved = self.keys = 0

    def record(self, start, end, rows, slots, new):
        n = end - start
        if slots < 2 or n > MAX_ROW_BYTES:
            return False
        token = self.raw[start:end]
        index = self.seen.get(token)
        if index is None:
            if len(self.seen) < MAX_KEYS and self.keys + n <= MAX_KEY_BYTES:
                self.seen[token] = rows - len(self.ids)
                self.keys += n
            return False
        if new:
            # Every newly declared pattern must emit at least one ordinary row.
            return False
        self.ids.append(index)
        self.saved += n
        return True


def _axes(p, shift, ds, xs):
    """Predict the closest position at spacing 1 / (10**p * 2**shift)."""
    if not shift:
        return D._axes(p, ds, xs)
    unit = D.POW[p] << shift
    heads = array("q")
    errors = array("q")
    spill = array("I")
    allowance = max(4, len(xs) // 16)
    for i, (d, x) in enumerate(zip(ds, xs, strict=True)):
        head = D._round(x * unit, D.POW[d])
        if abs(head) > D.MAX:
            if len(spill) >= allowance:
                return None
            spill.append(i)
            continue
        predicted = D._round(head * D.POW[d], unit)
        heads.append(head)
        errors.append(x - predicted)
    return heads, errors, spill


def _uniform(parsed, places):
    """Code canonical widths implicitly. Explicit spellings keep their own units."""
    shape, ds, xs = parsed
    tags = shape.copy()
    widths = bytearray(ds)
    values = array("q", xs)
    index = usable = 0
    for i, tag in enumerate(shape):
        if tag >= D.NULL:
            continue
        d, x = ds[index], xs[index]
        if d <= places and (not d or x % 10) and abs(v := x * D.POW[places - d]) <= D.MAX:
            tags[i] = tag & 224
            widths[index] = places
            values[index] = v
            usable += 1
        else:
            tags[i] += 1
        index += 1
    if usable * 2 >= len(xs):
        return tags, widths, values
    return None


def _shifts(ds, xs):
    """Rank dyadic refinements of a decimal step on four separated short runs."""
    n = min(64, len(xs) // 4)
    starts = [(len(xs) - n) * i // 3 for i in range(4)]
    widths = bytearray().join(ds[a : a + n] for a in starts)
    numbers = array("q", (x for a in starts for x in xs[a : a + n]))
    upper = max(widths)
    if upper < 3:
        return []
    ranked = []
    for p in range(min(upper, 10)):
        for shift in range(1, min(31, (D.POW[upper - p] - 1).bit_length())):
            fields = _axes(p, shift, widths, numbers)
            if fields is None:
                continue
            head, error, skipped = fields
            if error.count(0) * 2 < len(numbers):
                continue
            cost = D._vector(head, True)[0] + D._vector(error, True)[0] + 16 * len(skipped)
            ranked.append((cost, p, shift))
    return [(p, shift) for _, p, shift in sorted(ranked)[:2]]


def _models(parsed, initial):
    """Try the observed scale before the longest precision and a denser grid."""
    _, ds, xs = parsed
    upper = max(ds)
    shifts = _shifts(ds, xs)
    for p, shift in shifts:
        yield p, shift, 0, parsed
    if min(ds) == upper:
        return
    mode = Counter(ds).most_common(1)[0][0]
    for places in dict.fromkeys((upper, mode)):
        if not places:
            continue
        uniform = _uniform(parsed, places)
        if not uniform:
            continue
        scales = [(places, 0)]
        if initial:
            scales.insert(0, (initial[0], 0))
        for p, shift in dict.fromkeys([*scales, *shifts]):
            yield p, shift, places + 1, uniform


def _shortlist(parsed, initial):
    """Use four separated 384-number runs to rank additional large-column trials."""
    _, ds, xs = parsed
    if len(xs) <= 4096:
        yield from _models(parsed, initial)
        return
    n = 384
    starts = [(len(xs) - n) * i // 3 for i in range(4)]
    widths = bytearray().join(ds[i : i + n] for i in starts)
    numbers = array("q", (x for i in starts for x in xs[i : i + n]))
    # Exception strings and punctuation are paid for on the full column.
    sample = widths, widths, numbers
    ranked = []
    for p, shift, precision, (tags, widths, numbers) in _models(sample, initial):
        if parts := _axes(p, shift, widths, numbers):
            head, error, spill = parts
            cost = (
                V._cost(tags)
                + D._vector(head, True)[0]
                + D._vector(error, True)[0]
                + 16 * len(spill)
            )
            ranked.append((cost, p, shift, precision))
    if ranked:
        _, p, shift, precision = min(ranked)
        columns = _uniform(parsed, precision - 1) if precision else parsed
        if columns:
            yield p, shift, precision, columns


class _Writer(D._Writer):
    def __init__(self, dictionaries, lanes=None, thorough=False):
        super().__init__(dictionaries)
        self.lanes = lanes
        self.thorough = thorough
        self.grids = self.dyadic = self.canonical = 0

    def __call__(self, col):
        if self.lanes is None:
            return super().__call__(col)
        # The cached fields point into an immutable AC16 representation of
        # this exact layout. A row-copy layout never shares these columns.
        prior = self.lanes[col]
        initial = None
        if prior[0] == 141:
            n, p, *_ = D.HEAD.unpack_from(prior, T.LANE.size)
            start = T.LANE.size + D.HEAD.size
            initial = p, sum(t < D.NULL for t in prior[start : start + n])
        chosen, info = prior, initial
        if parsed := D._parse(col):
            chosen, info = self._upgrade(col, parsed, prior, initial)
        if info:
            self.columns += 1
            self.fields += info[1]
        elif 138 <= prior[0] <= 140:
            words, fields = V.HEAD.unpack_from(prior, T.LANE.size)
            self.tokens.words += words
            self.tokens.fields += fields
            self.tokens.columns += 1
        return chosen

    def encode_column(self, col, base, parsed):
        old, initial = super().encode_column(col, base, parsed)
        return self._upgrade(col, parsed, old, initial)

    def _upgrade(self, col, parsed, best, initial):
        if len(parsed[2]) < 256:
            return best, initial
        cost = V._cost(best) - 24
        winner = None
        choose = _models if self.thorough else _shortlist
        for p, shift, precision, (tags, ds, xs) in choose(parsed, initial):
            axes = _axes(p, shift, ds, xs)
            if not axes:
                continue
            first, second, spill = axes
            _, a, x = D._vector(first)
            _, b, y = D._vector(second)
            header = D.HEAD.pack(len(tags), p, a, b, len(x), len(y))
            header += bytes((precision, shift))
            trial = V._lane(142, header + D._book(col, tags, spill), x + y)
            size = V._cost(trial)
            if size < cost:
                cost, best = size, trial
                winner = p, len(first), shift, precision
        if not winner:
            return best, initial
        self.grids += 1
        self.dyadic += bool(winner[2])
        self.canonical += bool(winner[3])
        return best, winner[:2]


def _encode(data, layout, dictionaries, copies=None, *, lanes=None, thorough=False):
    if not layout or layout.sql or layout.stats["rows"] < 128 or len(layout.tables) > 254:
        return None
    V._fold(data, layout)
    writer = _Writer(dictionaries, lanes, thorough)
    result = T.encode(layout, writer)
    if not result or not (copies or writer.grids):
        return None
    body, stats = result
    header = REFERENCE.pack(0, 0, 0)
    if copies:
        _, mode, vector = D._vector(copies.ids)
        header = REFERENCE.pack(len(copies.ids), mode, len(vector)) + vector
        stats.update(row_references=len(copies.ids), copied_row_bytes=copies.saved)
    if len(body) + len(header) > limit(len(data)):
        return None
    pos = T.HEAD.size + len(layout.sequence)
    frame = b"".join((b"G", memoryview(body)[1:pos], header, memoryview(body)[pos:]))
    stats.update(
        decimal_columns=writer.columns,
        decimal_tokens=writer.fields,
        grid_columns=writer.grids,
        dyadic_columns=writer.dyadic,
        canonical_columns=writer.canonical,
    )
    if writer.tokens and writer.tokens.words:
        w = writer.tokens
        stats.update(value_columns=w.columns, dictionary_entries=w.words, coded_tokens=w.fields)
    return frame, stats


def _worth_copying(copies, n, numeric, thorough):
    if len(copies.ids) < 16 or copies.saved * 128 < n:
        return False
    if thorough or not numeric:
        return True
    if copies.saved * 16 < n:
        return False
    # Scattered repeats can cost more in addresses than their share of
    # the old frame. Keep some margin for a cheap plane or a run of IDs.
    index_bytes = D._vector(copies.ids, True)[0] + REFERENCE.size
    return 10 * index_bytes * n <= 11 * V._cost(numeric[0]) * copies.saved


def _try_layout(data, scan, keys, dictionaries, existing, saved, numeric, thorough):
    copies = _Copies(data)
    candidate = T.collect_lanes(data, scan(data), keys, copies=copies)
    copies.seen.clear()
    if not candidate:
        return None, 0
    coverage = candidate.stats["covered_bytes"]
    if not copies.ids:
        if saved is not None:
            del candidate
            return _encode(
                data, saved.layout, dictionaries, lanes=saved.lanes, thorough=thorough
            ), coverage
        return _encode(data, candidate, dictionaries, thorough=thorough), coverage
    best = None
    if _worth_copying(copies, len(data), numeric, thorough):
        best = _encode(data, candidate, dictionaries, copies, thorough=thorough)
    del candidate, copies
    if D.plausible(data):
        if saved is not None:
            plain = _encode(data, saved.layout, dictionaries, lanes=saved.lanes, thorough=thorough)
        else:
            layout = existing or T.collect_lanes(data, scan(data), keys)
            plain = _encode(data, layout, dictionaries, thorough=thorough)
        if plain and (not best or V._cost(plain[0]) < V._cost(best[0])):
            best = plain
    return best, coverage


SCANS = (
    (T.objects, None),
    (V._members, "member_layout"),
    (D._arrays, "array_layout"),
    (D._series, "vector_layout"),
)


def prepare(data, layout, dictionaries=True, numeric=None, *, saved=None, thorough=False):
    """Reuse a successful AC16 shape when known. Row copies require an exact scan."""
    if not 64 <= len(data) <= MAX_GROUP:
        return None
    if not D.plausible(data) and data.count(b"{") + data.count(b"[") < 128:
        return None
    best = None
    if not numeric or not saved or saved.layout is None:
        saved = None
    wanted = next((k for _, k in SCANS if k and numeric and numeric[1].get(k)), None)
    for scan, label in SCANS:
        if numeric and label != wanted:
            continue
        if saved is not None:
            keys = saved.layout.tables.keys()
        elif scan is T.objects:
            if not layout:
                continue
            keys = layout.tables.keys()
        else:
            keys = T._schemas(data, scan=scan, minimum=128)
        if not keys:
            continue
        trial, coverage = _try_layout(
            data,
            scan,
            keys,
            dictionaries,
            layout if scan is T.objects else None,
            saved,
            numeric,
            thorough,
        )
        if trial and (not best or V._cost(trial[0]) < V._cost(best[0])):
            if label:
                trial[1][label] = 1
            best = trial
        if coverage * 4 >= 3 * len(data) and (best or scan is not T.objects):
            break
    return best


def transform(data, *, dictionaries=True):
    return prepare(data, T.collect(data, "json"), dictionaries)


def probe(data, table=None, tokens=None, numeric=None, *, dictionaries=True):
    """Pay for row references and precision metadata before enabling a route."""
    from . import rules

    sample = data[: 192 * 1024]
    layout = T.collect(sample, "json")
    ceiling = V._cost(sample)
    if table:
        ceiling = min(ceiling, table["table_bytes"], table["control_bytes"])
    for prior, field in ((tokens, "values_bytes"), (numeric, "decimals_bytes")):
        if prior:
            ceiling = min(ceiling, prior[field], prior["control_bytes"])
    if layout and (plain := T.encode(layout)):
        ceiling = min(ceiling, V._cost(plain[0]))
    result = prepare(sample, layout, dictionaries)
    if not result:
        return None
    body, stats = result
    require(inverse(body, len(sample), rules.kernels) == sample, "Invalid grid probe")
    size = V._cost(body)
    return dict(
        sample_bytes=len(sample),
        control_bytes=ceiling,
        grids_bytes=size,
        grid_columns=stats["grid_columns"],
        row_references=stats.get("row_references", 0),
        selected=size + max(48, ceiling // 100) < ceiling,
    )
