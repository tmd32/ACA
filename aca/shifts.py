"""AC24 translated copies and recent literals for bounded byte sequences."""

import struct
from compression import zstd

from . import phrases as ph
from .core import BLOCK, ACAError, require

MAX_GROUP = ph.MAX_TOKENS
SLOTS = 64
INTERVAL = 32
BITS = 11
MASK = (1 << BITS) - 1
FLAGS = 2 * ph.OFFSETS
BANDS = 4
HEADER = struct.Struct("<BI")
ALL = (1 << SLOTS) - 1


def _rows(history):
    return ph.LENGTHS * (8 if history else 2)


def model_size(history):
    return 65536 + 2 * (256 * ph.EVENTS + _rows(history) * FLAGS + BANDS * 256) + 257 * SLOTS


def _alphabet(data):
    """Check all 256 permutations, including those in unused contexts."""
    values = data[:SLOTS]
    require(len(set(values)) == SLOTS, "Repeated shift palette entry")
    flags = [0] * 256
    for index, x in enumerate(values):
        flags[x] = 1 << index
    alphabet = values + bytes(i for i, flag in enumerate(flags) if not flag)
    rows = []
    for start in range(SLOTS, len(data), SLOTS):
        order = data[start : start + SLOTS]
        mask = 0
        prefix = []
        for j in order:
            if j >= SLOTS or mask & (1 << j):
                raise ACAError("Invalid shift permutation")
            prefix.append(mask)
            mask |= 1 << j
        rows.append((bytes(values[j] for j in order), tuple(prefix)))
    return alphabet, flags, rows


def _literal(row, hot, index):
    """Select in the recent or remaining part of the row's stable partition."""
    order, masks = row
    count = hot.bit_count()
    if index >= count:
        index -= count
        hot ^= ALL
    pos = 0
    for step in (32, 16, 8, 4, 2, 1):
        k = pos + step
        if (masks[k] & hot).bit_count() <= index:
            pos = k
    return order[pos]


def _pull(item, state, frame, stop, bound):
    if not item:
        raise ACAError("Unused shift context")
    state = (state >> BITS) * (item >> 20) + ((item >> 9) & MASK)
    if state < ph.START:
        stop -= 4
        if stop < bound:
            raise ACAError("Truncated shift stack")
        state = (state << 32) | ph.U32.unpack_from(frame, stop)[0]
    return item & 511, state, stop


def _decode(model, frame, n, history):
    """Decode with just the bounded group, including overlapping shifted runs."""
    require(
        5 <= n <= MAX_GROUP
        and history in (0, 1)
        and len(model) == model_size(history)
        and 40 <= len(frame) <= 128 * BLOCK,
        "Invalid shift bounds",
    )
    a, b, limit, head = ph._stacks(frame, n)
    left, right, dist = ph.STATES.unpack_from(frame, head)
    require(min(left, right, dist) >= ph.START, "Invalid initial shift state")
    bound0 = head + ph.STATES.size
    stop0 = bound1 = bound0 + 4 * a
    stop1 = bound2 = bound1 + 4 * b
    stop2 = len(frame)
    rows = _rows(history)
    pos = 65536 + 512 * ph.EVENTS
    alphabet, flags, orders = _alphabet(model[pos + 2 * (rows * FLAGS + BANDS * 256) :])
    events = ph._table(model, 65536, 256, ph.EVENTS, BITS)
    offsets = ph._table(model, pos, rows, FLAGS, BITS)
    deltas = ph._table(model, pos + 2 * rows * FLAGS, BANDS, 256, BITS)
    key = used = distance = after_copy = now = prior = 0
    out = bytearray()
    while len(out) < n:
        size = len(out)
        r = model[key]
        item = events[(r << BITS) + (left & MASK)]
        symbol, left, stop0 = _pull(item, left, frame, stop0, bound0)
        left, right = right, left
        stop0, stop1 = stop1, stop0
        bound0, bound1 = bound1, bound0
        if not size % INTERVAL:
            prior, now = now, 0
        if symbol < 256:
            x = _literal(orders[r], prior | now, symbol) if symbol < SLOTS else alphabet[symbol]
            out.append(x)
            now |= flags[x]
            key = (key & 255) << 8 | x
            after_copy = 0
            continue

        group = symbol - 256
        if history:
            bucket = (distance > 16) + (distance > 256) + (distance > 4096)
            row = 8 * group + 2 * bucket + after_copy
        else:
            row = 2 * group + after_copy
        item = offsets[(row << BITS) + (dist & MASK)]
        off, dist, stop2 = _pull(item, dist, frame, stop2, bound2)
        shift = 0
        if off >= ph.OFFSETS:
            off -= ph.OFFSETS
            band = (off > 0) + (off > 8) + (off > 14)
            item = deltas[(band << BITS) + (dist & MASK)]
            shift, dist, stop2 = _pull(item, dist, frame, stop2, bound2)
            if not shift:
                raise ACAError("Zero translation on a shifted copy")
        lb, base, mask = ph._LENGTHS[group]
        db, high = ph._DISTANCES[off]
        if used + lb + db > limit:
            raise ACAError("Short shift remainder")
        low = ph.U64.unpack_from(frame, ph.COUNTS.size + (used >> 3))[0] >> (used & 7)
        used += lb + db
        length = base + (low & mask)
        if off:
            if length == 2:
                raise ACAError("Short explicit shift reference")
            distance = high | ((low >> lb) & (high - 1))
        if not distance or distance > size or length > ph.MAX_MATCH or size + length > n:
            raise ACAError("Invalid shift reference")
        if shift:
            for _ in range(length):
                out.append((out[-distance] + shift) & 255)
        elif length <= distance:
            out += out[size - distance : size - distance + length]
        else:
            out += (out[-distance:] * ((length + distance - 1) // distance))[:length]
        # On a long copy only the last complete interval and its successor matter.
        end = size + length
        boundary = (end - 1) // INTERVAL * INTERVAL
        if boundary > size:
            if boundary - size >= INTERVAL:
                now = 0
                size = boundary - INTERVAL
            for x in out[size:boundary]:
                now |= flags[x]
            prior, now = now, 0
            size = boundary
        for x in out[size:end]:
            now |= flags[x]
        key = out[-2] << 8 | out[-1]
        after_copy = 1
    require(
        used == limit
        and stop0 == bound0
        and stop1 == bound1
        and stop2 == bound2
        and left == right == dist == ph.START,
        "Incomplete shift stream",
    )
    del events, offsets, deltas, orders
    return bytes(out)


def inverse(frame, size, kernels=None):
    require(HEADER.size + 40 < len(frame) <= size <= MAX_GROUP, "Invalid shift group size")
    history, length = HEADER.unpack_from(frame)
    start = HEADER.size + length
    require(
        history <= 1 and 0 < length <= ph.MAX_MODEL and start + 40 <= len(frame),
        "Invalid shift header",
    )
    view = memoryview(frame)
    model = ph._model(view[HEADER.size : start], model_size(history))
    if hasattr(kernels, "unshifts"):
        try:
            return kernels.unshifts(model, bytes(view[start:]), size, history)
        except ValueError as exc:
            raise ACAError("Invalid native shift stream") from exc
    return _decode(model, view[start:], size, history)


MIN_GROUP = 256 << 10
SPLIT_MIN = 1 << 20
WINDOW = 16 << 10
LONG_MODEL = 8 << 20


def _translated(sample):
    """Count translated six-byte runs whose even and odd lanes both vary."""
    steps = bytes((x - y) & 255 for x, y in zip(sample[1:], sample, strict=False))
    seen = {}
    hits = 0
    for i in range(len(steps) - 4):
        key = steps[i : i + 5]
        if key == b"\x00" * 5:
            continue
        x = sample[i]
        old = seen.get(key)
        hits += (
            old is not None
            and old != x
            and not (x == sample[i + 2] == sample[i + 4])
            and not (sample[i + 1] == sample[i + 3] == sample[i + 5])
        )
        seen[key] = x
    return hits


def probe(data, windows=3, kernels=None):
    """Check bounded, evenly spaced windows without extensions or file names."""
    if len(data) < 4096:
        return None
    width = min(len(data), WINDOW)
    count = min(windows, len(data) // width)
    hits = votes = 0
    measure = getattr(kernels, "shift_hits", _translated)
    for i in range(count):
        start = i * (len(data) - width) // max(1, count - 1)
        found = measure(bytes(data[start : start + width]))
        hits += found
        votes += found >= max(16, width // 48)
    if not votes:
        return None
    return dict(sample_bytes=count * width, translated=hits, windows=count, supporting=votes)


def isolate(block, kernels=None):
    """Give large shifted runs a separate group when most windows agree."""
    sample = probe(block, kernels=kernels)
    return bool(sample and 2 * sample["supporting"] > sample["windows"])


def _context_limits(size):
    """Trade model overhead against more specific predictions on larger groups."""
    if size < 2 * BLOCK:
        return (4, 16)
    if size < 8 * BLOCK:
        return (16, 48)
    if size < 16 * BLOCK:
        return (48, 128)
    return (128, 256)


def propose(data, kernels):
    if not MIN_GROUP <= len(data) <= MAX_GROUP or not hasattr(kernels, "shift_candidates"):
        return None
    if not (sample := probe(data, kernels=kernels)):
        return None
    history = int(len(data) >= LONG_MODEL)
    limits = _context_limits(len(data))
    selected = ordinary = None
    trials = 0
    for active in limits:
        options = kernels.shift_candidates(data, history, active)
        for index, (model, body) in enumerate(options):
            head = min((zstd.compress(model, level=level) for level in (17, 22)), key=len)
            cost = HEADER.size + len(head) + len(body)
            if not index:
                ordinary = cost if ordinary is None else min(cost, ordinary)
            else:
                trials += 1
            if selected is None or (cost, index) < selected[:2]:
                selected = cost, index, head, body, active
        del options, model, body
    size, index, head, body, active = selected
    frame = HEADER.pack(history, len(head)) + head + body
    return frame, dict(
        feature="shifts",
        candidate_bytes=size,
        model_bytes=len(head),
        history_groups=history,
        model_trials=len(limits),
        context_limit=active,
        repriced_trials=trials,
        repriced_groups=index,
        repriced_saved_bytes=ordinary - size,
        **sample,
    )
