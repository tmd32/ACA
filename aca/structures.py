"""ACA4 encoders. All decisions are recorded on disk. No decoder parses source text."""

from __future__ import annotations

import re
import struct
from collections import Counter, defaultdict
from compression import zstd

from .core import BLOCK, require

JSON, SQLITE, REGIONS = 5, 6, 7
STRUCTURES = ("json", "sqlite", "regions")
VALUES = ("numbers", "strings", "scalars", "varying")
PAGES = tuple(1 << p for p in range(9, 17))
CHUNKS = (16, 32, 64, 128, 256)
WIDTHS = (1, 2, 4, 8, 16, 32, 64)
U32 = struct.Struct("<I")
# Lexical spans, not parsed values. A false match still stores the exact bytes.
PAIR = re.compile(
    rb'"((?:[^"\\\x00-\x1f]|\\[^\x00]){1,96})"[ \t\r\n]{0,64}:[ \t\r\n]{0,64}("(?:[^"\\\x00-\x1f]++|\\[^\x00])*+"|-?[0-9]++(?:\.[0-9]++)?(?:[eE][+-]?[0-9]++)?|true|false|null)'
)


def is_structured(program):
    return program is not None and program["ops"][0]["op"] in STRUCTURES


def _int(x, lo, hi):
    require(type(x) is int and lo <= x <= hi, "Invalid structure argument")
    return x


def validate_op(op):
    require(type(op) is dict and op.get("op") in STRUCTURES, "Unknown structure")
    if op["op"] == "json":
        require(
            op.keys() <= {"op", "values", "columns", "min_count"}
            and op.get("values", "varying") in VALUES,
            "Invalid JSON property policy",
        )
        _int(op.get("columns", 64), 1, 128)
        _int(op.get("min_count", 4), 2, 65535)
    elif op["op"] == "sqlite":
        require(
            op.keys() in ({"op", "page_size"}, {"op", "page_size", "json"}),
            "Expected SQLite page size",
        )
        require(_int(op["page_size"], 512, 65536) in PAGES, "Invalid SQLite page size")
        if "json" in op:
            require(
                type(op["json"]) is dict and op["json"].get("op") == "json",
                "Only a JSON column stage may follow page separation",
            )
            validate_op(op["json"])
    else:
        require(op.keys() <= {"op", "kib", "widths", "delta"}, "Unknown region setting")
        require(_int(op.get("kib", 64), 16, 256) in CHUNKS, "Invalid region size")
        widths = op.get("widths", [2, 4, 8, 16])
        require(
            type(widths) is list
            and 1 <= len(widths) <= 7
            and all(type(w) is int and w in WIDTHS for w in widths)
            and len(widths) == len(set(widths)),
            "Invalid region strides",
        )
        require(type(op.get("delta", True)) is bool, "Expected a boolean for delta")
        require(widths != [1] or op.get("delta", True), "A width of one alone requires delta")


def _properties(data, mode):
    # Bound dictionary growth even for blocks containing unique property names.
    counts = Counter()
    samples = {}
    changing = set()
    kinds = Counter()
    for m in PAIR.finditer(data):
        key, value = m.groups()
        if key not in counts and len(counts) >= 4096:
            continue
        kind = (
            "strings" if value[0] == 34 else "numbers" if value[0] in b"-0123456789" else "literals"
        )
        if mode in ("strings", "numbers") and mode != kind:
            continue
        counts[key] += 1
        kinds[kind] += 1
        if samples.setdefault(key, value) != value:
            changing.add(key)
    return counts, changing, kinds


def _columns(data, op):
    mode = op.get("values", "varying")
    counts, varying, _ = _properties(data, mode)
    keys = [
        k
        for k, n in counts.most_common()
        if n >= op.get("min_count", 4) and (mode != "varying" or k in varying)
    ][: op.get("columns", 64)]
    if not keys:
        return None
    ids = {k: i for i, k in enumerate(keys)}
    streams = [bytearray() for k in keys]
    skeleton = bytearray()
    pos = 0
    for match in PAIR.finditer(data):
        i = ids.get(match[1])
        if i is None:
            continue
        token = match[2]
        if (mode == "strings" and token[0] != 34) or (
            mode == "numbers" and token[0] not in b"-0123456789"
        ):
            continue
        start, end = match.span(2)
        skeleton.extend(data[pos:start].replace(b"\0", b"\0\0"))
        skeleton.extend((0, i + 1))
        streams[i].extend(token)
        streams[i].append(0)
        pos = end
    skeleton.extend(data[pos:].replace(b"\0", b"\0\0"))
    parts = [skeleton, *streams]
    header = b"".join(U32.pack(len(chunk)) for chunk in parts)
    return len(streams), header + b"".join(parts)


def _uncolumns(data, count, expected, kernels):
    require(1 <= count <= 128 and 0 < expected <= 2 * BLOCK, "Invalid JSON output bounds")
    if hasattr(kernels, "uncolumns"):
        try:
            return kernels.uncolumns(data, count, expected)
        except ValueError:
            require(False, "Invalid JSON columns")
    pos = 4 * (count + 1)
    require(pos <= len(data), "Truncated column lengths")
    spans = []
    for i in range(count + 1):
        n = U32.unpack_from(data, i * 4)[0]
        require(0 < n <= len(data) - pos, "Invalid property stream")
        spans.append([pos, pos + n])
        pos += n
    require(pos == len(data), "Trailing column data")
    i, stop = spans[0]
    out = bytearray()
    while i < stop:
        marker = data.find(b"\0", i, stop)
        if marker < 0:
            out.extend(data[i:stop])
            break
        require(marker + 1 < stop, "Missing property ID")
        out.extend(data[i:marker])
        slot = data[marker + 1]
        require(slot <= count, "Property ID out of bounds")
        i = marker + 2
        if not slot:
            out.append(0)
        else:
            p, limit = spans[slot]
            end = data.find(b"\0", p, limit)
            require(end > p, "Unterminated value")
            out.extend(data[p:end])
            spans[slot][0] = end + 1
        require(len(out) <= expected, "JSON expansion exceeds block")
    require(len(out) == expected and all(a == b for a, b in spans[1:]), "Unconsumed property data")
    return bytes(out)


def _planes(data, tag, reverse):
    from .codecs import shuffle, unshuffle
    from .rules import TAP, predict

    require(tag & 7 <= 6 and tag <= 14, "Bad region transform")
    w = 1 << (tag & 7)
    if reverse:
        b = unshuffle(data, w) if w > 1 else data
        return predict(b, TAP.pack(w, 1), True) if tag & 8 else b
    b = predict(data, TAP.pack(w, 1), False) if tag & 8 else data
    return shuffle(b, w) if w > 1 else b


def _regions(data, op):
    step = op.get("kib", 64) * 1024
    choices = [0]
    for width in op.get("widths", [2, 4, 8, 16]):
        index = width.bit_length() - 1
        if index:
            choices.append(index)
        if op.get("delta", True):
            choices.append(8 + index)
    tags = bytearray()
    groups = defaultdict(bytearray)
    for offset in range(0, len(data), step):
        part = data[offset : offset + step]
        # Compare trial sizes on the same bytes. Keep close ties in original order.
        best = 0
        cost = len(zstd.compress(part, level=3))
        for choice in choices[1:]:
            n = len(zstd.compress(_planes(part, choice, False), level=3))
            if n + 8 < cost:
                best, cost = choice, n
        tags.append(best)
        groups[best].extend(part)
    if not any(tags):
        return None
    return bytes(tags) + b"".join(_planes(bytes(groups[t]), t, False) for t in sorted(groups))


def _unregions(data, step, size):
    count = (size + step - 1) // step
    require(len(data) == size + count and any(data[:count]), "Bad region table")
    totals = Counter()
    tags = data[:count]
    for i, t in enumerate(tags):
        require(t <= 14 and (t & 7) < 7, "Unknown region code")
        totals[t] += min(step, size - i * step)
    pos = count
    groups = {}
    for t, n in sorted(totals.items()):
        groups[t] = _planes(data[pos : pos + n], t, True)
        pos += n
    indices = Counter()
    out = bytearray()
    for t in tags:
        p = indices[t]
        out.extend(groups[t][p : p + min(step, size - len(out))])
        indices[t] += step
    return bytes(out)


def variants(data, op):
    name = op["op"]
    if name == "regions":
        result = _regions(data, op)
        if result is not None:
            yield bytes([REGIONS, op.get("kib", 64).bit_length() - 1]), result
        return
    if name == "sqlite":
        width = op["page_size"]
        result = _pages(data, width)
        if result is None:
            return
        prefix = bytes([SQLITE, width.bit_length() - 1])
        yield prefix + b"\0", result
        if "json" not in op:
            return
        op = op["json"]
        data = result
    else:
        prefix = bytes([JSON])
    columns = _columns(data, op)
    if columns:
        count, result = columns
        yield prefix + bytes([count]), result


def reverse_structure(data, code, size, kernels):
    require(len(code) in (2, 3) and 0 < size <= BLOCK, "Invalid structure descriptor")
    if code[0] == JSON:
        require(len(code) == 2, "Invalid JSON descriptor")
        out = _uncolumns(data, code[1], size, kernels)
    elif code[0] == SQLITE:
        require(len(code) == 3 and 9 <= code[1] <= 16, "Invalid SQLite descriptor")
        width = 1 << code[1]
        if code[2]:
            data = _uncolumns(data, code[2], size + 3 * (size // width), kernels)
        if hasattr(kernels, "unpages"):
            try:
                out = kernels.unpages(data, width, size)
            except ValueError:
                require(False, "Invalid page directory")
        else:
            out = _unpages(data, width, size)
    else:
        require(
            len(code) == 2 and code[0] == REGIONS and 4 <= code[1] <= 8, "Invalid region descriptor"
        )
        if hasattr(kernels, "unregions"):
            try:
                out = kernels.unregions(data, 1024 << code[1], size)
            except ValueError:
                require(False, "Invalid region directory")
        else:
            out = _unregions(data, 1024 << code[1], size)
    require(len(out) == size, "Wrong structure length")
    return out


def structure_name(payload):
    if payload[1] == SQLITE:
        return "sqlite+json" if payload[3] else "sqlite"
    return "json" if payload[1] == JSON else "regions"


def check_structure(op, kernels):
    """Exercise the real transform with complete and truncated artificial records."""
    rows = max(128, op.get("min_count", 0), op.get("json", {}).get("min_count", 0))
    text = b'"k":1,"k":2,"s":"x","s":"y",'
    if rows > 20000:
        text = (
            b'"s":"x","s":"y",'
            if op.get("values", op.get("json", {}).get("values")) == "strings"
            else b'"k":1,"k":2,'
        )
    data = (text * ((rows + 1) // 2 + 1))[: BLOCK - 32]
    if op["op"] == "sqlite":
        size = op["page_size"]
        count = min(BLOCK // size - 1, max(4, len(data) // (size - 4) + 1))
        data = b"".join(
            (i + 1).to_bytes(4, "big")
            + data[i * (size - 4) : (i + 1) * (size - 4)].ljust(size - 4, b" ")
            for i in range(count)
        )
    if op["op"] == "regions":
        data = b"".join(bytes([j % 251, 0]) for j in range(16384)) + bytes(range(256)) * 128
    cases = 0
    for src in (data, data + b"\0tail", data[1:] + b"\xff"):
        for code, b in variants(src, op):
            require(
                reverse_structure(b, code, len(src), kernels) == src,
                "Failed structural inverse check",
            )
            cases += 1
    return dict(
        round_trip=cases > 0,
        cases=cases,
        backend="native" if hasattr(kernels, "uncolumns") else "python",
    )


def _detect_page(buf):
    if buf.startswith(b"SQLite format 3\0") and len(buf) >= 100:
        size = int.from_bytes(buf[16:18], "big")
        size = 65536 if size == 1 else size
        if size in PAGES:
            return size
    candidates = []
    for width in PAGES:
        pages = [buf[i : i + width] for i in range(0, len(buf) - width + 1, width)]
        if len(pages) < 4:
            continue
        refs = [int.from_bytes(b[:4], "big") for b in pages]
        chain = sum(0 < x < 1 << 26 and x + 1 == y for x, y in zip(refs, refs[1:], strict=False))
        trees = sum(_page(b)[0] >= 2 for b in pages)
        support = chain + trees
        if support >= max(3, len(pages) // 3):
            candidates.append((support, width))
    return max(candidates, default=(0, None))[1]


def inspect_structure(blocks, group):
    """Use up to two already sampled blocks. Never return literal keys or values."""
    samples = [b for _, b in sorted(blocks, key=lambda p: -len(p[1]))[:2] if len(b) >= 512]
    kinds = Counter()
    widths = Counter()
    page_kinds = Counter()
    repeated = variable = 0
    zones = Counter()
    for data in samples:
        width = _detect_page(data)
        if width:
            widths[width] += 1
            for i in range(0, len(data) - width + 1, width):
                page_kinds[_page(data[i : i + width])[0]] += 1
        if b'"' in data and b":" in data:
            counts, varying, types = _properties(data, "scalars")
            repeated += sum(n >= 4 for n in counts.values())
            variable += sum(counts[k] >= 4 for k in varying)
            kinds.update(types)
        for i in range(0, len(data), 65536):
            chunk = data[i : i + 65536]
            z = chunk.count(0)
            if z * 3 >= len(chunk):
                zones["zero_rich"] += 1
            elif len(zstd.compress(chunk, level=1)) > len(chunk) * 0.99:
                zones["dense"] += 1
            else:
                zones["other"] += 1
    out = dict(
        probe_bytes=sum(map(len, samples)),
        property_values=dict(kinds),
        repeated_properties=repeated,
        variable_properties=variable,
        region_counts=dict(zones),
        candidates={},
    )
    options = out["candidates"]
    if not samples:
        return out
    if variable:
        options["auto-json"] = dict(op="json", values="varying", min_count=4, columns=64)
    if widths:
        page = widths.most_common(1)[0][0]
        out.update(
            page_size=page,
            page_classes={
                key: page_kinds[i]
                for i, key in enumerate(
                    [
                        "opaque",
                        "possible_overflow",
                        "index_interior",
                        "table_interior",
                        "index_leaf",
                        "table_leaf",
                    ]
                )
            },
        )
        options["auto-sqlite"] = dict(op="sqlite", page_size=page)
        if variable:
            options["auto-sqlite"]["json"] = options["auto-json"]
    if (
        group in ("binary", "numeric")
        or group.startswith(("ext.bin", "ext.raw", "ext.f", "ext.rgba", "ext.bgra"))
        or (zones["zero_rich"] and not widths)
    ) and zones["dense"] < sum(zones.values()):
        options["auto-regions"] = dict(op="regions", kib=64, widths=[2, 4, 8, 16], delta=True)
    out["candidates"] = {label: dict(level=12, ops=[op]) for label, op in options.items()}
    return out


def _page(page):
    # Page 1 has a 100-byte database header before its b-tree header.
    head = 100 if page.startswith(b"SQLite format 3\0") else 0
    kind = page[head]
    if kind in (2, 5, 10, 13):
        header = head + (12 if kind in (2, 5) else 8)
        end = header + 2 * int.from_bytes(page[head + 3 : head + 5], "big")
        cells = int.from_bytes(page[head + 5 : head + 7], "big") or 65536
        if end <= cells <= len(page) and page[head + 7] <= 60:
            return {2: 2, 5: 3, 10: 4, 13: 5}[kind], end
    if int.from_bytes(page[:4], "big") < 1 << 26:
        return 1, 4
    return 0, 0


def _pages(data, width):
    n = len(data) // width
    if n < 2:
        return None
    tags = bytearray()
    cuts = []
    cols = [bytearray() for _ in range(12)]
    for i in range(n):
        page = data[i * width : (i + 1) * width]
        kind, end = _page(page)
        if end >= 65536:
            kind = end = 0
        tags.append(kind)
        cuts.append(end)
        cols[kind].extend(page[:end])
        cols[kind + 6].extend(page[end:])
    if not any(tags):
        return None
    return (
        bytes(tags)
        + bytes(c & 255 for c in cuts)
        + bytes(c >> 8 for c in cuts)
        + b"".join(cols)
        + data[n * width :]
    )


def _unpages(data, width, size):
    n = size // width
    require(n >= 2 and len(data) == size + 3 * n, "Invalid SQLite geometry")
    spans = []
    lengths = [0] * 12
    for i, kind in enumerate(data[:n]):
        cut = data[i + n] + 256 * data[i + 2 * n]
        require(
            kind < 6
            and cut <= width
            and ((kind == 0 and cut == 0) or (kind == 1 and cut == 4) or (kind >= 2 and cut >= 8)),
            "Invalid page directory",
        )
        lengths[kind] += cut
        lengths[kind + 6] += width - cut
        spans.append((kind, cut))
    starts = []
    pos = 3 * n
    for length in lengths:
        starts.append(pos)
        pos += length
    out = bytearray()
    for kind, cut in spans:
        for k, length in ((kind, cut), (kind + 6, width - cut)):
            start = starts[k]
            out.extend(data[start : start + length])
            starts[k] += length
    out.extend(data[pos:])
    return bytes(out)
