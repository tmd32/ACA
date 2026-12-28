"""Bounded GLB hints for AC25. All content outside named byte ranges is opaque.

Only the encoder parses metadata. No files, URIs or extensions are resolved.
"""

from __future__ import annotations

import json
import struct
from bisect import bisect_right
from compression import zstd
from typing import NamedTuple

from . import mesh as m
from .core import BLOCK

MAGIC = b"glTF\x02\x00\x00\x00"
HEADER = struct.Struct("<8sII4s")
CHUNK = struct.Struct("<I4s")
MAX_DOCUMENTS = 128
MAX_METADATA = 2 * BLOCK
MIN_ARRAY = 256
WIDTH = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
LANES = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


class Field(NamedTuple):
    offset: int
    count: int
    width: int
    lanes: int
    scalar: bool
    link: int | None = None

    @property
    def size(self):
        return self.count * self.width * self.lanes


class Coding(NamedTuple):
    mode: int
    body: bytes
    cost: int
    unique: int = 0
    auxiliary: int = 0
    ids: int = 0


def probe(data):
    return MAGIC in data


def _num(x):
    return type(x) is int and 0 <= x <= 0xFFFFFFFF


def _item(table, i):
    if _num(i) and i < len(table) and type(table[i]) is dict:
        return table[i]
    return {}


def _field(a, views, base, length):
    if not isinstance(a, dict) or "sparse" in a:
        return
    v = _item(views, a.get("bufferView"))
    if type(v.get("buffer")) is not int or v["buffer"] != 0:
        return
    component, kind = a.get("componentType"), a.get("type")
    if (
        type(component) is not int
        or component not in WIDTH
        or type(kind) is not str
        or kind not in LANES
    ):
        return
    w, k = WIDTH[component], LANES[kind]
    off, total = v.get("byteOffset", 0), v.get("byteLength")
    start, n = a.get("byteOffset", 0), a.get("count")
    stride = v.get("byteStride", w * k)
    if not all(map(_num, (off, total, start, n, stride))):
        return
    if not (
        1 <= n <= m.MAX_ID_COUNT
        and w * k <= stride <= m.MAX_STRIDE
        and off + total <= length
        and start + (n - 1) * stride + w * k <= total
    ):
        return
    if stride != w * k:
        # Whole rows, including padding. Interleaved attributes must agree
        # on a single range. Overlap is eliminated before any transforms run.
        lead = start % stride
        if stride % 4 or lead + w * k > stride or start - lead + n * stride > total:
            return
        return Field(base + off + start - lead, n, 4, stride // 4, False)
    return Field(base + off + start, n, w, k, k == 1 and component in (5121, 5123, 5125))


def _hints(doc, base, length):
    if type(doc) is not dict:
        return []
    views, acc = doc.get("bufferViews"), doc.get("accessors")
    buffers = doc.get("buffers")
    if not all(type(v) is list and 0 < len(v) <= m.MAX_SPANS for v in (views, acc, buffers)):
        return []
    first = _item(buffers, 0)
    declared = first.get("byteLength")
    if "uri" in first or not _num(declared) or not 0 < declared <= length:
        return []
    fields = [_field(a, views, base, declared) for a in acc]
    meshes = doc.get("meshes")
    for obj in meshes if type(meshes) is list else ():
        if type(obj) is not dict or type(obj.get("primitives")) is not list:
            continue
        for p in obj["primitives"]:
            if (
                type(p) is not dict
                or p.get("mode", 4) != 4
                or type(p.get("attributes")) is not dict
            ):
                continue
            i = p.get("indices")
            if not _num(i) or i >= len(fields):
                continue
            ids = fields[i]
            if ids is None or not ids.scalar or ids.count % 3 or ids.size < MIN_ARRAY:
                continue
            for j in p["attributes"].values():
                if _num(j) and j < len(fields) and (row := fields[j]) and not row.scalar:
                    if (
                        row.width == 4
                        and row.lanes <= 4
                        and row.count <= m.MAX_ROWS
                        and ids.count <= 12 * row.count
                    ):
                        fields[j] = row._replace(link=ids.offset)
    return [f for f in fields if f and f.size >= MIN_ARRAY]


def fields(data, logical_size=None):
    total = len(data) if logical_size is None else logical_size
    cursor = 0
    remaining = MAX_METADATA
    ranges = []
    for _ in range(MAX_DOCUMENTS):
        start = data.find(MAGIC, cursor)
        if start < 0 or start + 28 > len(data):
            break
        cursor = start + len(MAGIC)
        _, length, j, kind = HEADER.unpack_from(data, start)
        if (
            kind != b"JSON"
            or j % 4
            or j < 4
            or j > min(remaining, BLOCK)
            or j + 28 > length
            or start + length > total
            or start + j + 28 > len(data)
        ):
            continue
        base = start + 28 + j
        n, t = CHUNK.unpack_from(data, base - 8)
        if t != b"BIN\x00" or n % 4 or n + j + 28 > length:
            continue
        remaining -= j
        raw = data[start + 20 : base - 8]
        if raw.count(b"[") + raw.count(b"{") > 65536:
            continue
        try:
            doc = json.loads(raw.decode("utf-8"))
        except ValueError, RecursionError:
            continue
        ranges.extend(_hints(doc, base, n))
        cursor = start + length
        if len(ranges) >= m.MAX_SPANS:
            break
    accepted = {}
    end = 0
    for r in sorted(ranges, key=lambda f: (f.offset, -f.size, f.link is None)):
        if r.offset >= end:
            accepted[r.offset] = r
            end = r.offset + r.size
            if len(accepted) == m.MAX_SPANS:
                break
    return accepted


class Scene:
    """Address ranges in the original file, before block and chunk sharing."""

    def __init__(self, first, total):
        self.fields = fields(first, total) if first.startswith(MAGIC) else {}
        self.starts = tuple(self.fields)

    def remember(self, runs, source, destination, n):
        if runs:
            scene, offset, at, length = runs[-1]
            if scene is self and offset + length == source and at + length == destination:
                runs[-1] = (self, offset, at, length + n)
                return
        if len(runs) < m.MAX_SPANS:
            runs.append((self, source, destination, n))

    def clip(self, start, end):
        i = max(0, bisect_right(self.starts, start) - 1)
        while i < len(self.starts) and self.starts[i] < end:
            r = self.fields[self.starts[i]]
            stride = r.width * r.lanes
            first = max(0, (start - r.offset + stride - 1) // stride)
            last = min(r.count, (end - r.offset) // stride)
            if (last - first) * stride >= MIN_ARRAY:
                yield r, first, last
            i += 1


def project(runs):
    """Translate disjoint surviving rows to group offsets.

    A reused chunk does not occur a second time in the group. A row that
    crosses a hole remains in the opaque tail. Both fields must survive
    intact before the index stream can be used for traversal.
    """
    complete = {}
    selected = []
    for scene, origin, at, size in runs:
        for r, first, last in scene.clip(origin, origin + size):
            offset = at + r.offset - origin + first * r.width * r.lanes
            if last - first == r.count:
                complete[scene, r.offset] = offset
            selected.append(
                (
                    scene,
                    r._replace(
                        offset=offset,
                        count=last - first,
                        link=r.link if last - first == r.count else None,
                    ),
                )
            )
            if len(selected) >= m.MAX_SPANS:
                break
        if len(selected) >= m.MAX_SPANS:
            break
    return {r.offset: r._replace(link=complete.get((obj, r.link))) for obj, r in selected}


def _price(data):
    return len(zstd.compress(data, level=6))


def _choose(data, w, k, scalar, c, indices=b"", iw=0, *, allow_growth=False, quick=False):
    best = Coding(m.PLAIN, data, _price(data))
    modes = [m.SPLIT, m.DELTA]
    if not quick:
        modes.extend((m.XOR, m.TREND))
    if scalar:
        modes.extend((m.STEP3, m.RANK))
    if indices:
        modes.extend((m.NEAR, m.PARALLEL, m.FOLDED, m.ALIGNED, m.ORDER) if not quick else (m.NEAR,))
    for mode in modes:
        try:
            raw = c.mesh_filter(
                data, w, k, mode, indices if mode >= m.ORDER else b"", iw if mode >= m.ORDER else 0
            )
        except ValueError:
            # Inconsistent topology hints still permit unlinked filters.
            if mode >= m.ORDER:
                break
            raise
        if len(raw) > len(data) and not allow_growth:
            continue
        cost = _price(raw)
        if cost < best.cost:
            best = Coding(mode, raw, cost, 0, len(raw) if mode == m.RANK else 0)
    if not quick and scalar and len(data) >= 768:
        for flag in (0, 1):
            raw = c.mesh_filter(data, w, 1, m.ADJACENT, b"", 0, flag)
            if len(raw) > len(data) and not allow_growth:
                continue
            cost = _price(raw)
            if cost < best.cost:
                best = Coding(m.ADJACENT, raw, cost, 0, len(raw))
    return best


def _intern(raw, w, k, c, *, quick):
    stride = w * k
    pair = c.mesh_distinct(raw, stride)
    if not pair:
        return
    values, ids = pair
    u = len(values) // stride
    iw = m.id_width(u)
    n = len(raw) // stride
    indexed = _choose(ids, iw, 1, True, c, allow_growth=True, quick=quick)
    if len(values) + len(indexed.body) > len(raw):
        return
    walk = w == 4 and k <= 4 and n % 3 == 0 and n <= 12 * u
    vectors = _choose(values, w, k, False, c, ids if walk else b"", iw if walk else 0, quick=quick)
    return Coding(
        vectors.mode,
        indexed.body + vectors.body,
        indexed.cost + vectors.cost,
        u,
        len(indexed.body),
        indexed.mode,
    )


def _layout(data, choices):
    # Emit plain records only when a following or preceding traversal needs them.
    links = {r.link for r, code in choices if code.mode >= m.ORDER and not code.unique}
    selected = [(r, c) for r, c in choices if r.offset in links or c.mode != m.PLAIN or c.unique]
    if not selected:
        return
    numbers = {r.offset: i + 1 for i, (r, _) in enumerate(selected)}
    header = bytearray(m.U32.pack(len(selected)))
    untouched = []
    view = memoryview(data)
    pos = covered = linked = interned = ranked = 0
    for r, code in selected:
        ref = numbers[r.link] if code.mode >= m.ORDER and not code.unique else 0
        header.extend(
            m.SPAN.pack(
                r.offset,
                r.count,
                code.unique,
                ref,
                code.auxiliary,
                r.width,
                r.lanes,
                code.mode,
                code.ids,
            )
        )
        untouched.append(view[pos : r.offset])
        pos = r.offset + r.size
        covered += r.size
        linked += int(code.mode >= m.ORDER)
        interned += int(bool(code.unique))
        ranked += int(code.mode in m.RANKED or code.ids in m.RANKED)
    body = b"".join([header, *(q.body for _, q in selected), *untouched, view[pos:]])
    return body, dict(
        arrays=len(selected),
        covered_bytes=covered,
        traversals=linked,
        dictionaries=interned,
        ranked_arrays=ranked,
        transformed_bytes=len(body),
    )


def transform(data, kernels, *, quick=False, projection=None, strategy="all"):
    if not 1 <= len(data) <= m.MAX_GROUP or not hasattr(kernels, "mesh_filter"):
        return
    arrays = projection or fields(data)
    choices = []
    for r in arrays.values():
        if strategy == "indices" and not r.scalar:
            continue
        raw = data[r.offset : r.offset + r.size]
        index = arrays.get(r.link) if strategy == "all" else None
        ids = b""
        iw = 0
        if index and index.scalar and index.count % 3 == 0 and index.count <= 12 * r.count:
            ids = data[index.offset : index.offset + index.size]
            iw = index.width
        chosen = _choose(raw, r.width, r.lanes, r.scalar, kernels, ids, iw, quick=quick)
        if not r.scalar and r.width * r.lanes >= 4 and r.count >= 64:
            interned = _intern(raw, r.width, r.lanes, kernels, quick=quick)
            if interned and interned.cost < chosen.cost:
                chosen = interned
        choices.append((r, chosen))
    return _layout(data, choices)
