"""Closed, reversible block transforms. No user code or model is loaded."""

from compression import zstd

from . import rules
from .core import BLOCK, require
from .fields import FIELDS
from .rules import ALIGN, MAX_CODE, inverse, parse, transform
from .sharing import CROSS_CODECS, SHARED, Parent, restore_shared, try_share, unpack_structure
from .structures import REGIONS, is_structured, reverse_structure, variants

# Stable on-disk identifiers. Compression levels share a decoder.
RAW, ZSTD, LANES4, LANES8, DELTA = range(5)
RULE, RULE_DELTA = 5, 6
FIELD_RULE = 7
STRUCTURE_RULE = 8
PROGRAM_CODECS = (RULE, RULE_DELTA, FIELD_RULE, STRUCTURE_RULE, SHARED)
ANCHORED = (DELTA, RULE_DELTA, *CROSS_CODECS)
RECIPES = ("store", "zstd-1", "zstd-6", "zstd-12", "shuffle4", "shuffle8", "snapshot")
ALL_RECIPES = (*RECIPES, "zstd-19")


def shuffle(data, width):
    return b"".join(data[i::width] for i in range(width))


def unshuffle(data, width):
    out = bytearray(len(data))
    pos = 0
    for i in range(width):
        n = len(range(i, len(data), width))
        out[i::width] = data[pos : pos + n]
        pos += n
    return bytes(out)


def xor(a, b):
    require(len(a) == len(b), "Mismatched delta length")
    return (int.from_bytes(a, "little") ^ int.from_bytes(b, "little")).to_bytes(len(a), "little")


def encode(
    data: bytes, recipe: str, anchor: bytes | None = None, program=None
) -> tuple[int, bytes]:
    if program is not None:
        if is_structured(program):
            level = program["level"]
            # Always allow a conventional frame to win for this block.
            plain = zstd.compress(data, level=level)
            best = (ZSTD, plain) if len(plain) < len(data) else (RAW, data)
            for code, body in variants(data, program["ops"][0]):
                if len(body) > 3 * len(data) + 8192:
                    continue
                codec = STRUCTURE_RULE
                if code[0] == REGIONS:
                    count = len(body) - len(data)
                    tag = body[0]
                    if tag and body[:count] == bytes([tag]) * count:
                        # A homogeneous block has an exact ACA2 equivalent.
                        width = 1 << (tag & 7)
                        code = (
                            bytes([rules.PREDICT, 1]) + rules.TAP.pack(width, 1) if tag & 8 else b""
                        )
                        if width > 1:
                            code += bytes([rules.LANES, width])
                        body = body[count:]
                        codec = RULE
                stored = bytes([len(code)]) + code + zstd.compress(body, level=level)
                if len(stored) < len(best[1]):
                    best = (codec, stored)
            return best
        code, residual = transform(data, program, anchor)
        if code:
            payload = bytes([len(code)]) + code + zstd.compress(residual, level=program["level"])
            if len(payload) < len(data):
                if code[0] == FIELDS:
                    return FIELD_RULE, payload
                return (RULE_DELTA if code[0] == ALIGN else RULE), payload
        return encode(data, "zstd-6")
    require(recipe in ALL_RECIPES, "Unknown recipe")
    if recipe == "store":
        return RAW, data
    if recipe in ("shuffle4", "shuffle8"):
        width = int(recipe[-1])
        encoded = zstd.compress(shuffle(data, width), level=6)
        codec = LANES4 if width == 4 else LANES8
    else:
        level = 6 if recipe == "snapshot" else int(recipe.split("-")[1])
        codec, encoded = ZSTD, zstd.compress(data, level=level)
        if recipe == "snapshot" and anchor is not None:
            delta = zstd.compress(xor(data, anchor), level=6)
            if len(delta) < len(encoded):
                codec, encoded = DELTA, delta
    return (codec, encoded) if len(encoded) < len(data) else (RAW, data)


def encode_block(data, recipe, anchor, program, parent, seed=False):
    literal = encode(data, recipe, anchor, program)
    if parent is None:
        return (*literal, 0, 0)
    level = program["level"] if program else int(recipe[5:]) if recipe.startswith("zstd-") else 6
    best = try_share(data, literal, level, parent, literal[0] == STRUCTURE_RULE)
    if len(data) == len(parent.data):
        # An aligned snapshot may change only a few positions per record.
        # Probe contiguous spans to avoid locking to the stride of a record.
        width = min(512, len(data) // 4)
        starts = [i * (len(data) - width) // 3 for i in range(4)]
        same = sum(xor(data[i : i + width], parent.data[i : i + width]).count(0) for i in starts)
        if 3 * same >= width * 4:
            delta = zstd.compress(xor(data, parent.data), level=level)
            if len(delta) < len(best[1]):
                best = (DELTA, delta, len(literal[1]) - len(delta), 0)
    # A small win against another directory can cost much more later if no
    # independent sibling is available. Keep one representative when possible.
    if seed and best[2] * 8 < len(literal[1]):
        return (*literal, 0, 0)
    return best


def make_parent(data, codec, payload):
    body = unpack_structure(payload, len(data)) if codec == STRUCTURE_RULE else None
    return Parent(data, body)


def decode(codec, payload, size, anchor=None):
    require(0 < size <= BLOCK and 0 < len(payload) <= size, "Invalid block bounds")
    if codec in CROSS_CODECS:
        return restore_shared(codec, payload, size, anchor, rules.kernels)
    require(codec in (RAW, ZSTD, LANES4, LANES8, DELTA, *PROGRAM_CODECS), "Unknown block codec")
    if codec == RAW:
        require(len(payload) == size, "Invalid raw block")
        return payload
    steps = None
    if codec == STRUCTURE_RULE:
        n = payload[0]
        require(
            anchor is None and n in (2, 3) and n + 1 < len(payload), "Invalid structure payload"
        )
        code = payload[1 : 1 + n]
        limit = 3 * size + 8192
        dec = zstd.ZstdDecompressor(options={zstd.DecompressionParameter.window_log_max: 22})
        body = dec.decompress(payload[1 + n :], limit + 1)
        require(len(body) <= limit and dec.eof and not dec.unused_data, "Invalid structure frame")
        return reverse_structure(body, code, size, rules.kernels)
    if codec in PROGRAM_CODECS:
        n = payload[0]
        require(1 <= n <= MAX_CODE and n + 1 < len(payload), "Invalid embedded rule")
        require((codec == FIELD_RULE) == (payload[1] == FIELDS), "Rule format mismatch")
        require((codec == RULE_DELTA) == (anchor is not None), "Rule anchor mismatch")
        steps = parse(payload[1 : 1 + n], codec == RULE_DELTA)
        payload = payload[1 + n :]
    dec = zstd.ZstdDecompressor(options={zstd.DecompressionParameter.window_log_max: 21})
    b = dec.decompress(payload, size + 1)
    require(dec.eof and not dec.unused_data and len(b) == size, "Invalid Zstd frame")
    if steps is not None:
        return inverse(b, steps, anchor)
    if codec == DELTA:
        require(anchor is not None, "Missing delta base")
        return xor(b, anchor)
    if codec in (LANES4, LANES8):
        return unshuffle(b, 4 if codec == LANES4 else 8)
    return b
