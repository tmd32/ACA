"""ACA6 through AC26 independent groups, adaptive transforms and content-defined reuse."""

from __future__ import annotations

import hashlib
import lzma
import struct
import sys
import time
from collections import Counter, OrderedDict, deque
from compression import zstd
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import contextmanager
from pathlib import Path
from threading import Lock

from . import (
    alphabets,
    cost,
    decimals,
    deflate,
    dictionaries,
    distant,
    edits,
    geometry,
    grids,
    indexes,
    integers,
    lexicon,
    markup,
    mesh,
    mesh_wrap,
    midi,
    notation,
    phrases,
    precision,
    relational,
    routing,
    rules,
    shifts,
    signals,
    surfaces,
    tabular,
    tagged,
    templates,
    units16,
    utf8,
    values,
)
from .core import BLOCK, MAX_NAME, ACAError, Inventory, parts, require, walk
from .sharing import signature, similarity
from .structures import JSON, REGIONS, SQLITE, is_structured, reverse_structure, variants

MAGIC6 = b"ACA6\r\n\x1a\n"
MAGIC7 = b"ACA7\r\n\x1a\n"
MAGIC8 = b"ACA8\r\n\x1a\n"
MAGIC9 = b"ACA9\r\n\x1a\n"
MAGIC10 = b"AC10\r\n\x1a\n"
MAGIC11 = b"AC11\r\n\x1a\n"
MAGIC12 = b"AC12\r\n\x1a\n"
MAGIC13 = b"AC13\r\n\x1a\n"
MAGIC14 = b"AC14\r\n\x1a\n"
MAGIC15 = b"AC15\r\n\x1a\n"
MAGIC16 = b"AC16\r\n\x1a\n"
MAGIC17 = b"AC17\r\n\x1a\n"
MAGIC18 = b"AC18\r\n\x1a\n"
MAGIC19 = b"AC19\r\n\x1a\n"
MAGIC20 = b"AC20\r\n\x1a\n"
MAGIC21 = b"AC21\r\n\x1a\n"
MAGIC22 = b"AC22\r\n\x1a\n"
MAGIC23 = b"AC23\r\n\x1a\n"
MAGIC24 = b"AC24\r\n\x1a\n"
MAGIC25 = b"AC25\r\n\x1a\n"
MAGIC26 = b"AC26\r\n\x1a\n"
GROUP = 8 * BLOCK
LONG_GROUP = 128 * BLOCK
LONG_DICT = 64 * BLOCK
PAGE = 256 * 1024
MAX_BINS = 4
MAX_CHUNKS = 65536
GHEAD = struct.Struct("<IIIB32s")
TILE = struct.Struct("<BBI")
PAGE_HEAD = struct.Struct("<II")
SPAN = struct.Struct("<III")
U32 = struct.Struct("<I")
U64 = struct.Struct("<Q")
ZSTD, XZ, MAPPED_ZSTD, MAPPED_XZ = 1, 2, 3, 4
DICT_ZSTD, DICT_MAPPED = 5, 6
WORD_ZSTD, WORD_LZMA = 7, 8
TEMPLATE_ZSTD, TEMPLATE_LZMA = 9, 10
KEYS_ZSTD, KEYS_LZMA = 11, 12
ROWS_ZSTD, ROWS_LZMA = 13, 14
SIGNAL_ZSTD, SIGNAL_LZMA = 15, 16
TAGGED_ZSTD, TAGGED_LZMA = 17, 18
NOTATION_ZSTD, NOTATION_LZMA = 19, 20
TABLE_ZSTD, TABLE_LZMA = 21, 22
INDEX_ZSTD, INDEX_LZMA = 23, 24
INTEGER_ZSTD, INTEGER_LZMA = 25, 26
VALUE_ZSTD, VALUE_LZMA = 27, 28
DECIMAL_ZSTD, DECIMAL_LZMA = 29, 30
GRID_ZSTD, GRID_LZMA = 31, 32
PHRASES = 33
UTF8_ZSTD, UTF8_ANS = 34, 35
UNITS16_ZSTD, UNITS16_ANS = 36, 37
SURFACE_ANS = 38
ALPHABET_ZSTD, ALPHABET_ANS = 39, 40
EDITS = 41
PRECISION_ZSTD, PRECISION_ANS, PRECISION_HEADS = 42, 43, 44
DEFLATE_ZSTD, DEFLATE_LZMA = 45, 46
SHIFTS_ANS = 47
MESH_ZSTD, MESH_LZMA = 48, 49
MESH_WRAP_ZSTD, MESH_WRAP_LZMA = 50, 51
MIDI_ZSTD, MIDI_LZMA = 52, 53
METHODS = (
    "raw",
    "zstd",
    "lzma2",
    "mapped_zstd",
    "mapped_lzma2",
    "dict_zstd",
    "dict_mapped",
    "word_zstd",
    "word_lzma2",
    "template_zstd",
    "template_lzma2",
    "keys_zstd",
    "keys_lzma2",
    "rows_zstd",
    "rows_lzma2",
    "signal_zstd",
    "signal_lzma2",
    "tagged_zstd",
    "tagged_lzma2",
    "notation_zstd",
    "notation_lzma2",
    "table_zstd",
    "table_lzma2",
    "indexes_zstd",
    "indexes_lzma2",
    "integers_zstd",
    "integers_lzma2",
    "values_zstd",
    "values_lzma2",
    "decimals_zstd",
    "decimals_lzma2",
    "grids_zstd",
    "grids_lzma2",
    "phrases_ans",
    "utf8_zstd",
    "utf8_ans",
    "units16_zstd",
    "units16_ans",
    "surfaces_ans",
    "alphabets_zstd",
    "alphabets_ans",
    "edits_group",
    "precision_zstd",
    "precision_ans",
    "precision_heads",
    "deflate_zstd",
    "deflate_lzma2",
    "shifts_ans",
    "mesh_zstd",
    "mesh_lzma2",
    "mesh_wrap_zstd",
    "mesh_wrap_lzma2",
    "midi_zstd",
    "midi_lzma2",
)
# Keep version gates for dictionaries, patch records and group methods in
# one registry. Reader and fit reject an unknown signature before using it.
_FORMATS = {
    MAGIC6: (6, MAPPED_XZ),
    MAGIC7: (7, MAPPED_XZ),
    MAGIC8: (8, DICT_MAPPED),
    MAGIC9: (9, WORD_LZMA),
    MAGIC10: (10, TEMPLATE_LZMA),
    MAGIC11: (11, NOTATION_LZMA),
    MAGIC12: (12, TABLE_LZMA),
    MAGIC13: (13, INDEX_LZMA),
    MAGIC14: (14, INTEGER_LZMA),
    MAGIC15: (15, VALUE_LZMA),
    MAGIC16: (16, DECIMAL_LZMA),
    MAGIC17: (17, GRID_LZMA),
    MAGIC18: (18, UTF8_ANS),
    MAGIC19: (19, UNITS16_ANS),
    MAGIC20: (20, ALPHABET_ANS),
    MAGIC21: (21, EDITS),
    MAGIC22: (22, PRECISION_HEADS),
    MAGIC23: (23, DEFLATE_LZMA),
    MAGIC24: (24, SHIFTS_ANS),
    MAGIC25: (25, MESH_WRAP_LZMA),
    MAGIC26: (26, MIDI_LZMA),
}
VERSION = {key: row[0] for key, row in _FORMATS.items()}
METHOD_LIMIT = {key: row[1] for key, row in _FORMATS.items()}
SPECIAL = {
    WORD_ZSTD: ("word_frame", ZSTD),
    WORD_LZMA: ("word_frame", XZ),
    SIGNAL_ZSTD: ("signal_frame", ZSTD),
    SIGNAL_LZMA: ("signal_frame", XZ),
    TAGGED_ZSTD: ("tagged_frame", ZSTD),
    TAGGED_LZMA: ("tagged_frame", XZ),
    NOTATION_ZSTD: ("notation_frame", ZSTD),
    NOTATION_LZMA: ("notation_frame", XZ),
    PHRASES: ("phrase_frame", 3),
    UTF8_ZSTD: ("utf8_frame", ZSTD),
    UTF8_ANS: ("utf8_frame", 3),
    UNITS16_ZSTD: ("units16_frame", ZSTD),
    UNITS16_ANS: ("units16_frame", 3),
    ALPHABET_ZSTD: ("alphabet_frame", ZSTD),
    ALPHABET_ANS: ("alphabet_frame", 3),
}
LAYOUTS = {
    TEMPLATE_ZSTD: (templates, "untemplate", ZSTD),
    TEMPLATE_LZMA: (templates, "untemplate", XZ),
    KEYS_ZSTD: (markup, "unkeys", ZSTD),
    KEYS_LZMA: (markup, "unkeys", XZ),
    ROWS_ZSTD: (relational, "unrows", ZSTD),
    ROWS_LZMA: (relational, "unrows", XZ),
    TABLE_ZSTD: (tabular, "untable", ZSTD),
    TABLE_LZMA: (tabular, "untable", XZ),
    INDEX_ZSTD: (indexes, "unranked", ZSTD),
    INDEX_LZMA: (indexes, "unranked", XZ),
    INTEGER_ZSTD: (integers, "unintegers", ZSTD),
    INTEGER_LZMA: (integers, "unintegers", XZ),
    VALUE_ZSTD: (values, "unvalues", ZSTD),
    VALUE_LZMA: (values, "unvalues", XZ),
    DECIMAL_ZSTD: (decimals, "undecimals", ZSTD),
    DECIMAL_LZMA: (decimals, "undecimals", XZ),
    GRID_ZSTD: (grids, "ungrids", ZSTD),
    GRID_LZMA: (grids, "ungrids", XZ),
    DEFLATE_ZSTD: (deflate, "undeflate", ZSTD),
    DEFLATE_LZMA: (deflate, "undeflate", XZ),
    MESH_ZSTD: (mesh, "unmesh", ZSTD),
    MESH_LZMA: (mesh, "unmesh", XZ),
    MESH_WRAP_ZSTD: (mesh_wrap, "unmesh", ZSTD),
    MESH_WRAP_LZMA: (mesh_wrap, "unmesh", XZ),
    MIDI_ZSTD: (midi, "unmidi", ZSTD),
    MIDI_LZMA: (midi, "unmidi", XZ),
}
FILTERS = [dict(id=lzma.FILTER_LZMA2, dict_size=GROUP)]
STRENGTH = [dict(id=lzma.FILTER_LZMA2, preset=7 | lzma.PRESET_EXTREME, dict_size=GROUP)]
TEXT_FILTERS = [dict(STRENGTH[0], lc=4, pb=0)]


def _gear():
    x = 0x491E655D
    for _ in range(256):
        x = (1664525 * x + 1013904223) & 0xFFFFFFFF
        yield x >> 16


GEAR = tuple(_gear())


def boundaries(data):
    """Yield offsets after 16–256 KiB slices. Restart at every input block."""
    require(0 < len(data) <= BLOCK, "Bad slice input")
    if hasattr(rules.kernels, "boundaries"):
        for (end,) in U32.iter_unpack(rules.kernels.boundaries(data)):
            yield end
    else:
        start = 0
        while start + 16384 < len(data):
            pos = start + 16384 - 16
            stop = min(len(data), start + 262144)
            h = 0
            while pos < stop:
                h = ((h << 1) + GEAR[data[pos]]) & 65535
                pos += 1
                if pos >= start + 16384 and not h:
                    break
            if pos == len(data):
                break
            yield pos
            start = pos
    yield len(data)


def _decoder(kind, wide, dictionary=None):
    if kind in (XZ, MAPPED_XZ):
        filters = [dict(id=lzma.FILTER_LZMA2, dict_size=LONG_DICT)] if wide else FILTERS
        return lzma.LZMADecompressor(format=lzma.FORMAT_RAW, filters=filters)
    return zstd.ZstdDecompressor(
        zstd_dict=dictionary,
        options={zstd.DecompressionParameter.window_log_max: 27 if wide else 25},
    )


def _read_frame(dec, data, limit):
    """Give portable inverse trials and CLI restores the same failure contract as native."""
    try:
        return dec.decompress(data, limit)
    except (lzma.LZMAError, zstd.ZstdError) as exc:
        raise ACAError("Invalid solid frame") from exc


def _inflate(frame, limit, kind=ZSTD, *, wide=False):
    dec = _decoder(kind, wide)
    data = _read_frame(dec, frame, limit + 1)
    require(dec.eof and not dec.unused_data and len(data) <= limit, "Invalid solid frame")
    return data


def _read_tiles(read, size):
    count = (size + BLOCK - 1) // BLOCK
    tiles = [None] * count
    for _ in range(count):
        slot, depth, length = TILE.unpack(read(TILE.size))
        require(
            slot < count and tiles[slot] is None and depth <= rules.MAX_CODE,
            "Invalid tile index or code",
        )
        n = min(BLOCK, size - slot * BLOCK)
        require(0 < length <= 3 * n + 8192, "Bad tile length")
        code = read(depth) if depth else b""
        body = read(length)
        if code and code[0] in (JSON, SQLITE, REGIONS):
            block = reverse_structure(body, code, n, rules.kernels)
        else:
            require(length == n, "Bad tile body")
            block = rules.inverse(body, rules.parse(code, False), None) if code else body
        require(len(block) == n, "Wrong tile expansion")
        tiles[slot] = block
    return tiles


def _unmap(data, size, *, digest=None):
    pos = 0

    def read(n):
        nonlocal pos
        pos += n
        require(pos <= len(data), "Truncated tile")
        return data[pos - n : pos]

    tiles = _read_tiles(read, size)
    require(pos == len(data), "Trailing solid data")
    return _Tiles(tiles, size, digest) if digest is not None else b"".join(tiles)


class _Tiles:
    """Keep verified tiles separate to avoid a second large allocation and copy."""

    def __init__(self, tiles, size, digest):
        sha = hashlib.sha256()
        for tile in tiles:
            sha.update(tile)
        require(
            sha.digest() == digest and sum(map(len, tiles)) == size, "Solid group checksum mismatch"
        )
        self.tiles = tiles
        self.size = size

    def __len__(self):
        return self.size

    def write(self, out, pos, count):
        while count:
            i, offset = divmod(pos, BLOCK)
            n = min(count, BLOCK - offset)
            chunk = memoryview(self.tiles[i])[offset : offset + n]
            require(len(chunk) == n and out.write(chunk) == n, "Short restore write")
            count -= n
            pos += n


def _decode_tiles(kind, frame, size, digest, dictionary=None):
    dec = _decoder(kind, True, dictionary)
    remaining = LONG_GROUP + LONG_GROUP // 4

    def read(n):
        nonlocal frame, remaining
        remaining -= n
        require(remaining >= 0 and not dec.eof, "Invalid solid expansion length")
        block = _read_frame(dec, frame, n)
        frame = b""
        require(len(block) == n, "Truncated solid tile")
        return block

    if kind in (MAPPED_ZSTD, MAPPED_XZ):
        tiles = _read_tiles(read, size)
    else:
        tiles = [read(min(BLOCK, size - i)) for i in range(0, size, BLOCK)]
    if not dec.eof:
        require(not _read_frame(dec, b"", 1), "Trailing solid data")
    require(dec.eof and not dec.unused_data, "Invalid solid frame")
    return _Tiles(tiles, size, digest)


def expand(
    kind,
    frame,
    size,
    digest,
    *,
    wide=False,
    sliced=False,
    banks=None,
    direct=True,
    telemetry=None,
    pipeline=False,
):
    bound = LONG_GROUP if wide else GROUP
    dictionary = None
    if kind in (PRECISION_ZSTD, PRECISION_ANS, PRECISION_HEADS):
        require(wide and 0 < len(frame) <= size <= precision.MAX_GROUP, "Invalid numeric group")
        entropy = kind - PRECISION_ZSTD
        native = direct and hasattr(rules.kernels, "unprecision")
        result = precision.inverse(frame, size, entropy, rules.kernels if native else None)
        require(hashlib.sha256(result).digest() == digest, "Numeric group checksum mismatch")
        if telemetry is not None:
            telemetry.append(("native_" if native else "stream_") + METHODS[kind])
        return result
    if kind == EDITS:
        require(wide, "Edit groups require wide routing")
        nested = []
        result = edits.inverse(frame, size, direct=direct, telemetry=nested)
        require(
            len(result) == size and hashlib.sha256(result).digest() == digest,
            "Edit group checksum mismatch",
        )
        if telemetry is not None:
            native = (
                direct
                and hasattr(rules.kernels, "assemble_edits")
                and all(name.startswith("native_") for name in nested)
            )
            telemetry.append(("native_" if native else "stream_") + METHODS[kind])
        return result
    if kind == SHIFTS_ANS:
        require(wide, "Shifted copies require a wide group")
        native = direct and hasattr(rules.kernels, "unshifts")
        result = shifts.inverse(frame, size, rules.kernels if native else None)
        require(hashlib.sha256(result).digest() == digest, "Shift checksum mismatch")
        if telemetry is not None:
            telemetry.append(("native_" if native else "stream_") + METHODS[kind])
        return result
    if kind == SURFACE_ANS:
        require(wide and 0 < len(frame) <= size <= surfaces.MAX_GROUP, "Invalid surface group")
        native = direct and hasattr(rules.kernels, "unsurface")
        result = surfaces.inverse(frame, size, rules.kernels if native else None)
        require(hashlib.sha256(result).digest() == digest, "Surface checksum mismatch")
        if telemetry is not None:
            telemetry.append(("native_" if native else "stream_") + METHODS[kind])
        return result
    if kind in LAYOUTS:
        layout, inverse, tag = LAYOUTS[kind]
        require(wide and 0 < len(frame) <= size <= layout.MAX_GROUP, "Invalid layout group")
        cap = layout.limit(size)
        body = None
        if direct and hasattr(rules.kernels, "frame_decode"):
            try:
                body = rules.kernels.frame_decode(tag, bytes(frame), cap, True, b"")
            except ValueError as exc:
                raise ACAError(f"Invalid native {METHODS[kind]} frame") from exc
        native = body is not None and hasattr(rules.kernels, inverse)
        if body is None:
            body = _inflate(frame, cap, tag, wide=True)
        result = layout.inverse(body, size, rules.kernels if direct else None)
        require(hashlib.sha256(result).digest() == digest, f"{METHODS[kind]} checksum mismatch")
        if telemetry is not None:
            telemetry.append(("native_" if native else "stream_") + METHODS[kind])
        return result
    if kind in SPECIAL:
        name, tag = SPECIAL[kind]
        binary = name == "signal_frame"
        marked = name == "tagged_frame"
        numeric = name == "notation_frame"
        if name == "alphabet_frame":
            require(size <= alphabets.MAX_GROUP, "Excess alphabet group size")
        if name == "utf8_frame":
            require(size <= utf8.MAX_GROUP, "Excess UTF-8 group size")
        if name == "units16_frame":
            require(size <= units16.MAX_GROUP, "Excess 16-bit group size")
        require(
            wide and 0 < len(frame) <= size <= (signals.MAX_GROUP if binary else bound),
            "Invalid specialized group",
        )
        native = direct and hasattr(rules.kernels, name)
        joined = False
        try:
            if native:
                start = getattr(rules.kernels, "pipeline_frame", None) if pipeline else None
                if start and name in _PIPE_LAYOUT:
                    data = start(_PIPE_LAYOUT[name], tag, frame, size)
                    joined = data is not None
                if not joined:
                    data = getattr(rules.kernels, name)(tag, frame, size)
                if data is None:
                    native = False
            if not native and kind == PHRASES:
                data = phrases.inverse(frame, size, rules.kernels)
            elif not native and name == "alphabet_frame":
                data = alphabets.inverse(frame, size, kind == ALPHABET_ANS, rules.kernels)
            elif not native and name in ("utf8_frame", "units16_frame"):
                tokens = (
                    phrases.decode_tokens(frame, size, rules.kernels)
                    if kind in (UTF8_ANS, UNITS16_ANS)
                    else _inflate(frame, size - 1, ZSTD, wide=True)
                )
                inverse = (
                    getattr(rules.kernels, "unutf8", utf8.inverse)
                    if name == "utf8_frame"
                    else getattr(rules.kernels, "ununits16", units16.inverse)
                )
                data = inverse(tokens, size)
            elif not native and binary:
                n = signals.limit(size) - size
                require(n < len(frame), "Short tile descriptions")
                body = _inflate(memoryview(frame)[n:], size, tag, wide=True)
                data = signals.inverse(
                    bytes(frame[:n]) + body, size, rules.kernels if direct else None
                )
            elif not native:
                n = size
                if numeric:
                    n, frame, config = notation.unpack(frame, size)
                elif marked:
                    require(len(frame) > 4, "Short tagged frame")
                    n = U32.unpack_from(frame)[0]
                    require(4 < n < size, "Invalid tagged size")
                    frame = memoryview(frame)[4:]
                body = _inflate(frame, n - 1, tag, wide=True)
                data = (
                    rules.kernels.unwords(body, n)
                    if hasattr(rules.kernels, "unwords")
                    else lexicon.inverse(body, n)
                )
                if numeric:
                    data = notation.inverse(data, size, *config)
                elif marked:
                    data = tagged.inverse(data, size)
        except ValueError as exc:
            raise ACAError("Invalid specialized frame") from exc
        if telemetry is not None:
            prefix = "native_pipeline_" if joined else "native_" if native else "stream_"
            telemetry.append(prefix + METHODS[kind])
        require(
            len(data) == size and hashlib.sha256(data).digest() == digest,
            "Specialized group checksum mismatch",
        )
        return data
    if kind in (DICT_ZSTD, DICT_MAPPED):
        require(wide and banks and 4 < len(frame) <= size, "Missing solid dictionary")
        idx = U32.unpack_from(frame)[0]
        require(idx in banks, "Unknown solid dictionary")
        dictionary = banks[idx]
        frame = memoryview(frame)[4:]
        kind = ZSTD if kind == DICT_ZSTD else MAPPED_ZSTD
    require(0 < size <= bound and 0 < len(frame) <= size and 0 <= kind <= 4, "Invalid solid group")
    if wide and kind:
        if direct and hasattr(rules.kernels, "frame_decode"):
            mapped = kind in (MAPPED_ZSTD, MAPPED_XZ)
            codec = 2 if kind in (XZ, MAPPED_XZ) else 1
            limit = (
                min(
                    160 * BLOCK,
                    3 * size + ((size + BLOCK - 1) // BLOCK) * (8192 + rules.MAX_CODE + TILE.size),
                )
                if mapped
                else size
            )
            try:
                body = rules.kernels.frame_decode(
                    codec,
                    bytes(frame),
                    limit,
                    mapped,
                    dictionary.dict_content if dictionary else b"",
                )
            except ValueError:
                require(False, "Invalid native solid frame")
            if body is not None:
                if telemetry is not None:
                    telemetry.append("native_lzma2" if codec == 2 else "native_zstd")
                if mapped:
                    tiles = _unmap(body, size, digest=digest)
                    return tiles if sliced else b"".join(tiles.tiles)
                if sliced:
                    view = memoryview(body)
                    return _Tiles(
                        [view[i : i + BLOCK] for i in range(0, size, BLOCK)], size, digest
                    )
                require(
                    len(body) == size and hashlib.sha256(body).digest() == digest,
                    "Solid group checksum mismatch",
                )
                return body
        if telemetry is not None:
            telemetry.append("stream_lzma2" if kind in (XZ, MAPPED_XZ) else "stream_zstd")
        tiles = _decode_tiles(kind, frame, size, digest, dictionary)
        return tiles if sliced else b"".join(tiles.tiles)
    if not kind:
        data = frame
    elif kind in (ZSTD, XZ):
        data = _inflate(frame, size, kind, wide=wide)
    else:
        limit = 3 * size + 8 * (8192 + rules.MAX_CODE + TILE.size)
        data = _unmap(_inflate(frame, limit, kind, wide=wide), size)
    require(
        len(data) == size and hashlib.sha256(data).digest() == digest,
        "Solid group checksum mismatch",
    )
    return data


def _layout(block, program):
    if not program:
        return b"", block
    if is_structured(program):
        options = variants(block, program["ops"][0])
    else:
        options = [rules.transform(block, program, None)]
    best = None
    for code, body in options:
        if not code or len(body) > 3 * len(block) + 8192:
            continue
        cost = len(zstd.compress(body, level=3))
        if best is None or cost < best[0]:
            best = cost, code, body
    if best is None:
        return b"", block
    # Leave incompressible regions alone when only a tiny trial gain is plausible.
    if best[0] > len(zstd.compress(block, level=3)) * 1.10:
        return b"", block
    return best[1:]


def _map(data, program, *, wide=False):
    tiles = [data[i : i + BLOCK] for i in range(0, len(data), BLOCK)]
    order = list(range(len(tiles)))
    if len(tiles) > 2 and not wide:
        shapes = list(map(signature, tiles))
        for i in range(1, len(tiles) - 1):
            best = max(
                range(i, len(tiles)),
                key=lambda j: similarity(shapes[order[i - 1]], shapes[order[j]]),
            )
            order[i], order[best] = order[best], order[i]
    used = 0
    result = []
    for i in order:
        code, body = _layout(tiles[i], program)
        used += bool(code)
        result.extend((TILE.pack(i, len(code), len(body)), code, body))
    if not used and order == sorted(order):
        return None
    if wide and sum(map(len, result)) > LONG_GROUP + LONG_GROUP // 4:
        return None
    return b"".join(result), used


def _long_frame(data):
    p = zstd.CompressionParameter
    return zstd.compress(
        data,
        options={
            p.compression_level: 19,
            p.window_log: 27,
            p.chain_log: 26,
            p.hash_log: 24,
            p.enable_long_distance_matching: 1,
        },
    )


def long_compress(data, program, deep, store=False, *, dictionary=None):
    """Keep a common history across similar files and their transformed fields."""
    best = (0, data, 0)
    alternative = None
    if store:
        return best if dictionary is None else (best, None)
    if dictionary is not None:
        number, blob = dictionary
        bank = zstd.ZstdDict(blob)

    # Avoid a large match table for very short tails.
    def compete(buf, mapped, used):
        nonlocal best, alternative
        packed = _long_frame(buf) if len(buf) > GROUP else zstd.compress(buf, level=19)
        if len(packed) < len(best[1]):
            best = MAPPED_ZSTD if mapped else ZSTD, packed, used
        if dictionary is not None:
            frame = zstd.compress(buf, level=19, zstd_dict=bank.as_undigested_dict)
            if len(frame) + 4 < len(best[1]) and (
                alternative is None or len(frame) + 4 < len(alternative[1])
            ):
                alternative = DICT_MAPPED if mapped else DICT_ZSTD, U32.pack(number) + frame, used
        if deep:
            strength = [
                dict(
                    id=lzma.FILTER_LZMA2,
                    preset=9 | lzma.PRESET_EXTREME,
                    dict_size=min(LONG_DICT, max(GROUP, len(buf))),
                )
            ]
            frame = lzma.compress(buf, format=lzma.FORMAT_RAW, filters=strength)
            if len(frame) < len(best[1]):
                best = MAPPED_XZ if mapped else XZ, frame, used

    compete(data, False, 0)
    layout = _map(data, program, wide=True)
    if layout:
        compete(layout[0], True, layout[1])
    if dictionary is not None:
        if alternative and len(alternative[1]) >= len(best[1]):
            alternative = None
        return best, alternative
    return best


def _similar_files(entries, by_extension, monitor, edit_groups=()):
    """Directories first. Group by recipe, then order bounded batches by structural affinity."""
    families = {}
    for e in entries:
        if e.kind == "D":
            yield e
        elif e.kind == "F":
            families.setdefault(e.plan_group(by_extension), []).append(e)
    for group, files in families.items():
        for start in range(0, len(files), 64):
            batch = files[start : start + 64]
            shapes = {}
            for i, entry in enumerate(batch):
                monitor.tick("match", files=start + i)
                if entry.size:
                    n = min(8192, entry.size)
                    offsets = sorted({0, (entry.size - n) // 2, entry.size - n})
                    shapes[i] = signature(b"".join(entry.read(pos, n) for pos in offsets))
                else:
                    yield entry
            if shapes:
                pending = shapes.copy()
                i = next(iter(pending))
                order = []
                while True:
                    prior = pending.pop(i)
                    order.append(i)
                    if not pending:
                        break
                    i = max(pending, key=lambda k: similarity(prior, pending[k]))
                if group in edit_groups and len(order) >= 3:
                    from . import edit_search

                    order = edit_search.promote(batch, shapes, order, monitor)
                for i in order:
                    yield batch[i]


def compress(data, program, deep, store=False):
    """Run each candidate on an entire bounded group. Include framing in the cost."""
    best = (0, data, 0)
    if store:
        return best

    def compete(buf, mapped, used):
        nonlocal best
        compressed = zstd.compress(buf, level=19)
        if len(compressed) < len(best[1]):
            best = (MAPPED_ZSTD if mapped else ZSTD, compressed, used)
        if deep:
            packed = lzma.compress(buf, format=lzma.FORMAT_RAW, filters=STRENGTH)
            if len(packed) < len(best[1]):
                best = (MAPPED_XZ if mapped else XZ, packed, used)

    compete(data, False, 0)
    layout = _map(data, program)
    if layout:
        compete(layout[0], True, layout[1])
    if deep and best[0] in (XZ, MAPPED_XZ):
        # LZMA2 carries the literal and position context in the frame. Compete
        # on the current winning layout, keeping the decoder and window unchanged.
        buf = layout[0] if best[0] == MAPPED_XZ else data
        if len(best[1]) * 4 < len(buf):
            alternative = lzma.compress(buf, format=lzma.FORMAT_RAW, filters=TEXT_FILTERS)
            if len(alternative) < len(best[1]):
                best = best[0], alternative, best[2]
    return best


class Cluster:
    """Match prior extents. Feed new bytes to at most four open group buffers."""

    def __init__(self, submit, cdc, *, wide=False, group_mib=None):
        self.submit = submit
        self.cdc = cdc
        self.wide = wide
        self.capacity = (group_mib or 128) * BLOCK if wide else GROUP
        self.open = OrderedDict()
        self.chunk_index = OrderedDict()
        self.related = {}
        self.scenes = {}
        self.blocks = {}
        self.next_id = 0
        self.stats = Counter()

    def flush(self, idx):
        group, _, _, data = self.open.pop(idx)
        self.submit(idx, group, bytes(data))

    def finish(self):
        while self.open:
            self.flush(next(iter(self.open)))

    def start_file(self, group, size, first):
        """Avoid splitting an unrelated large file across two word models."""
        if not self.wide or not self.open or not first:
            return
        key, _, _, data = next(iter(self.open.values()))
        room = self.capacity - len(data)
        if (
            key != group
            or size > self.capacity
            or not len(first) <= room < size
            or min(size, len(data)) < max(2 * BLOCK, self.capacity // 4)
        ):
            return
        # Contrast the candidate with equally sized windows near both edges.
        # signature reads at most 24 KiB. Never copy the full open buffer.
        probe = signature(first)
        n = len(first)
        with memoryview(data) as view:
            if any(similarity(probe, signature(window)) >= 2.0 for window in (view[:n], view[-n:])):
                return
        del data
        # Only the staging buffer closes. The global block index and content
        # chunks remain eligible for reuse in this and subsequent files.
        self.finish()
        self.stats["boundary_splits"] += 1

    def choose(self, group, folder, data):
        sketch = None if self.wide else signature(data)
        # Prefer similar content across sibling directories. Keep dissimilar
        # families apart without holding one large buffer per directory.
        options = []
        for idx, (key, path, shape, buf) in self.open.items():
            if key != group or len(buf) + len(data) > self.capacity:
                continue
            if self.wide:
                return idx
            score = similarity(sketch, shape)
            if path == folder or score >= 5 or len(buf) < BLOCK:
                options.append((score + int(path == folder), idx))
        if options:
            idx = max(options)[1]
            self.open.move_to_end(idx)
            return idx
        if len(self.open) >= (1 if self.wide else MAX_BINS):
            self.flush(next(iter(self.open)))
        idx = self.next_id
        require(idx < 2**32, "Too many groups")
        self.next_id += 1
        self.open[idx] = (group, folder, sketch, bytearray())
        return idx

    def add(
        self,
        group,
        folder,
        data,
        *,
        split=False,
        align_utf8=False,
        align_units=False,
        related=(),
        scene=None,
        source_offset=0,
    ):
        digest = hashlib.sha256(data).digest()
        if digest in self.blocks:
            self.stats["references"] += 1
            self.stats["exact_shared_bytes"] += len(data)
            return self.blocks[digest]
        if split and self.open:
            key, _, _, buf = next(iter(self.open.values()))
            remaining = self.capacity - len(buf)
            if key == group and 0 < remaining < len(data):
                # Test the whole block for exact reuse first. Never recurse on
                # a reused prefix, which might not advance the open buffer.
                del buf
                spans = self.add(
                    group, folder, data[:remaining], scene=scene, source_offset=source_offset
                )
                spans = spans + self.add(
                    group,
                    folder,
                    data[remaining:],
                    scene=scene,
                    source_offset=source_offset + remaining,
                )
                self.blocks[digest] = spans
                return spans
        idx = self.choose(group, folder, data)
        dest = self.open[idx][3]
        start_offset = len(dest)
        spans = []
        start = 0
        stops = boundaries(data) if self.cdc else (len(data),)
        if align_utf8 and self.cdc:
            stops = utf8.aligned_stops(data, stops)
        if align_units and self.cdc:
            stops = (i & ~1 if i < len(data) else i for i in stops)
        for stop in stops:
            piece = memoryview(data)[start:stop]
            key = hashlib.sha256(piece).digest() if self.cdc and len(piece) >= 4096 else None
            prior = self.chunk_index.get(key)
            if prior is not None:
                self.stats["chunk_references"] += 1
                self.stats["chunk_shared_bytes"] += len(piece)
                loc = prior
            else:
                loc = (idx, len(dest), len(piece))
                if scene is not None:
                    scene.remember(
                        self.scenes.setdefault(idx, []),
                        source_offset + start,
                        len(dest),
                        len(piece),
                    )
                dest.extend(piece)
                if key:
                    self.chunk_index[key] = loc
                    if len(self.chunk_index) > MAX_CHUNKS:
                        self.chunk_index.popitem(last=False)
            if spans and spans[-1][0] == loc[0] and spans[-1][1] + spans[-1][2] == loc[1]:
                spans[-1] = (loc[0], spans[-1][1], spans[-1][2] + loc[2])
            else:
                spans.append(loc)
            start = stop
        if related and spans == [(idx, start_offset, len(data))]:
            refs = tuple((offset, n) for k, offset, n in related if k == idx)
            if refs and len(self.related.get(idx, ())) < edits.MAX_PATCHES:
                self.related.setdefault(idx, []).append((start_offset, len(data), refs))
        if not dest:
            self.open.pop(idx)
            self.next_id -= 1
        elif len(dest) == self.capacity:
            self.flush(idx)
        self.blocks[digest] = spans
        return spans


def _pack_charge(size, stored=False):
    """Approximate simultaneous frame builders, including search tables and raw buffers."""
    if stored:
        return size
    # Strong Zstd searches may need ~640 MiB of tables. LZMA2 at the
    # maximum 64 MiB dictionary uses a similar amount. Account separately
    # for the input, transformed stream and retained candidates.
    tables = min(640 * BLOCK, max(96 * BLOCK, size * 10))
    return tables + 3 * size


def _replay_rows(batch, stats):
    """Recheck paired frames after collecting the pending worker results.

    A competing encoder or a wait for the interpreter can inflate a timing.
    Use the fastest of the worker median and two checked serial observations.
    """
    for (_, size, digest, decision), _, _, candidate in batch:
        pair = decision.get("_options")
        if candidate is not None or not pair:
            continue
        stats["rechecked_groups"] += 1
        base = pair[0]["ns"] + pair[0]["inverse_saved_ns"]
        for order in (pair, reversed(pair)):
            for option in order:
                kind, frame, _ = option["choice"]
                start = time.perf_counter_ns()
                data = expand(kind, frame, size, digest, wide=True, sliced=True)
                dt = max(1, time.perf_counter_ns() - start)
                del data
                option["ns"] = min(option["ns"], dt + option["setup"])
                if not option["extra_bytes"]:
                    base = min(base, option["ns"])
        for option in pair:
            option["inverse_saved_ns"] = base - option["ns"]


def _balance_rows(batch, stats):
    """Settle choices while the frames are still inside the pending work budget."""
    options = []
    for meta, _, _, candidate in batch:
        decision = meta[3]
        decision.pop("_batch_key", None)
        choices = decision.pop("_options", None)
        if candidate is None and choices:
            options.append(choices)
        else:
            options.append(None)
    selected = [cost.choose(pair, 0) if pair else None for pair in options]
    picks = selected
    if len(options) >= 2 and all(options):
        stats["joint_batches"] += 1
        stats["joint_groups"] += len(options)
        picks = cost.batch(options)
    for i, opt in enumerate(picks):
        if opt is None:
            continue
        meta, bank, regular, candidate = batch[i]
        if selected[i]["choice"] is not regular:
            stats["rechecked_changes"] += 1
        if opt is not selected[i]:
            stats["joint_changes"] += 1
        batch[i] = (meta, bank, opt["choice"], candidate)
        for field in ("codec", "extra_bytes", "inverse_saved_ns"):
            meta[3][field] = opt[field]


def build(stream, roots, policy, workers, monitor, pack_memory_mib=0):
    inventory = Inventory()
    sha = hashlib.sha256()
    pending = deque()
    budget = pack_memory_mib * BLOCK
    held = peak = parallel = 0
    meta = bytearray()
    kinds = Counter()
    used = unique = processed = spans = 0
    programs = policy.get("programs", {})
    routes = policy.get("routes", {})
    decisions = Counter()
    cost_stats = Counter()
    features = policy.get("features", [])
    template_stats = {}
    refinement_stats = {}
    edit_groups = {
        key
        for key, route in routes.items()
        if route.get("edits") and hasattr(rules.kernels, "edit_anchors")
    }
    prediction = (
        distant.Index(extended=policy.get("optimize", False)) if "predict" in features else None
    )
    skipped_plain = 0
    deep = policy.get("deep", False)
    wide = policy.get("long_range", False)
    shared = policy.get("shared_dict", False)
    banks = {}
    selected_store = policy.get("solid_store", [])

    upgrades = {}

    def emit(b):
        sha.update(b)
        for pending_hash in upgrades.values():
            pending_hash.update(b)
        stream.write(b)

    def page():
        if meta:
            frame = zstd.compress(meta, level=9)
            emit(b"M" + PAGE_HEAD.pack(len(meta), len(frame)))
            emit(frame)
            meta.clear()

    def record(b):
        if len(meta) + len(b) > PAGE:
            page()
        meta.extend(b)

    buffered_extent = None

    def extent(loc=None):
        # Preserve the old 1 MiB on-disk cuts when an aligned read moves
        # by a few bytes. Contiguous file data can span several such reads.
        # Drain before every patch and at EOF. Never span files or groups.
        nonlocal spans, buffered_extent
        if buffered_extent is not None:
            idx, pos, n = buffered_extent
            if loc and n < BLOCK and idx == loc[0] and pos + n == loc[1]:
                take = min(BLOCK - n, loc[2])
                n += take
                if take == loc[2]:
                    buffered_extent = idx, pos, n
                    return
                loc = idx, loc[1] + take, loc[2] - take
            record(b"S" + SPAN.pack(idx, pos, n))
            spans += 1
        buffered_extent = loc

    def write_group(meta, choice):
        nonlocal used, unique, skipped_plain, sha
        idx, size, digest, decision = meta
        skipped_plain += int(decision.get("skipped_plain", False))
        kind, payload, count = choice
        # Keep the lowest compatible header until the first selected newer
        # group. Later groups can raise the reader floor again, never lower it.
        required = (
            MAGIC26
            if kind in (MIDI_ZSTD, MIDI_LZMA)
            else MAGIC25
            if MESH_ZSTD <= kind <= MESH_WRAP_LZMA
            else MAGIC24
            if kind == SHIFTS_ANS
            else None
        )
        if required in upgrades:
            resume = stream.tell()
            stream.seek(0)
            require(stream.write(required) == len(required), "Short archive header write")
            stream.seek(resume)
            sha = upgrades[required]
            for magic_id in tuple(upgrades):
                if METHOD_LIMIT[magic_id] <= METHOD_LIMIT[required]:
                    del upgrades[magic_id]
        trial = decision.get("template_trial")
        if trial:
            stats = template_stats.setdefault(trial["feature"], Counter())
            stats["tried_groups"] += 1
            stats["found_rows"] += trial["rows"]
            if kind in (TEMPLATE_ZSTD, TEMPLATE_LZMA):
                stats["selected_groups"] += 1
                for key in ("covered_bytes", "rows", "templates", "transformed_bytes"):
                    stats[key] += trial[key]
                stats["saved_vs_regular_bytes"] += trial["baseline_bytes"] - len(payload)
        order = decision.get("order_trial")
        if order:
            metrics = refinement_stats.setdefault("word_order", Counter())
            metrics["tried_groups"] += 1
            metrics["speed_rejected"] += order.get("speed_rejected", 0)
            if kind == order["kind"] and order.get("selected"):
                metrics["selected_groups"] += 1
                metrics["words"] += order["words"]
                metrics["saved_vs_original_order_bytes"] += order["baseline_bytes"] - len(payload)
                metrics["phrase_groups"] += int(kind == PHRASES)
        phrase = decision.get("phrase_trial")
        if phrase:
            metrics = refinement_stats.setdefault("phrases", Counter())
            metrics["tried_groups"] += 1
            if kind == PHRASES:
                metrics["selected_groups"] += 1
                metrics["saved_vs_previous_bytes"] += phrase["baseline_bytes"] - len(payload)
                for key in ("model_bytes", "transformed_bytes", "candidate_bytes"):
                    metrics[key] += phrase[key]
                metrics[f"precision_{phrase['precision_bits']}_groups"] += 1
                for key in (
                    "repriced_trials",
                    "repriced_groups",
                    "repriced_saved_bytes",
                    "screened_groups",
                    "raw_control_bytes",
                    "word_control_bytes",
                ):
                    if key in phrase:
                        metrics[key] += phrase[key]
        for opt in (
            decision.get("refinement"),
            decision.get("other_refinement"),
            decision.get("surface_trial"),
            decision.get("edit_trial"),
            decision.get("precision_trial"),
            decision.get("deflate_trial"),
            decision.get("shift_trial"),
            decision.get("mesh_trial"),
            decision.get("midi_trial"),
        ):
            if not opt:
                continue
            metrics = refinement_stats.setdefault(opt["feature"], Counter())
            metrics["tried_groups"] += 1
            if METHODS[kind].startswith(opt["feature"] + "_"):
                metrics["selected_groups"] += 1
                if "baseline_bytes" in opt:
                    metrics["saved_vs_previous_bytes"] += opt["baseline_bytes"] - len(payload)
                for k, v in opt.items():
                    if k not in ("feature", "baseline_bytes"):
                        metrics[k] += v
        if routes:
            label = (
                "zstd-19-dict"
                if kind in (DICT_ZSTD, DICT_MAPPED)
                else decision.get("codec", "store")
            )
            decisions[label] += 1
            if decision.get("timed") and kind not in (DICT_ZSTD, DICT_MAPPED):
                cost_stats["groups"] += 1
                cost_stats["candidates"] += decision["timed"]
                for key in ("extra_bytes", "inverse_saved_ns"):
                    cost_stats[key] += decision[key]
        emit(b"G" + GHEAD.pack(idx, size, len(payload), kind, digest))
        emit(payload)
        used += count
        unique += size
        kinds[METHODS[kind]] += 1
        monitor.tick("solid", groups=sum(kinds.values()), bytes=processed)

    selection = dictionaries.Selection(emit, write_group)

    def drain():
        nonlocal held
        batch = []
        key = pending[0][0][3].get("_batch_key")
        while pending and len(batch) < cost.LANES:
            if batch and (key is None or pending[0][0][3].get("_batch_key") != key):
                break
            meta, bank, task, charge = pending.popleft()
            regular, candidate = task.result() if bank else (task.result(), None)
            held -= charge
            batch.append((meta, bank, regular, candidate))
        if key is not None:
            _replay_rows(batch, cost_stats)
            _balance_rows(batch, cost_stats)
        for item in batch:
            selection.add(*item)

    def submit(idx, group, data):
        nonlocal held, peak, parallel
        hints = clusters.related.pop(idx, ())
        charge = _pack_charge(len(data), group in selected_store)
        if routes.get(group, {}).get("precision") and hasattr(rules.kernels, "precision_lags"):
            # Keep the previous winner, residuals, alternatives and entropy workspace.
            charge = max(charge, 10 * len(data) + 16 * BLOCK)
        if routes.get(group, {}).get("midi") and hasattr(rules.kernels, "midi_split"):
            charge = max(charge, 5 * len(data) + 3 * midi.limit(len(data)) + 16 * BLOCK)
        if routes.get(group, {}).get("mesh") and hasattr(rules.kernels, "mesh_filter"):
            charge = max(charge, 10 * len(data) + 96 * BLOCK)
            if "deflate" in features:
                charge = max(charge, 8 * len(data) + 3 * mesh_wrap.limit(len(data)) + 96 * BLOCK)
        if routes.get(group, {}).get("deflate") and hasattr(rules.kernels, "deflate_tokens"):
            # Joined chunks, token lanes, duplicate full frames and bounded block tables.
            charge = max(charge, 6 * len(data) + 3 * deflate.limit(len(data)) + 48 * BLOCK)
        if routes.get(group, {}).get("surfaces") and hasattr(rules.kernels, "encode_surface"):
            # Sample matrix, predictor, residuals, rANS output and retained candidates.
            charge = max(charge, 10 * len(data) + 12 * BLOCK)
        if routes.get(group, {}).get("utf8") or routes.get(group, {}).get("units16"):
            # Current row of codes and up to three competing complete frames.
            charge += 3 * len(data)
        if routes.get(group, {}).get("units16"):
            charge += 2 * len(data) + (
                2 * BLOCK if hasattr(rules.kernels, "encode_units16") else 32 * BLOCK
            )
        if routes.get(group, {}).get("utf8"):
            # Native frequency and rank tables, or portable character maps.
            charge += (
                8 * BLOCK if hasattr(rules.kernels, "encode_utf8") else 8 * len(data) + 48 * BLOCK
            )
        if routes.get(group, {}).get("alphabets"):
            # Sorted integers, reorder map, gaps and competing frames.
            charge += 3 * len(data) + 20 * BLOCK
        search = routes.get(group, {}).get("shifts") and hasattr(rules.kernels, "shift_candidates")
        if search or (
            routes.get(group, {}).get("phrases") and hasattr(rules.kernels, "encode_phrases")
        ):
            # Search tree and context trainer have disjoint lifetimes.
            n = min(phrases.MAX_TOKENS, len(data))
            work = 6 * n + max(84 * BLOCK, 8 * n + 19 * BLOCK) + 4 * BLOCK
            if search or hasattr(rules.kernels, "phrase_candidates"):
                # A bounded match log, alternate backpointers and a retained trial.
                work += min(12 * n + 1024, 512 * BLOCK) + 4 * n
            if search:
                # One byte per position, a bounded shift chain and model workspace.
                work += n + 20 * BLOCK
            charge = max(charge, 5 * len(data) + work)
        if routes.get(group, {}).get("grids"):
            # Bounded row dictionary, reference IDs and normalized precision buffers.
            charge += min(160 * BLOCK, 32 * len(data))
        if routes.get(group, {}).get("decimals"):
            # The largest column can have two million signed predictions, codes
            # and residuals. Only one candidate scale is materialized at a time.
            charge += min(224 * BLOCK, 32 * len(data))
        if routes.get(group, {}).get("values"):
            # Per-column token counts, remapping tables and dictionary candidates.
            charge += min(192 * BLOCK, 24 * len(data))
        if routes.get(group, {}).get("integers"):
            # Table bases, cell metadata, optional projection and numeric alternatives.
            charge += min(192 * BLOCK, 32 * len(data))
        if routes.get(group, {}).get("kind") == "table":
            # Field objects, partition membership and trial columns are live together.
            charge += min(320 * BLOCK, 40 * len(data))
        if hints:
            # Anchor tables and scripts while retaining the regular winner.
            charge += 3 * len(data) + 2 * min(edits.MAX_SIDE, 3 * len(data)) + 32 * BLOCK
        route = routes.get(group, {})
        if (
            route.get("optimize")
            and route.get("goal") != "fast"
            and (route.get("words") or route.get("phrases") or route.get("kind") == "binary")
            and len(data) >= BLOCK
            and hasattr(rules.kernels, "word_order")
        ):
            # Full second token buffer plus at most 88 x 256 neighbor histograms.
            charge += len(data) + 24 * BLOCK
        while pending and budget and held + charge > budget:
            drain()
        held += charge
        peak = max(peak, held)
        parallel = max(parallel, min(count, len(pending) + 1))
        bank = banks.get(group)
        decision = {}
        if route.get("mesh") and "deflate" in features:
            route = dict(route, _mesh_deflate=True)
        if runs := clusters.scenes.pop(idx, None):
            route = dict(route, _mesh_map=geometry.project(runs))
        if (route.get("indexes") or route.get("integers")) and "setup_ns_mib" in route:
            decision["_batch_key"] = group
        task = (
            pool.submit(
                routing.compress,
                data,
                programs.get(group),
                group in selected_store,
                bank,
                route,
                decision,
                hints,
            )
            if group in routes
            else pool.submit(
                long_compress if wide else compress,
                data,
                programs.get(group),
                deep,
                group in selected_store,
                **({"dictionary": bank} if bank else {}),
            )
        )
        pending.append(
            ((idx, len(data), hashlib.sha256(data).digest(), decision), bank, task, charge)
        )
        if len(pending) >= count + 1:
            drain()

    magic = (
        MAGIC23
        if hasattr(rules.kernels, "deflate_tokens")
        and any(r.get("deflate") for r in routes.values())
        else MAGIC22
        if hasattr(rules.kernels, "precision_lags")
        and any(r.get("precision") for r in routes.values())
        else MAGIC21
        if edit_groups
        else MAGIC20
        if any(
            route.get("alphabets")
            or (hasattr(rules.kernels, "encode_surface") and route.get("surfaces"))
            for route in routes.values()
        )
        else MAGIC19
        if any(route.get("units16") for route in routes.values())
        else MAGIC18
        if any(
            route.get("utf8") or route.get("phrases") and hasattr(rules.kernels, "encode_phrases")
            for route in routes.values()
        )
        else MAGIC17
        if any(route.get("grids") for route in routes.values())
        else MAGIC16
        if any(route.get("decimals") for route in routes.values())
        else MAGIC15
        if any(route.get("values") for route in routes.values())
        else MAGIC14
        if any(route.get("integers") for route in routes.values())
        else MAGIC13
        if any(route.get("indexes") for route in routes.values())
        else MAGIC12
        if any(route["kind"] == "table" for route in routes.values())
        else MAGIC11
        if policy.get("optimize")
        else MAGIC10
        if features
        else MAGIC9
        if policy.get("compact")
        else MAGIC8
        if shared
        else MAGIC7
        if wide
        else MAGIC6
    )
    can_shift = hasattr(rules.kernels, "shift_candidates") and any(
        r.get("shifts") for r in routes.values()
    )
    can_mesh = hasattr(rules.kernels, "mesh_filter") and any(r.get("mesh") for r in routes.values())
    can_midi = hasattr(rules.kernels, "midi_split") and any(r.get("midi") for r in routes.values())
    if (can_shift or can_mesh or can_midi) and not stream.seekable():
        emit(MAGIC26 if can_midi else MAGIC25 if can_mesh else MAGIC24)
    else:
        emit(magic)
        if can_shift:
            upgrades[MAGIC24] = hashlib.sha256(MAGIC24)
        if can_mesh:
            upgrades[MAGIC25] = hashlib.sha256(MAGIC25)
        if can_midi:
            upgrades[MAGIC26] = hashlib.sha256(MAGIC26)
    count = min(workers, 4)
    clusters = Cluster(
        submit,
        policy.get("cdc", True),
        wide=wide,
        group_mib=policy.get("group_mib", 64 if shared else 128),
    )
    with ThreadPoolExecutor(count) as pool:
        entries = walk(roots, policy["skip_links"])
        if wide:
            entries = list(entries)
            for e in entries:
                inventory.add(e)
            if shared:
                banks = dictionaries.train(
                    entries, policy.get("by_extension", False), selected_store, monitor
                )
            entries = _similar_files(
                entries, policy.get("by_extension", False), monitor, edit_groups
            )
        for e in entries:
            monitor.tick("pack", files=inventory.files, bytes=processed)
            if not wide:
                inventory.add(e)
            if e.kind == "L":
                continue
            name = e.name.encode()
            header = e.kind.encode() + U32.pack(len(name)) + name
            if e.kind == "D":
                record(header)
                continue
            record(header + U64.pack(e.size))
            group = e.plan_group(policy.get("by_extension", False))
            require(group in policy["recipes"] or not e.size, "Missing solid recipe")
            route = routes.get(group, {})
            split = route.get("split_kib")
            align_files = (
                route.get("optimize")
                and route.get("kind") == "text"
                and route.get("words")
                and not split
                and not policy.get("file_frames")
            )
            if group in routes:
                clusters.capacity = split * 1024 if split else routes[group]["group_mib"] * BLOCK
            predict = prediction if group not in selected_store else None
            if predict:
                predict.local = group in edit_groups
            origin = processed
            align_utf8 = (
                bool(routes.get(group, {}).get("utf8")) and clusters.capacity <= utf8.MAX_GROUP
            )
            align_units = (
                bool(routes.get(group, {}).get("units16"))
                and clusters.capacity <= units16.MAX_GROUP
            )
            blocks = utf8.aligned(e.chunks()) if align_utf8 else e.chunks()
            isolated = False
            scene = None
            check_shift = (
                e.size >= shifts.SPLIT_MIN
                and routes.get(group, {}).get("shifts")
                and hasattr(rules.kernels, "shift_candidates")
            )
            for ordinal, data in blocks:
                monitor.tick("pack", files=inventory.files, bytes=processed)
                if (
                    not ordinal
                    and routes.get(group, {}).get("mesh")
                    and hasattr(rules.kernels, "mesh_filter")
                    and data.startswith(geometry.MAGIC)
                ):
                    current = geometry.Scene(data, e.size)
                    if current.fields:
                        scene = current
                if check_shift:
                    check_shift = False
                    isolated = shifts.isolate(data, rules.kernels)
                    if isolated:
                        # Keep translated runs apart from unrelated file types.
                        # Long-range deduplication survives this group boundary.
                        clusters.finish()
                        clusters.capacity = min(clusters.capacity, shifts.MAX_GROUP)
                        clusters.stats["shift_files"] += 1
                if not ordinal and align_files and not isolated:
                    clusters.start_file(group, e.size, data)
                match = predict and (
                    not predict.extended or hashlib.sha256(data).digest() not in clusters.blocks
                )
                if match:
                    patch = predict.predict(e, group, data, processed, clusters.open, ordinal)
                    if patch is not None:
                        extent()
                        record(patch)
                        spans += 1
                        processed += len(data)
                        continue
                locations = clusters.add(
                    group,
                    e.name.rpartition("/")[0],
                    data,
                    split=bool(split),
                    scene=scene,
                    source_offset=processed - origin,
                    align_utf8=align_utf8,
                    align_units=align_units,
                    related=predict.related if match and routes.get(group, {}).get("edits") else (),
                )
                if match:
                    predict.remember(
                        e,
                        ordinal,
                        group,
                        data,
                        locations,
                        processed,
                        source_offset=processed - origin,
                    )
                for loc in locations:
                    if align_utf8 or align_units:
                        extent(loc)
                    else:
                        record(b"S" + SPAN.pack(*loc))
                        spans += 1
                processed += len(data)
            extent()
            if isolated or policy.get("file_frames"):
                clusters.finish()
        clusters.finish()
        page()
        while pending:
            drain()
        selection.flush()
    require(inventory.report() == policy["inventory"], "Inventory changed. Refresh the plan.")
    if wide:
        final = Inventory()
        for e in walk(roots, policy["skip_links"]):
            monitor.tick("check_plan", files=final.files)
            final.add(e)
        require(final.report() == policy["inventory"], "Inventory changed. Refresh the plan.")
    stats = clusters.stats
    predicted = prediction.stats if prediction else Counter()
    require(
        unique
        + stats["exact_shared_bytes"]
        + stats["chunk_shared_bytes"]
        + predicted["logical_bytes"]
        == processed,
        "Inconsistent solid input",
    )
    emit(b"E")
    stream.write(sha.digest())
    return dict(
        **inventory.report(),
        archive_bytes=stream.tell(),
        stream_sha256=sha.hexdigest(),
        solid_groups=sum(kinds.values()),
        long_range=wide,
        solid_methods=dict(kinds),
        group_mib=policy.get("group_mib", clusters.capacity // BLOCK),
        routes=routes,
        chosen_codecs=dict(decisions),
        cost_trials=dict(cost_stats),
        template_trials={key: dict(val) for key, val in template_stats.items()},
        optimization_trials={key: dict(val) for key, val in refinement_stats.items()},
        predictions=dict(predicted),
        word_shortcuts=skipped_plain,
        shift_files=stats["shift_files"],
        boundary_splits=stats["boundary_splits"],
        pack_memory_mib=pack_memory_mib,
        peak_pending_estimate_bytes=peak,
        max_group_concurrency=parallel,
        dictionaries_tried=len(banks),
        dictionary_count=len(selection.active),
        dictionary_groups=kinds["dict_zstd"] + kinds["dict_mapped"],
        dictionary_bytes=selection.stats["dictionary_bytes"],
        dictionary_saved_bytes=selection.stats["dictionary_saved_bytes"],
        unique_bytes=unique,
        extents=spans,
        program_blocks=used,
        **{
            key: stats[key]
            for key in (
                "references",
                "exact_shared_bytes",
                "chunk_references",
                "chunk_shared_bytes",
            )
        },
    )


def trial(
    blocks,
    program,
    deep,
    cdc,
    monitor,
    store=False,
    *,
    wide=False,
    group_mib=None,
    frame_ids=None,
    route=None,
):
    """Replay a bounded sample, counting group and extent costs without file names."""
    import time

    methods = Counter()
    enc = dec = total = cost = 0

    def submit(idx, group, data):
        nonlocal cost, dec
        codec, frame, _ = (
            routing.compress(data, program, store, None, route)
            if route
            else (long_compress if wide else compress)(data, program, deep, store)
        )
        digest = hashlib.sha256(data).digest()
        start = time.perf_counter_ns()
        require(
            expand(codec, frame, len(data), digest, wide=wide) == data,
            "Solid trial round trip failed",
        )
        dec += time.perf_counter_ns() - start
        methods[METHODS[codec]] += 1
        cost += GHEAD.size + 1 + len(frame)

    clusters = Cluster(submit, cdc, wide=wide, group_mib=group_mib)
    split = (route or {}).get("split_kib")
    if split:
        clusters.capacity = split * 1024
    start = time.perf_counter_ns()
    for i, (_, block) in enumerate(blocks):
        if frame_ids and i and frame_ids[i] != frame_ids[i - 1]:
            clusters.finish()
        monitor.tick("solid_trial", bytes=total)
        total += len(block)
        cost += len(clusters.add(None, None, block, split=bool(split))) * (1 + SPAN.size)
    clusters.finish()
    enc = time.perf_counter_ns() - start - dec
    return dict(
        sample_bytes=total,
        payload_bytes=cost,
        ratio=round(cost / total, 6),
        solid_groups=sum(methods.values()),
        solid_methods=dict(methods),
        exact_shared_bytes=clusters.stats["exact_shared_bytes"],
        chunk_shared_bytes=clusters.stats["chunk_shared_bytes"],
        round_trip=True,
        encode_mib_s=round(total * 1e9 / BLOCK / max(enc, 1), 3),
        decode_mib_s=round(total * 1e9 / BLOCK / max(dec, 1), 3),
    )


def _exact(stream, n):
    data = stream.read(n)
    require(len(data) == n, "Truncated solid stream")
    return data


def _records(stream, pages, structural=False, optimized=False, *, edits_allowed=False, index=None):
    """Each metadata frame contains complete records, including file continuations."""
    for location, length, size in pages:
        stream.seek(location)
        frame = _exact(stream, length)
        if index is not None:
            # Hash exactly the immutable bytes consumed by this parser.
            index.update(frame)
        data = _inflate(frame, size)
        del frame
        require(len(data) == size, "Short metadata frame")
        pos = 0
        while pos < size:
            tag = data[pos : pos + 1]
            pos += 1
            if optimized and (tag == b"Y" or tag == b"Z" and edits_allowed):
                width = distant.EDIT if tag == b"Z" else 0
                limit = distant.MAX_EDIT if width == distant.EDIT else distant.MAX_FRAME
                require(pos + distant.PREFIX.size <= size, "Short prefix record")
                idx, src, base_n, n, length, digest = distant.PREFIX.unpack_from(data, pos)
                pos += distant.PREFIX.size
                require(
                    distant.MIN_PREFIX <= base_n <= BLOCK
                    and distant.MIN_PREFIX <= n <= BLOCK
                    and base_n <= 2 * n
                    and n <= 2 * base_n
                    and 0 < length <= limit
                    and pos + length <= size,
                    "Invalid prefix or edit metadata",
                )
                yield tag, (idx, src, base_n, n, width, digest, data[pos : pos + length])
                pos += length
                continue
            if tag == b"X" and structural:
                require(pos + distant.PATCH.size <= size, "Short prediction")
                idx, src, n, width, length, digest = distant.PATCH.unpack_from(data, pos)
                pos += distant.PATCH.size
                require(
                    width in distant.WIDTHS
                    and distant.MIN_BYTES <= n <= BLOCK
                    and 0 < length <= distant.MAX_FRAME
                    and pos + length <= size,
                    "Invalid prediction",
                )
                yield tag, (idx, src, n, width, digest, data[pos : pos + length])
                pos += length
                continue
            if tag == b"S":
                require(pos + SPAN.size <= size, "Truncated solid extent")
                yield tag, SPAN.unpack_from(data, pos)
                pos += SPAN.size
                continue
            require(tag in (b"D", b"F") and pos + 4 <= size, "Unknown solid entry")
            length = U32.unpack_from(data, pos)[0]
            pos += 4
            require(0 < length <= MAX_NAME and pos + length <= size, "Invalid solid name")
            name = data[pos : pos + length].decode("utf-8")
            pos += length
            count = 0
            if tag == b"F":
                require(pos + 8 <= size, "Bad solid file length")
                count = U64.unpack_from(data, pos)[0]
                pos += 8
            yield tag, (name, count)


class _SharedOutput:
    """Reuse one handle across batches targeting disjoint ranges of a single staged file."""

    def __init__(self, path):
        self.path = path
        self.lock = Lock()
        self.file = None

    def write(self, data, extent, monitor):
        _, offset, pos, count = extent
        with self.lock:
            if monitor.stop.is_set():
                monitor.tick("restore")
            if self.file is None:
                self.file = self.path.open("r+b", buffering=0)
            self.file.seek(offset)
            if isinstance(data, _Tiles):
                data.write(self.file, pos, count)
            else:
                require(self.file.write(data[pos : pos + count]) == count, "Short restore write")
        return count

    def close(self):
        if self.file is not None:
            self.file.close()


class _SharedFiles:
    """Keep a small set of split files open, with a separate position lock per file."""

    def __init__(self, paths, slots):
        self.handles = {slot: _SharedOutput(paths[slot]) for slot in slots}

    def write(self, data, writes, paths, monitor, single):
        other = []
        copied = 0
        for row in writes:
            target = self.handles.get(row[0])
            if target is None:
                other.append(row)
            else:
                require(row[0] not in single, "Unexpected single-range owner")
                copied += target.write(data, row, monitor)
        return copied + _write_ranges(data, other, paths, monitor, single)

    def close(self):
        from contextlib import ExitStack

        with ExitStack() as stack:
            for handle in self.handles.values():
                stack.callback(handle.close)


def _shared_files(writes, paths):
    # Preserve the existing parallel writer for large sets of individual files.
    # Select only slots with disjoint ranges from at least two different groups.
    if len(writes) > 256:
        return None
    count = Counter()
    sizes = Counter()
    total = 0
    for rows in writes.values():
        total += len(rows)
        if len(rows) >= 96 or total > 512:
            return None
        count.update({row[0] for row in rows})
        for slot, _, _, length in rows:
            sizes[slot] += length
    if len(count) < 2:
        return None
    split = [slot for slot, n in count.items() if n > 1 and sizes[slot] >= BLOCK]
    return _SharedFiles(paths, split) if 1 <= len(split) <= 32 else None


def _output_for_batches(writes, paths, groups, wide, budget, decoder, group_workers):
    """Reuse handles across group boundaries for one file or a bounded set of split files."""
    if len(writes) < 2:
        return None
    slot = next(iter(writes.values()))[0][0]
    if any(len(rows) != 1 or rows[0][0] != slot for rows in writes.values()):
        return _shared_files(writes, paths) if wide else None
    if len(writes) <= group_workers:
        if not budget:
            return None
        total = 0
        for idx in writes:
            _, length, size, kind, _ = groups[idx]
            total += _dispatch(size, length, kind, wide, budget, decoder)[1]
        if total <= budget:
            return None
    return _SharedOutput(paths[slot])


def _create_batch(paths, directory, monitor):
    for path in paths:
        if monitor.stop.is_set():
            monitor.tick("restore")
        if directory:
            path.mkdir()
        else:
            path.open("xb").close()


def _prepare_targets(paths, targets, single, monitor, io_pool):
    """Make parents before children, then exclusively create multi-range and empty files."""
    levels = {}
    files = []
    for slot, (name, tag) in enumerate(targets):
        if tag == b"D":
            levels.setdefault(name.count("/"), []).append(paths[slot])
        elif slot not in single:
            files.append(paths[slot])

    def create(rows, directory):
        if io_pool is None or len(rows) < 32:
            _create_batch(rows, directory, monitor)
            return
        lanes = min(8, (len(rows) + 15) // 16)
        jobs = []
        try:
            for i in range(lanes):
                jobs.append(io_pool.submit(_create_batch, rows[i::lanes], directory, monitor))
            for job in jobs:
                job.result()
        finally:
            if jobs:
                wait(jobs)

    for depth in sorted(levels):
        create(levels[depth], True)
    create(files, False)


def _patches(data, patches, paths, monitor, single, *, direct=True):
    """Verify all dispatched predictions. Each patch references a stored group directly."""
    copied = 0
    for slot, offset, pos, n, target, width, digest, frame in patches:
        if monitor.stop.is_set():
            monitor.tick("restore")
        if isinstance(data, _Tiles):
            first, start = divmod(pos, BLOCK)
            a = memoryview(data.tiles[first])[start : start + n]
            base = bytes(a) + bytes(data.tiles[first + 1][: n - len(a)]) if len(a) < n else a
        else:
            base = data[pos : pos + n]
        result = (
            distant.restore_edit(base, target, frame, digest, direct=direct)
            if width == distant.EDIT
            else distant.inverse(base, width, frame, digest)
            if width
            else distant.restore_prefix(base, target, frame, digest)
        )
        if slot is not None:
            copied += _write_ranges(
                memoryview(result), [(slot, offset, 0, target)], paths, monitor, single
            )
    return copied


def _writer_count(count):
    # Measurements on Windows favor three lanes over serial publication
    # for small sets. Preserve the established paths for very large fanout
    # and systems where opening a file is less expensive than a new worker.
    if 8 <= count < 96 and sys.platform == "win32":
        return 3
    if count < 96:
        return 1
    return 16 if count >= 384 else 4


def _scatter(
    kind,
    frame,
    size,
    digest,
    wide,
    writes,
    paths,
    monitor,
    banks,
    single,
    direct,
    strict,
    io_pool,
    shared,
    ready,
    patches,
    native_edits=True,
    pipeline=False,
):
    """One verified expansion feeds all its disjoint output extents, including distant copies."""
    engines = []
    data = expand(
        kind,
        frame,
        size,
        digest,
        wide=wide,
        sliced=True,
        banks=banks,
        direct=direct,
        telemetry=engines,
        pipeline=pipeline,
    )
    del frame
    engine = engines[0] if engines else "legacy" if kind else "raw"
    if strict and kind:
        require(engine.startswith("native_"), "Frame requires streaming fallback")
    if not isinstance(data, _Tiles):
        data = memoryview(data)
    if ready is not None:
        ready.result()
    extra = _patches(data, patches, paths, monitor, single, direct=native_edits) if patches else 0
    if shared is not None and writes:
        if isinstance(shared, _SharedFiles):
            return extra + shared.write(data, writes, paths, monitor, single), engine
        return extra + shared.write(data, writes[0], monitor), engine
    if io_pool is None or _writer_count(len(writes)) < 2:
        return extra + _write_ranges(data, writes, paths, monitor, single), engine
    # Hand off only files with one owner. The caller joins writers before any publication.
    one = [row for row in writes if row[0] in single]
    lanes = _writer_count(len(one))
    if lanes < 2:
        return extra + _write_ranges(data, writes, paths, monitor, single), engine
    rest = [row for row in writes if row[0] not in single]
    jobs = []
    try:
        for lane in range(1, lanes):
            jobs.append(
                io_pool.submit(_write_ranges, data, one[lane::lanes], paths, monitor, single)
            )
        copied = _write_ranges(data, rest + one[::lanes], paths, monitor, single)
        return extra + copied + sum(job.result() for job in jobs), engine
    finally:
        if jobs:
            wait(jobs)


def _write_ranges(data, writes, paths, monitor, single):
    current = out = None
    copied = 0
    try:
        for slot, offset, pos, count in writes:
            if monitor.stop.is_set():
                monitor.tick("restore")
            if current != slot:
                if out is not None:
                    out.close()
                out = (
                    paths[slot].open("xb", buffering=0)
                    if slot in single
                    else paths[slot].open("r+b")
                )
                current = slot
            if slot not in single and out.tell() != offset:
                out.seek(offset)
            if isinstance(data, _Tiles):
                data.write(out, pos, count)
            else:
                require(out.write(data[pos : pos + count]) == count, "Short restore write")
            copied += count
    finally:
        if out is not None:
            out.close()
    return copied


def _workspace(size, length, kind, wide):
    """Estimate queued buffers plus decoder history. A single group must always fit."""
    if not kind:
        return length
    mapped = kind in (MAPPED_ZSTD, MAPPED_XZ, DICT_MAPPED)
    if kind in (XZ, MAPPED_XZ):
        history = LONG_DICT if wide else GROUP
    else:
        history = min(LONG_GROUP if wide else 32 * BLOCK, size * (3 if mapped else 1) + BLOCK)
    return size + 2 * length + history + (8 if mapped else 2) * BLOCK


def _dispatch(size, length, kind, wide, budget, decoder):
    """Pick a bounded direct frame or a tiled stream using on-disk structure and workspace."""
    fallback = _workspace(size, length, kind, wide)
    if kind in (PRECISION_ZSTD, PRECISION_ANS, PRECISION_HEADS):
        direct = decoder != "stream" and hasattr(rules.kernels, "unprecision")
        cap = (3 if direct else 5) * size + 2 * length + 4 * BLOCK
        if kind in (PRECISION_ZSTD, PRECISION_HEADS) and (
            not direct or not hasattr(rules.kernels, "frame_decode")
        ):
            cap += min(precision.MAX_GROUP, 1 << max(10, (size - 1).bit_length()))
        return direct, cap
    if kind == EDITS:
        direct = decoder != "stream" and hasattr(rules.kernels, "assemble_edits")
        side = min(edits.MAX_SIDE, 3 * size)
        return direct, (2 if direct else 3) * size + 2 * length + 2 * side + 10 * BLOCK
    if kind == SHIFTS_ANS:
        direct = decoder != "stream" and hasattr(rules.kernels, "unshifts")
        # Three bounded rANS tables, palette permutations and the model frame.
        return direct, (1 if direct else 3) * size + 2 * length + 10 * BLOCK
    if kind == SURFACE_ANS:
        direct = decoder != "stream" and hasattr(rules.kernels, "unsurface")
        return direct, (2 if direct else 3) * size + 2 * length + 4 * BLOCK
    if kind in LAYOUTS:
        layout, inverse, tag = LAYOUTS[kind]
        direct = (
            decoder != "stream"
            and hasattr(rules.kernels, "frame_decode")
            and hasattr(rules.kernels, inverse)
        )
        cap = layout.limit(size)
        charge = (
            size
            + length
            + cap
            + (
                24
                if layout is grids
                else 16
                if layout is tabular
                else 8
                if layout in (indexes, integers, values, decimals)
                else 4
                if layout is relational
                else 1
            )
            * BLOCK
        )
        if layout is mesh_wrap:
            # Bounded DEFLATE token frame and complete geometry intermediate.
            charge += cap + 5 * size + (46 if direct else 66) * BLOCK
        if layout is mesh:
            # Directory, contiguous stream copies, scatter and retained ranges.
            charge += 4 * size + (6 if direct else 26) * BLOCK
        if layout is deflate:
            # A PNG can also need a connected projection and a final scatter.
            charge += cap + size + 40 * BLOCK
        if not direct:
            # Python may materialize object histories beside the decoded frame.
            charge += size + cap + (LONG_DICT if tag == XZ else LONG_GROUP)
            if layout in (relational, indexes, integers):
                charge += (88 if layout in (indexes, integers) else 64) * BLOCK
        return direct, charge
    if kind in SPECIAL:
        name, tag = SPECIAL[kind]
        if decoder != "stream" and hasattr(rules.kernels, name):
            scratch = {
                "signal_frame": 1,
                "word_frame": 5,
                "tagged_frame": 8,
                "notation_frame": 8,
                "phrase_frame": 8,
                "utf8_frame": 4,
                "units16_frame": 4,
                "alphabet_frame": 5,
            }[name]
            return True, size + length + scratch * BLOCK
        if name in ("utf8_frame", "units16_frame", "alphabet_frame"):
            return False, 5 * size + 2 * length + 16 * BLOCK
        if name in ("notation_frame", "phrase_frame"):
            return False, 6 * size + 2 * length + 2 * notation.capacity(
                min(notation.MAX_ITEMS, size)
            ) + 32 * BLOCK
        return False, (3 if name == "word_frame" else 5) * size + 2 * length + 8 * BLOCK
    if not wide or not kind or decoder == "stream" or not hasattr(rules.kernels, "frame_decode"):
        return False, fallback
    mapped = kind in (MAPPED_ZSTD, MAPPED_XZ, DICT_MAPPED)
    cost = size + length + BLOCK
    if kind in (DICT_ZSTD, DICT_MAPPED):
        cost += length
    if mapped:
        cost += min(160 * BLOCK, 3 * size + ((size + BLOCK - 1) // BLOCK) * 8300) + 8 * BLOCK
        if budget and cost > budget and decoder == "auto" and fallback < cost:
            return False, fallback
    return True, cost


def _frame_extra(kind, frame, size, direct):
    """Fit and restore reserve the same peak for the literal frame and assembly."""
    if kind != EDITS:
        return _extra_scratch(kind, frame, size) if direct else 0
    inner, raw, stored, offset = edits.layout(frame, size)
    decoder = "native" if direct else "stream"
    _, outer = _dispatch(size, len(frame), kind, True, 0, decoder)
    _, reserve = _dispatch(raw, stored, inner, True, 0, decoder)
    if direct:
        part = memoryview(frame)[offset : offset + stored]
        reserve += _extra_scratch(inner, part, raw)
    return max(0, reserve + len(frame) + raw - outer)


def _extra_scratch(kind, frame, size):
    if kind in (NOTATION_ZSTD, NOTATION_LZMA):
        return _numeric_reserve(frame, size)
    if kind == PHRASES and frame[:1] == bytes([phrases.NOTATION]):
        return _numeric_reserve(memoryview(frame)[1:], size)
    return 0


def _numeric_reserve(frame, size):
    """Additional direct workspace beyond the 8 MiB already billed by _dispatch."""
    count = notation.header(frame, size)[2]
    return max(0, notation.capacity(count) + 5 * BLOCK - 8 * BLOCK)


# Native layout tags. These are call arguments, never serialized.
_PIPE_LAYOUT = {
    "word_frame": 1,
    "tagged_frame": 2,
    "notation_frame": 4,
    "phrase_frame": 5,
    "utf8_frame": 6,
    "units16_frame": 7,
    "alphabet_frame": 8,
}
_PIPE_MIN = BLOCK


def _pipeline_slots(groups, workers, budget, decoder, *, preparing=False):
    """Use spare worker slots for text or rank expansion without displacing a group."""
    slots = workers - len(groups) - int(preparing)
    if slots <= 0 or decoder == "stream" or not hasattr(rules.kernels, "pipeline_frame"):
        return {}
    options = []
    expected = 0
    for idx, (_, length, size, kind, _) in groups.items():
        direct, charge = _dispatch(size, length, kind, True, budget, decoder)
        expected += charge
        # The heavier word decoders amortize a helper at smaller sizes.
        expensive = kind in (PHRASES, WORD_LZMA, TAGGED_LZMA, NOTATION_LZMA)
        minimum = _PIPE_MIN // 2 if expensive else _PIPE_MIN
        if direct and kind in SPECIAL and SPECIAL[kind][0] in _PIPE_LAYOUT and size >= minimum:
            # Use the longer compressed payload to break ties between equal input sizes.
            options.append((size, length, idx))
    selected = {}
    for size, _, idx in sorted(options, reverse=True):
        # Sorted alphabets may need a full group of private history and table space.
        extra = size + BLOCK
        if budget and expected + extra > budget:
            continue
        selected[idx] = extra
        expected += extra
        if len(selected) == slots:
            break
    return selected


def _decode(
    stream,
    groups,
    wide,
    end,
    footer,
    writes,
    paths,
    monitor,
    pool,
    restore,
    banks,
    single,
    memory_mib,
    decoder,
    io_pool,
    group_workers,
    ready,
    predictions,
    *,
    full=True,
):
    """Visit selected groups in physical order. A full check covers all bytes on disk."""
    stream.seek(0)
    sha = hashlib.sha256() if full else None
    pending = {}
    budget = memory_mib * BLOCK
    held = peak = parallel = 0
    engines = Counter()
    copied = decoded = 0

    def advance(offset):
        if sha is None:
            require(offset >= stream.tell(), "Overlapping solid frames")
            stream.seek(offset)
            return
        while (remaining := offset - stream.tell()) > 0:
            sha.update(_exact(stream, min(BLOCK, remaining)))
        require(stream.tell() == offset, "Overlapping solid frames")

    def drain():
        nonlocal copied, decoded, held
        done, _ = wait(pending, return_when=FIRST_COMPLETED)
        for task in done:
            held -= pending.pop(task)
            amount, engine = task.result()
            copied += amount
            engines[engine] += 1
            decoded += 1
            monitor.tick("restore" if restore else "verify", groups=decoded, bytes=copied)

    assisted = (
        _pipeline_slots(groups, group_workers, budget, decoder, preparing=ready is not None)
        if wide
        else {}
    )
    shared = _output_for_batches(writes, paths, groups, wide, budget, decoder, group_workers)
    try:
        for idx, (loc, length, size, kind, digest) in groups.items():
            monitor.tick("restore" if restore else "verify", groups=decoded, bytes=copied)
            direct, charge = _dispatch(size, length, kind, wide, budget, decoder)
            patches = predictions.pop(idx, ())
            if patches:
                has_edits = any(patch[5] == distant.EDIT for patch in patches)
                if has_edits and decoder == "native":
                    require(
                        hasattr(rules.kernels, "apply_edit"),
                        "Edit extents require a native inverse",
                    )
                charge += (12 if has_edits else 8) * BLOCK
            while pending and (len(pending) >= group_workers or budget and held + charge > budget):
                drain()
            advance(loc)
            frame = _exact(stream, length)
            extra = _frame_extra(kind, frame, size, direct)
            if extra:
                charge += extra
                while pending and budget and held + charge > budget:
                    drain()
            allowance = assisted.get(idx, 0)
            if budget and held + charge + allowance > budget:
                allowance = 0
            charge += allowance
            args = (
                kind,
                frame,
                size,
                digest,
                wide,
                writes.pop(idx, ()),
                paths,
                monitor,
                banks,
                single,
                direct,
                decoder == "native",
                io_pool,
                shared,
                ready,
                patches,
                decoder != "stream",
                bool(allowance),
            )
            if len(groups) == 1 and ready is None and length <= BLOCK // 4:
                # One short group has no other frame to overlap. Run its regular,
                # checksum-verifying scatter here and avoid starting a pool thread.
                if sha is not None:
                    sha.update(frame)
                amount, engine = _scatter(*args)
                copied += amount
                engines[engine] += 1
                peak, parallel, decoded = charge, 1, 1
                monitor.tick("restore" if restore else "verify", groups=decoded, bytes=copied)
                del args, frame
                continue
            task = pool.submit(_scatter, *args)
            del args
            pending[task] = charge
            # The worker always checks the complete decoded group. A full
            # verification also hashes the same stored frame in stream order.
            if sha is not None:
                sha.update(frame)
            held += charge
            peak = max(peak, held)
            parallel = max(parallel, len(pending))
            del frame
        advance(end)
        require(
            (sha is None or sha.digest() == footer)
            and footer == _exact(stream, 32)
            and not stream.read(1),
            "Solid archive checksum mismatch",
        )
        while pending:
            drain()
    finally:
        # Wait for any running file handles before the staging directory is removed.
        for task in pending:
            task.cancel()
        if pending:
            wait(pending)
        if shared is not None:
            shared.close()
    require(decoded == len(groups) and not writes and not predictions, "Incomplete group dispatch")
    checksum = sha.hexdigest() if sha is not None else None
    return checksum, copied, decoded, peak, parallel, dict(engines), shared is not None


@contextmanager
def _staging_tree(parent):
    """Stage privately, then transfer ownership to a successful rename."""
    import os
    import tempfile

    from .core import linked

    direct = os.name == "nt"
    # On POSIX keep the normal restored directory mode inside the private
    # wrapper. On Windows rename the private directory itself, without a
    # second directory creation and a recursive cleanup on the success path.
    temp = tempfile.TemporaryDirectory(prefix=".aca-", dir=parent, delete=not direct)
    with temp as name:
        stage = Path(name)
        if not direct:
            stage = stage / "tree"
            stage.mkdir()
        owner = stage.lstat()
        require(not linked(owner), "Unexpected staging link")
        try:
            yield stage, owner
        except BaseException:
            if direct:
                try:
                    current = stage.lstat()
                except FileNotFoundError:
                    pass
                else:
                    if not linked(current) and os.path.samestat(owner, current):
                        temp.cleanup()
            raise


def _publish(stage, dest, stream, before, monitor, copied, owner):
    """Retry only a short Windows sharing failure on the final directory rename."""
    import os

    from .core import linked, stamp

    ready_stamp = None
    delays = (0.010, 0.025, 0.050, 0.100, 0.200)
    for attempt in range(len(delays) + 1):
        monitor.tick("publish", bytes=copied)
        if monitor.stop.is_set():
            monitor.tick("publish", bytes=copied)
        require(stamp(os.fstat(stream.fileno())) == before, "Archive changed")
        require(not os.path.lexists(dest), "Restore destination already exists")
        # The progress callback may have run arbitrary caller code. Recheck
        # the tree after the callback on the first rename as well as retries.
        current = stage.lstat()
        require(
            not linked(current) and os.path.samestat(current, owner), "Staging directory changed"
        )
        if attempt:
            require(stamp(current) == ready_stamp, "Staging directory changed")
        else:
            ready_stamp = stamp(current)
        try:
            stage.rename(dest)
            return attempt
        except PermissionError as exc:
            if getattr(exc, "winerror", None) not in (5, 32, 33) or attempt == len(delays):
                raise
            monitor.stop.wait(delays[attempt])


RECEIPT_PREFIX = "aca-index-v1-"


def validate_receipt(receipt):
    """A receipt must come from a trusted, successful full verification."""
    require(
        type(receipt) is str
        and len(receipt) == len(RECEIPT_PREFIX) + 64
        and receipt.startswith(RECEIPT_PREFIX)
        and all(ch in "0123456789abcdef" for ch in receipt[len(RECEIPT_PREFIX) :]),
        "Invalid ACA member receipt",
    )


def read(
    stream,
    mode,
    monitor,
    pool,
    member,
    offset,
    limit,
    max_bytes,
    destination,
    before,
    memory_mib=512,
    decoder="auto",
    group_workers=4,
    *,
    receipt=None,
):
    """Index headers and validate paths first, then verify, scatter and publish once."""
    import os
    from contextlib import ExitStack

    from .core import stamp

    listing = mode == "list"
    restore = mode == "restore"
    selected_only = receipt is not None
    if selected_only:
        require(restore and member is not None, "A receipt requires a member restore")
        validate_receipt(receipt)

    # A streaming index commits to the exact record order and boundaries,
    # group and dictionary digests, dictionary references, footer and size.
    # Compressed metadata pages follow in order in the same hash. Lengths
    # are in the fixed-width headers. No pathname, timestamp or sidecar is trusted.
    index = hashlib.sha256(b"ACA member index v1\0") if mode == "verify" or selected_only else None

    def take(n):
        data = _exact(stream, n)
        if index is not None:
            index.update(data)
        return data

    groups = {}
    pages = []
    stream.seek(0)
    magic = take(8)
    version = VERSION.get(magic, 0)
    require(version, "Bad solid header")
    wide = version >= 7
    require(
        decoder != "native" or (wide and hasattr(rules.kernels, "frame_decode")),
        "Native frame decoder unavailable for this archive",
    )
    banks = {}
    referenced = set()
    bound = LONG_GROUP if wide else GROUP
    while True:
        monitor.tick("list" if listing else "index", groups=len(groups))
        tag = take(1)
        if tag == b"E":
            break
        if tag == b"K" and version >= 8:
            idx, length, digest = dictionaries.HEADER.unpack(take(dictionaries.HEADER.size))
            require(
                idx < dictionaries.MAX_COUNT
                and idx not in banks
                and 0 < length <= dictionaries.MAX_BYTES,
                "Invalid dictionary header",
            )
            blob = _exact(stream, length)
            require(hashlib.sha256(blob).digest() == digest, "Dictionary checksum mismatch")
            bank = zstd.ZstdDict(blob)
            require(bank.dict_id != 0, "Invalid dictionary content")
            banks[idx] = bank
            continue
        if tag == b"M":
            size, length = PAGE_HEAD.unpack(take(PAGE_HEAD.size))
            require(0 < size <= PAGE and 0 < length <= PAGE + 4096, "Invalid metadata page")
            pages.append((stream.tell(), length, size))
        else:
            require(tag == b"G", "Unknown solid record")
            idx, size, length, kind, digest = GHEAD.unpack(take(GHEAD.size))
            require(
                idx not in groups
                and 0 < length <= size <= bound
                and kind <= METHOD_LIMIT[magic]
                and (kind not in LAYOUTS or size <= LAYOUTS[kind][0].MAX_GROUP)
                and (kind not in (SIGNAL_ZSTD, SIGNAL_LZMA) or size <= signals.MAX_GROUP)
                and (kind != SURFACE_ANS or size <= surfaces.MAX_GROUP)
                and (
                    kind != SHIFTS_ANS
                    or shifts.HEADER.size + 40 < length
                    and size <= shifts.MAX_GROUP
                )
                and (
                    kind not in (PRECISION_ZSTD, PRECISION_ANS, PRECISION_HEADS)
                    or precision.PARAMS.size < length
                    and size <= precision.MAX_GROUP
                )
                and (
                    kind != EDITS
                    or edits.HEADER.size < length
                    and 2 * edits.MIN_BLOCK <= size <= edits.MAX_GROUP
                )
                and (kind not in (ALPHABET_ZSTD, ALPHABET_ANS) or size <= alphabets.MAX_GROUP)
                and (kind or length == size),
                "Invalid solid header",
            )
            groups[idx] = (stream.tell(), length, size, kind, digest)
            if kind in (DICT_ZSTD, DICT_MAPPED):
                require(length > 4, "Missing dictionary ID")
                number = U32.unpack(take(4))[0]
                require(number in banks, "Unknown or forward dictionary ID")
                referenced.add(number)
                length -= 4
        stream.seek(length, os.SEEK_CUR)
    require(referenced == banks.keys(), "Unused solid dictionary")
    end = stream.tell()
    footer = take(32)
    require(not stream.read(1), "Trailing solid bytes")
    archive_bytes = stream.tell()
    if index is not None:
        index.update(U64.pack(archive_bytes))
    require(not groups or max(groups) == len(groups) - 1, "Missing solid group")
    entries = files = selected = written = total = left = 0
    seen = set()
    names = set()
    matches = []
    touched = set()
    targets = []
    single = set()
    writes = {}
    slot = None
    cursor = 0
    predictions = {}
    edited = prefixed = predicted = patch_bytes = predicted_bytes = 0
    for tag, item in _records(
        stream,
        pages,
        version >= 10,
        version >= 11,
        edits_allowed=version >= 21,
        index=index,
    ):
        monitor.tick("list" if listing else "index", entries=entries, bytes=total)
        if tag in (b"X", b"Y", b"Z"):
            if tag == b"X":
                idx, pos, n, width, digest, frame = item
                base_n = n
            else:
                idx, pos, base_n, n, width, digest, frame = item
            prefixed += int(tag == b"Y")
            edited += int(tag == b"Z")
            predicted += 1
            predicted_bytes += n
            patch_bytes += 1 + (distant.PATCH if width > 0 else distant.PREFIX).size + len(frame)
            require(
                predicted <= distant.MAX_PATCHES
                and patch_bytes <= distant.MAX_METADATA
                and idx in touched
                and n <= left
                and pos + base_n <= groups[idx][2],
                "Invalid prediction reference",
            )
            if not selected_only or slot is not None:
                predictions.setdefault(idx, []).append(
                    (slot, cursor, pos, base_n, n, width, digest, frame)
                )
            if slot is not None:
                if not cursor and n == left:
                    single.add(slot)
                cursor += n
            left -= n
            continue
        if tag == b"S":
            idx, pos, n = item
            require(
                idx in groups and 0 < n <= min(left, BLOCK) and pos + n <= groups[idx][2],
                "Invalid solid extent",
            )
            touched.add(idx)
            if slot is not None:
                # The cursor is derived, never supplied by the archive. Each byte has one writer.
                refs = writes.setdefault(idx, [])
                if refs and refs[-1][0] == slot:
                    _, start, src, length = refs[-1]
                    if start + length == cursor and src + length == pos:
                        refs[-1] = (slot, start, src, length + n)
                    else:
                        refs.append((slot, cursor, pos, n))
                else:
                    refs.append((slot, cursor, pos, n))
                if n == left and refs[-1][1] == 0:
                    # A contiguous physical extent may span several records.
                    # Only a final range starting at zero owns the entire file.
                    single.add(slot)
                cursor += n
            left -= n
            continue
        require(not left, "Missing solid extents")
        name, left = item
        parts(name)
        folded = name.casefold()
        parent = name.rpartition("/")[0]
        require(
            folded not in seen and (not parent or parent in names),
            "Duplicate entry or missing parent",
        )
        seen.add(folded)
        if tag == b"D":
            names.add(name)
        else:
            files += 1
        if listing and offset <= entries < offset + limit:
            matches.append(dict(name=name, bytes=left, directory=tag == b"D"))
        entries += 1
        total += left
        slot = None
        if member is None or name == member or name.startswith(member + "/"):
            selected += 1
            written += left
            require(max_bytes is None or written <= max_bytes, "Restore exceeds byte limit")
            if restore:
                if tag == b"F":
                    slot = len(targets)
                    cursor = 0
                targets.append((name, tag))
    require(not left and len(touched) == len(groups), "Incomplete solid manifest")
    fingerprint = RECEIPT_PREFIX + index.hexdigest() if index is not None else None
    if selected_only:
        require(fingerprint == receipt, "Member receipt does not match this archive index")
    require(member is None or selected, "No such archive member")
    report = dict(
        entries=entries,
        files=files,
        logical_bytes=total,
        archive_bytes=archive_bytes,
        solid_groups=len(groups),
        dictionary_count=len(banks),
        predicted_blocks=predicted,
        prefix_blocks=prefixed,
        edit_blocks=edited,
        predicted_bytes=predicted_bytes,
        prediction_metadata_bytes=patch_bytes,
        long_range=wide,
    )
    if listing:
        return dict(
            report,
            verified=False,
            members=matches,
            offset=offset,
            next_offset=offset + limit if offset + limit < entries else None,
        )

    if selected_only:
        # Ordinary extents and all three prediction types reference the same
        # physical group namespace. Keep the original order and sparse IDs.
        groups = {k: v for k, v in groups.items() if k in writes or k in predictions}
    patch_count = sum(map(len, predictions.values()))
    require(stamp(os.fstat(stream.fileno())) == before, "Archive changed")
    with ExitStack() as stack:
        paths = []
        io_pool = ready = None
        if restore:
            require(destination is not None, "Specify a new destination")
            dest = Path(destination)
            require(not os.path.lexists(dest), "Restore destination already exists")
            stage, owner = stack.enter_context(_staging_tree(dest.parent))
            for name, _ in targets:
                # Every name and its parent relationship were checked during indexing.
                monitor.tick("restore", bytes=0)
                path = stage / name
                if member == name:
                    path.parent.mkdir(parents=True, exist_ok=True)
                paths.append(path)
            prep = len(targets) - len(single)
            lanes = _writer_count(len(single))
            if lanes > 1 or prep >= 32:
                workers = min(11, lanes - 1) if prep > len(single) // 4 else lanes - 1
                if prep >= 32:
                    workers = max(3, workers)
                io_pool = stack.enter_context(ThreadPoolExecutor(workers))
            args = (paths, targets, single, monitor, io_pool)
            if prep >= 32 and group_workers > 1 and groups:
                # Queue preparation first, on a different executor from its I/O jobs.
                # Workers may expand concurrently but cannot write until it succeeds.
                ready = pool.submit(_prepare_targets, *args)
                stack.callback(wait, [ready])
            else:
                _prepare_targets(*args)
        checksum, copied, decoded, peak, parallel, engines, shared_output = _decode(
            stream,
            groups,
            wide,
            end,
            footer,
            writes,
            paths,
            monitor,
            pool,
            restore,
            banks,
            single,
            memory_mib,
            decoder,
            io_pool,
            group_workers,
            ready,
            predictions,
            full=not selected_only,
        )
        if ready is not None:
            ready.result()
        require(stamp(os.fstat(stream.fileno())) == before, "Archive changed")
        if restore:
            require(copied == written, "Incomplete restore")
            retries = _publish(stage, dest, stream, before, monitor, copied, owner)

    return dict(
        report,
        verified=not selected_only,
        archive_verified=not selected_only,
        selected_verified=True,
        verification_scope="member" if selected_only else "archive",
        **({"member_receipt": fingerprint} if mode == "verify" else {}),
        decoded_predictions=patch_count,
        skipped_groups=report["solid_groups"] - decoded,
        group_payload_bytes=sum(meta[1] for meta in groups.values()),
        publish_retries=retries if restore else 0,
        shared_output=shared_output,
        parallel_setup=ready is not None,
        stream_sha256=checksum,
        selected_entries=selected,
        selected_bytes=written,
        decoded_groups=decoded,
        memory_mib=memory_mib,
        group_workers=group_workers,
        peak_estimated_workspace_bytes=peak,
        max_in_flight=parallel,
        decoder_counts=engines,
        pipelined_groups=sum(
            count for name, count in engines.items() if name.startswith("native_pipeline_")
        ),
        decoder=decoder,
        decoded_bytes=sum(meta[2] for meta in groups.values()),
    )
