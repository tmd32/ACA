"""AC18 local phrase models for reversible AC9 and AC11 word streams."""

import struct
from array import array
from compression import zstd

from . import lexicon, notation, tagged
from .core import BLOCK, ACAError, require

WORDS, TAGGED, NOTATION = 1, 2, 4
MAX_TOKENS = 64 * BLOCK
MAX_MODEL = 256 << 10
MAX_MATCH = 512
LENGTHS = 29
EVENTS = 256 + LENGTHS
OFFSETS = 27
MODEL_BYTES = 65536 + 2 * (256 * EVENTS + LENGTHS * OFFSETS)
START = 1 << 32
HEADER = struct.Struct("<IBI")
COUNTS = struct.Struct("<4I")
STATES = struct.Struct("<3Q")
U32 = struct.Struct("<I")
U64 = struct.Struct("<Q")


def _model(frame, expected=MODEL_BYTES):
    try:
        info = zstd.get_frame_info(frame)
        require(
            not info.dictionary_id and info.decompressed_size == expected,
            "Invalid phrase table size",
        )
        dec = zstd.ZstdDecompressor(options={zstd.DecompressionParameter.window_log_max: 18})
        result = dec.decompress(frame, expected + 1)
    except zstd.ZstdError as exc:
        raise ACAError("Invalid phrase table") from exc
    require(dec.eof and not dec.unused_data and len(result) == expected, "Incomplete phrase table")
    return result


def _table(model, pos, rows, columns, bits):
    """An unused row remains entirely zero and cannot be selected by an event."""
    scale = 1 << bits
    table = array("I", [0]) * (rows * scale)
    row = struct.Struct(f"<{columns}H")
    for i in range(rows):
        at = i * scale
        end = at + scale
        for symbol, freq in enumerate(row.unpack_from(model, pos)):
            if not freq:
                continue
            require(at + freq <= end, "Excess phrase probability")
            cell = freq << 20 | symbol
            table[at : at + freq] = array("I", range(cell, cell + (freq << 9), 512))
            at += freq
        require(at == end or at == end - scale, "Short phrase probability")
        pos += row.size
    return table


# Bits, base length and low-bit mask for each symbol. The first distance
# code reuses the previous value and therefore consumes no remainder.
_LENGTHS = tuple(
    (i >> 2, ((4 + (i & 3)) << (i >> 2)) - 2, (1 << (i >> 2)) - 1) for i in range(LENGTHS)
)
_DISTANCES = ((0, 0),) + tuple((i, 1 << i) for i in range(OFFSETS - 1))


def _stacks(frame, n):
    """Validate exact stack extents and the shared AC18/AC24 remainder."""
    a, b, c, limit = COUNTS.unpack_from(frame)
    require(limit <= 16 * n, "Excess phrase remainder bits")
    head = COUNTS.size + ((limit + 7) >> 3)
    start = head + STATES.size
    require(start + 4 * (a + b + c) == len(frame), "Invalid phrase stack lengths")
    require(not limit % 8 or not frame[head - 1] >> (limit % 8), "Nonzero phrase padding")
    return a, b, limit, head


def _decode(model, frame, n, bits):
    """Portable inverse. Two alternating event stacks and a distance stack share one model."""
    require(
        5 <= n <= MAX_TOKENS
        and 9 <= bits <= 11
        and len(model) == MODEL_BYTES
        and 40 <= len(frame) <= 128 * BLOCK,
        "Invalid phrase bounds",
    )
    a, b, limit, head = _stacks(frame, n)
    # Swap a lane together with its boundaries. A refill must stay on the
    # stack for the original lane even with an odd number of literal events.
    left, right, dist = STATES.unpack_from(frame, head)
    require(min(left, right, dist) >= START, "Invalid initial phrase state")
    bound0 = head + STATES.size
    stop0 = bound1 = bound0 + 4 * a
    stop1 = bound2 = bound1 + 4 * b
    stop2 = len(frame)
    events = _table(model, 65536, 256, EVENTS, bits)
    offsets = _table(model, 65536 + 512 * EVENTS, LENGTHS, OFFSETS, 10)
    mask = (1 << bits) - 1
    u32, u64 = U32.unpack_from, U64.unpack_from
    remainder = COUNTS.size
    key = used = distance = 0
    out = bytearray()
    while len(out) < n:
        item = events[(model[key] << bits) + (left & mask)]
        if not item:
            raise ACAError("Unused phrase context")
        symbol = item & 511
        left = (left >> bits) * (item >> 20) + ((item >> 9) & 2047)
        if left < START:
            stop0 -= 4
            if stop0 < bound0:
                raise ACAError("Truncated phrase stack")
            left = (left << 32) | u32(frame, stop0)[0]
        left, right = right, left
        stop0, stop1 = stop1, stop0
        bound0, bound1 = bound1, bound0
        if symbol < 256:
            out.append(symbol)
            key = (key & 255) << 8 | symbol
            continue
        group = symbol - 256
        item = offsets[(group << 10) + (dist & 1023)]
        if not item:
            raise ACAError("Unused phrase context")
        off = item & 511
        dist = (dist >> 10) * (item >> 20) + ((item >> 9) & 2047)
        if dist < START:
            stop2 -= 4
            if stop2 < bound2:
                raise ACAError("Truncated phrase stack")
            dist = (dist << 32) | u32(frame, stop2)[0]
        lb, initial, mask_len = _LENGTHS[group]
        db, high = _DISTANCES[off]
        if used + lb + db > limit:
            raise ACAError("Short phrase remainder")
        # Three states follow the remainder so this fixed-width read is bounded.
        low = u64(frame, remainder + (used >> 3))[0] >> (used & 7)
        used += lb + db
        length = initial + (low & mask_len)
        if off:
            if length == 2:
                raise ACAError("Short explicit phrase")
            distance = high | ((low >> lb) & (high - 1))
        size = len(out)
        if not distance or distance > size or length > MAX_MATCH or size + length > n:
            raise ACAError("Invalid phrase reference")
        pos = size - distance
        if length <= distance:
            out += out[pos : pos + length]
        else:
            out += (out[pos:] * ((length + distance - 1) // distance))[:length]
        key = out[-2] << 8 | out[-1]
    require(
        used == limit
        and stop0 == bound0
        and stop1 == bound1
        and stop2 == bound2
        and left == right == dist == START,
        "Incomplete phrase stream",
    )
    # Release both probability tables before copying a large result.
    del events, offsets
    return bytes(out)


def decode_tokens(frame, middle, kernels=None):
    """Read the shared AC18 model and restore the intermediate token bytes."""
    require(len(frame) > HEADER.size + 40, "Short phrase header")
    n, bits, length = HEADER.unpack_from(frame)
    start = HEADER.size + length
    require(
        5 <= n < middle
        and n <= MAX_TOKENS
        and 9 <= bits <= 11
        and 0 < length <= MAX_MODEL
        and start + 40 <= len(frame),
        "Invalid phrase lengths",
    )
    model = _model(frame[HEADER.size : start])
    if hasattr(kernels, "unphrases"):
        tokens = kernels.unphrases(model, bytes(frame[start:]), n, bits)
    else:
        tokens = _decode(model, frame[start:], n, bits)
    return tokens


def inverse(frame, size, kernels=None):
    require(1 < len(frame) <= size <= 128 * BLOCK, "Invalid phrase group size")
    layout, frame = frame[0], memoryview(frame)[1:]
    middle = size
    if layout == NOTATION:
        middle, frame, config = notation.unpack(frame, size)
    elif layout == TAGGED:
        require(len(frame) > 4, "Short phrase tag header")
        middle = tagged.LENGTH.unpack_from(frame)[0]
        require(4 < middle < size, "Invalid phrase tag size")
        frame = frame[4:]
    else:
        require(layout == WORDS, "Unknown phrase layout")
    tokens = decode_tokens(frame, middle, kernels)
    body = getattr(kernels, "unwords", lexicon.inverse)(tokens, middle)
    if layout == NOTATION:
        return notation.inverse(body, size, *config)
    if layout == TAGGED:
        return tagged.inverse(body, size)
    return body


def encode_tokens(tokens, goal, encode, *, candidates=None):
    """Try a compact model on short streams and a wider model on long ones."""
    if not 96 << 10 <= len(tokens) <= MAX_TOKENS:
        return None
    small = goal == "smallest"
    n = len(tokens)
    bits = 9 if n < BLOCK // 2 else 11 if n >= 3 * BLOCK and small else 10
    if n < BLOCK // 2:
        options = (64,)
    elif not small or n < BLOCK:
        options = (96,)
    elif n < 2 * BLOCK:
        options = (96, 256)
    else:
        options = (256,)
    return _best_model(n, bits, ((tokens, bits, active) for active in options), encode, candidates)


def encode_ranks(tokens, cut, encode, *, candidates=None):
    """Price the complete sorted-rank model, including the compressed context map."""
    n = len(tokens)
    if not 48 << 10 <= n <= MAX_TOKENS:
        return None
    bits = 9 if n < BLOCK // 2 else 10 if n < 3 * BLOCK else 11
    if n < 160 << 10:
        options = ((48, 1),)
    elif n < BLOCK // 2:
        # A dense trial devotes its rows to individual preceding ranks.
        # The pooled trial also permits frequently seen pairs to split off.
        dense = min(128, max(64, (n // (48 << 10)) * 16))
        options = ((dense, 0), (96, 1))
    elif n < BLOCK:
        options = ((160, 1),)
    else:
        options = ((256, 1),)

    args = ((tokens, bits, active, cut, pooled) for active, pooled in options)
    return _best_model(n, bits, args, encode, candidates)


def _best_model(n, bits, options, encode, candidates):
    """Always price the legacy parse, including its compressed table."""
    selected = None
    ordinary = None
    attempts = 0
    for args in options:
        models = candidates(*args) if candidates else (encode(*args),)
        for path, (table, payload) in enumerate(models):
            packed_table = zstd.compress(table, level=17)
            cost = len(packed_table) + len(payload)
            if not path:
                ordinary = cost if ordinary is None else min(cost, ordinary)
            else:
                attempts += 1
            if selected is None or (cost, path) < selected[:2]:
                selected = cost, path, table, packed_table, payload
        del models
    cost, path, model, header, body = selected
    body = HEADER.pack(n, bits, len(header)) + header + body
    stats = dict(
        transformed_bytes=n,
        model_bytes=len(header),
        contexts=len(set(model[:65536])),
        precision_bits=bits,
    )
    if attempts:
        stats.update(
            repriced_trials=attempts,
            repriced_groups=int(bool(path)),
            repriced_saved_bytes=ordinary - cost,
        )
    return body, stats


def _word_streams(data, original):
    from . import routing, solid

    yield WORDS, b"", original
    for kind, _, head, raw, _ in routing._text_layouts(data):
        tokens = lexicon.transform(raw)
        if tokens and len(tokens) <= MAX_TOKENS:
            yield TAGGED if kind == solid.TAGGED_ZSTD else NOTATION, head, tokens


def _screen_score(layout):
    _, head, tokens = layout
    return len(head) + len(zstd.compress(tokens, level=6))


def _mixed_words(data):
    """An ordinary LZMA2 winner can mask a useful word stream in a mixed family."""
    from . import routing, signals

    if not BLOCK <= len(data) <= 96 * BLOCK or len(
        data.translate(None, signals.PRINTABLE)
    ) * 100 > len(data):
        return None
    if not routing._word_probe(data):
        return None
    original = lexicon.transform(data)
    if not original:
        return None
    return min(_word_streams(data, original), key=_screen_score)


def screen(data, route, kernels, decision):
    """Check all full word layouts cheaply before an expensive text search.

    Only an unambiguous large text group with a strong complete phrase
    result can exit early. Price its actual header and compare the selected
    layout with Zstd 22. A close call resumes the ordinary search.
    """
    from . import routing, solid

    if (
        len(data) < 16 * BLOCK
        or route["goal"] != "smallest"
        or route["kind"] != "text"
        or not route.get("words")
        or route["codecs"] != ["zstd-22", "lzma2-text"]
        or any(
            route.get(k) for k in ("edits", "utf8", "units16", "precision", "template", "surfaces")
        )
        or not hasattr(kernels, "phrase_candidates")
        or not hasattr(kernels, "encode_phrases")
        or not routing._word_probe(data)
    ):
        return None
    raw = len(zstd.compress(data, level=6))
    if raw * 8 < len(data):
        return None
    original = lexicon.transform(data)
    if not original:
        return None
    first = second = len(data)
    leader = None
    for layout in _word_streams(data, original):
        cost = _screen_score(layout)
        if cost < first:
            first, second, leader = cost, first, layout
        elif cost < second:
            second = cost
    del original, layout
    if leader is None or first * 100 > raw * 94 or first * 1000 > second * 995:
        return None
    style, head, tokens = leader
    result = encode_tokens(
        tokens, "smallest", kernels.encode_phrases, candidates=kernels.phrase_candidates
    )
    if not result:
        return None
    body, stats = result
    n = 1 + len(head) + len(body)
    # Very large cross-window savings can also favor an ordinary LZMA2
    # trial. Keep both ends of the screen conservative.
    if not first * 60 <= n * 100 <= first * 88 or n * 100 > raw * 76:
        return None
    control = len(head) + len(routing.frame(tokens, "zstd-22"))
    if n * 100 > control * 98:
        return None
    payload = b"".join((bytes([style]), head, body))
    winner = routing._verified_text(data, (solid.PHRASES, payload, 0))
    if decision is not None:
        stats.update(
            feature="phrases",
            baseline_bytes=control,
            candidate_bytes=n,
            screened_groups=1,
            raw_control_bytes=raw,
            word_control_bytes=first,
        )
        decision.update(skipped_plain=True, codec="phrases-ans", phrase_trial=stats)
    return winner


def _word_parts(kind, packed, size):
    """Locate one AC9 word stream, including AC11 reversible outer layouts."""
    from . import solid

    if kind in (solid.WORD_ZSTD, solid.WORD_LZMA):
        return WORDS, 0, size
    if kind in (solid.TAGGED_ZSTD, solid.TAGGED_LZMA):
        return TAGGED, 4, tagged.LENGTH.unpack_from(packed)[0]
    if kind in (solid.NOTATION_ZSTD, solid.NOTATION_LZMA):
        middle, _, _, count, _ = notation.header(packed, size)
        return NOTATION, notation.HEAD.size + count, middle
    return None


def _locate(kind, packed, size):
    from . import solid

    if kind != solid.PHRASES:
        return _word_parts(kind, packed, size)
    base = {WORDS: solid.WORD_ZSTD, TAGGED: solid.TAGGED_ZSTD, NOTATION: solid.NOTATION_ZSTD}
    layout = packed[0]
    require(layout in base, "Unknown word order layout")
    _, start, middle = _word_parts(base[layout], memoryview(packed)[1:], size)
    return layout, start + 1, middle


def reorder(control, size, goal, kernels):
    """Try a new order for the selected vocabulary. Never change its decoder."""
    from . import routing, solid

    order = getattr(kernels, "word_order", None)
    kind, packed, _ = control
    if order is None or goal == "fast" or size < BLOCK or len(packed) < 8192:
        return None
    where = _locate(kind, packed, size)
    if not where:
        return None
    _, start, middle = where
    frame = memoryview(packed)[start:]
    if kind == solid.PHRASES:
        if not hasattr(kernels, "encode_phrases"):
            return None
        tokens = decode_tokens(frame, middle, kernels)
    else:
        tag = solid.SPECIAL[kind][1]
        tokens = solid._inflate(frame, middle - 1, tag, wide=True)
    count = lexicon.HEAD.unpack_from(tokens)[0]
    if count < 512 or len(tokens) < 256 << 10:
        return None
    changed = order(tokens)
    if changed == tokens:
        return None
    del tokens
    stats = None
    if kind == solid.PHRASES:
        encoded = encode_tokens(
            changed,
            goal,
            kernels.encode_phrases,
            candidates=getattr(kernels, "phrase_candidates", None),
        )
        if not encoded:
            return None
        result, stats = encoded
    else:
        codec = "zstd-22" if tag == solid.ZSTD else "lzma2-text"
        result = routing.frame(changed, codec)
    candidate = b"".join((memoryview(packed)[:start], result)) if start else result
    return candidate, count, stats


def propose(best, size, goal, kernels, *, data=None):
    """Challenge the selected word layout. Include the entire model in its price."""
    from . import solid

    encode = getattr(kernels, "encode_phrases", None)
    kind, packed, _ = best
    if encode is None or size < 256 << 10 or len(packed) < 2048 or goal == "fast":
        return None
    parts = _word_parts(kind, packed, size)
    if parts is None:
        if data is None or not (mixed := _mixed_words(data)):
            return None
        layout, prefix, tokens = mixed
    else:
        layout, start, middle = parts
        prefix = memoryview(packed)[:start]
        payload = memoryview(packed)[start:]
        tag = solid.SPECIAL[kind][1]
        tokens = solid._inflate(payload, middle - 1, tag, wide=True)
    encoded = encode_tokens(
        tokens, goal, encode, candidates=getattr(kernels, "phrase_candidates", None)
    )
    if not encoded:
        return None
    body, stats = encoded
    frame = b"".join((bytes([layout]), prefix, body))
    stats.update(feature="phrases", baseline_bytes=len(packed), candidate_bytes=len(frame))
    return frame, stats
