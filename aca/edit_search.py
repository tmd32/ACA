"""Bounded search for repeated rows and edited runs across members."""

import hashlib
import math
import struct
from bisect import bisect_right
from collections import Counter
from compression import zstd

from . import edits as E
from .codecs import shuffle
from .core import BLOCK, require

ANCHOR = struct.Struct("<III")


def _pivot(samples):
    """Pick a central literal, estimating shifts with prefixes and aligned edits with XOR."""
    from .codecs import xor

    price = [len(zstd.compress(x, level=2)) for x in samples]

    def score(i):
        reference = samples[i]
        bank = zstd.ZstdDict(reference, is_raw=True)
        total = price[i]
        for j, sample in enumerate(samples):
            if i == j:
                continue
            shifted = len(zstd.compress(sample, zstd_dict=bank.as_prefix, level=3))
            if len(sample) == len(reference):
                aligned = len(zstd.compress(xor(sample, reference), level=2))
                shifted = min(shifted, aligned)
            total += min(price[j], shifted)
        return total

    return min(range(len(samples)), key=score)


def promote(batch, shapes, order, monitor):
    """Move a central version to the first slot in a related set of files.

    Keep the ordinary affinity order outside the set. At most six head samples
    and thirty prefix comparisons per set, within each existing batch of 64.
    """
    pending = set(order)
    for slot, first in enumerate(order):
        if first not in pending:
            continue
        pending.remove(first)
        item = batch[first]
        if item.size < E.MIN_BLOCK:
            continue
        label = item.name.rpartition("/")[2].casefold()
        chunks = shapes[first][3]
        matches = [slot]
        for j in range(slot + 1, len(order)):
            pos = order[j]
            if pos not in pending:
                continue
            other = batch[pos]
            if not max(E.MIN_BLOCK, item.size // 2) <= other.size <= 2 * item.size:
                continue
            outgoing = shapes[pos][3]
            same = other.name.rpartition("/")[2].casefold() == label
            if same or (len(chunks & outgoing) >= max(3, max(len(chunks), len(outgoing)) // 8)):
                matches.append(j)
        if len(matches) < 3:
            continue
        for j in matches[1:]:
            pending.remove(order[j])
        if len(matches) > 6:
            matches = [matches[i * (len(matches) - 1) // 5] for i in range(6)]
        monitor.tick("match", files=slot)
        samples = [batch[order[j]].read(0, min(128 << 10, batch[order[j]].size)) for j in matches]
        swap = matches[_pivot(samples)]
        order[slot], order[swap] = order[swap], order[slot]
    return order


def _varint(v):
    b = bytearray()
    while v >= 128:
        b.append(128 | (v & 127))
        v >>= 7
    b.append(v)
    return b


def _code(d):
    return (d << 1) ^ -(d < 0)


def _jumps(runs, size):
    table = bytearray()
    prior = 0
    for i, (x, y, _) in enumerate(runs):
        end = runs[i + 1][0] if i + 1 < len(runs) else size
        table += _varint(end - (x if i else 0))
        table += _varint(_code(y - x - prior))
        prior = y - x
    return bytes(table)


def _rank_bits(indices, count):
    bits = max(1, (count - 1).bit_length())
    used = q = 0
    out = bytearray()
    for x in indices:
        q |= x << used
        used += bits
        while used >= 8:
            out.append(q & 255)
            q >>= 8
            used -= 8
    if used:
        out.append(q)
    return out


def _order(runs, a, b, width):
    """One source rank per destination row. Length corrections are signed."""
    if not a or not b or not 2 <= len(a) - 1 <= E.MAX_RUNS or not 2 <= len(b) - 1 <= E.MAX_RUNS:
        return None
    ranks = []
    lengths = bytearray()
    hit = 0
    prev = -1
    for i in range(len(b) - 1):
        start, end = b[i : i + 2]
        middle = (start + end) // 2
        while hit + 1 < len(runs) and runs[hit + 1][0] <= middle:
            hit += 1
        x, y, n = runs[hit]
        if x < end and x + n > start:
            # Select the line containing the actual match. A nearby position
            # may cross a line boundary after a longer value was inserted.
            p = y + max(0, min(n - 1, middle - x))
            rank = bisect_right(a, p) - 1
        else:
            rank = min(prev + 1, len(a) - 2)
        prev = rank
        ranks.append(rank)
        if not width:
            lengths += _varint(_code(end - start - (a[rank + 1] - a[rank])))
    return bytes(E.ORDER.pack(width, len(ranks)) + _rank_bits(ranks, len(a) - 1) + lengths)


def _row_candidate(base, data, runs):
    if len(runs) < 8:
        return None
    n, m = len(base), len(data)
    # Realigned page collections often differ by exact multiples of a stride.
    width = 0
    for x, y, _ in runs:
        width = math.gcd(width, abs(y - x))
        if width < 16 and width:
            break
    if 16 <= width <= 65535 and n % width == 0 and m % width == 0:
        return _order(runs, range(0, n + 1, width), range(0, m + 1, width), width)
    if b"\n" not in data or b"\n" not in base:
        return None
    first = base[:4096]
    if b"\0" in first or b"\0" in data[:4096]:
        return None
    a = E._lines(base)
    b = E._lines(data)
    if not a or not b or len(runs) * 4 < len(b):
        return None
    return _order(runs, a, b, 0)


def maps(base, data, kernels):
    """Keep one main alignment and optionally a row-based alternative."""
    if not (
        E.MIN_BLOCK <= len(base) <= BLOCK
        and E.MIN_BLOCK <= len(data) <= BLOCK
        and len(base) <= 2 * len(data)
        and len(data) <= 2 * len(base)
    ):
        return
    raw = kernels.edit_anchors(base, data, 8, 16, 65536)
    runs = list(ANCHOR.iter_unpack(raw))
    if not runs or sum(k for _, _, k in runs) * 4 < len(data):
        # Dense fixed fields may have no 16-byte anchor at all.
        yield E.LINEAR, b""
        return
    if len(runs) == 1 and runs[0][0] == runs[0][1]:
        yield E.LINEAR, b""
        return
    if table := _row_candidate(base, data, runs):
        yield E.ROWS, table
    yield E.JUMPS, _jumps(runs, len(data))


def _columns(delta, width, kernels):
    """Project frequently changed lanes. Keep isolated exceptions in row order."""
    mask = 0
    dense = bytearray()
    rest = bytearray(delta)
    for i in range(width):
        col = delta[i::width]
        if col.count(0) * 32 <= 31 * len(col):
            mask |= 1 << i
            rest[i::width] = bytes(len(col))
            dense += col
    if not mask or 4 * len(dense) > 3 * len(delta):
        return None
    return b"".join((mask.to_bytes(8, "little"), dense, kernels.edit_sparse(bytes(rest), E.GAPS)))


def _residuals(delta, kernels, goal):
    size = len(delta)
    nz = size - delta.count(0)
    if not nz:
        yield E.GAPS, E.U32.pack(0)
        return
    yield E.RAW, delta
    if 2 * nz <= size:
        for kind in (E.GAPS, E.BUCKETS, E.RUNS, E.SPLIT, E.BANDS):
            result = kernels.edit_sparse(delta, kind)
            if result:
                yield kind, result
                if kind == E.BANDS and goal == "smallest":
                    for shift in (result[0] - 1, result[0] + 1):
                        if 1 <= shift <= 16 and (trial := kernels.edit_sparse(delta, kind, shift)):
                            yield kind, trial
    if nz * 64 >= size and goal != "fast":
        # Price layouts on a prefix. An irregular tail remains reversible.
        head = delta[:65536]
        ref = len(zstd.compress(head, level=3))
        widths = sorted((len(zstd.compress(shuffle(head, w), level=3)), w) for w in E.STRIDES)
        for cost, width in widths[: 2 if goal == "smallest" else 1]:
            if cost < ref:
                if body := _columns(delta, width, kernels):
                    yield 96 + width, body
                yield 16 + width, shuffle(delta, width)


def choose(base, data, goal, kernels):
    """Price the alignment, differences and representation together."""
    best = None
    budget = 4 if goal == "smallest" else 1 if goal == "fast" else 2
    finalists = []
    trials = 0
    for method, table in maps(base, data, kernels):
        if len(table) > len(data) // 2:
            continue
        first_zeros = 0
        for word in (1,) if goal == "fast" else (1, 2, 4):
            delta = kernels.edit_bytes(base, data, method, table, word)
            zero = delta.count(0)
            if zero * 2 < len(delta):
                continue
            if word != 1 and zero < first_zeros * 0.92:
                continue
            if word == 1:
                first_zeros = zero
            for kind, body in _residuals(delta, kernels, goal):
                size = E.PATCH.size + len(table) + len(body)
                if size > 2 * len(data) + 64:
                    continue
                patch = b"".join((E.PATCH.pack(method, word, kind, len(table)), table, body))
                cost = len(zstd.compress(patch, level=5))
                trials += 1
                if len(finalists) < budget or cost < finalists[-1][0]:
                    finalists.append((cost, trials, patch))
                    finalists.sort()
                    del finalists[budget:]
            if zero == len(delta):
                break
    if finalists:
        level = 17 if goal == "smallest" else 12
        best = min((len(zstd.compress(p, level=level)), i, p) for _, i, p in finalists)
        size, _, patch = best
        if 100 * (size + E.ROW.size) <= 72 * len(zstd.compress(data, level=6)):
            return patch, size, trials
    return None


def _candidate(data, hints, kernels, goal):
    """Choose only disjoint targets. Redirect a repeated match to its literal ancestor."""
    side = bytearray(E.COUNT.size)
    prefixes = [0]
    starts = []
    ends = []
    parents = {}
    stats = Counter()
    chunks = []
    for start, amount, refs in hints:
        if len(starts) == E.MAX_PATCHES:
            break
        require(
            0 <= start <= len(data) - amount and (not ends or start >= ends[-1]),
            "Overlapping edit hints",
        )
        chosen = None
        visited = set()
        for pair in refs:
            src, n = parents.get(pair, pair)
            if (src, n) in visited or src + n > start:
                continue
            visited.add((src, n))
            before = bisect_right(ends, src)
            if before < len(starts) and starts[before] < src + n:
                continue
            if not (src >= 0 and n <= 2 * amount and amount <= 2 * n):
                continue
            stats["references_tried"] += 1
            trial = choose(data[src : src + n], data[start : start + amount], goal, kernels)
            if trial:
                patch, cost, trials = trial
                if chosen is None or cost < chosen[0]:
                    chosen = cost, src, n, before, patch
                stats["residual_trials"] += trials
                if goal != "smallest" or cost * 32 < amount:
                    break
        if not chosen:
            continue
        cost, src, n, before, patch = chosen
        if len(side) + E.ROW.size + len(patch) > E.MAX_SIDE:
            continue
        # Only literal offsets survive into the archive. The first transfer
        # copies everything preceding this patch, including its own base.
        anchor = src - prefixes[before]
        side += E.ROW.pack(start, anchor, n, amount, len(patch))
        side += patch
        chunks.append(memoryview(data)[ends[-1] if ends else 0 : start])
        parents[start, amount] = (src, n)
        starts.append(start)
        ends.append(start + amount)
        prefixes.append(prefixes[-1] + amount)
        kind, word, code, _ = E.PATCH.unpack_from(patch)
        stats[("aligned", "shifted", "reordered")[kind] + "_blocks"] += 1
        stats["word_blocks"] += int(word > 1)
        stats["sparse_blocks"] += int(code in (E.GAPS, E.BUCKETS, E.RUNS, E.SPLIT, E.BANDS))
        stats["tiled_blocks"] += int(code == E.BANDS)
        stats["column_blocks"] += int(code >= 16)
        stats["projected_blocks"] += int(code >= 96)
    if not starts:
        return None
    chunks.append(memoryview(data)[ends[-1] :])
    literals = b"".join(chunks)
    E.COUNT.pack_into(side, 0, len(starts))
    stats.update(
        dict(
            blocks=len(starts),
            predicted_bytes=prefixes[-1],
            literal_bytes=len(literals),
            script_bytes=len(side),
        )
    )
    require(len(literals) + prefixes[-1] == len(data), "Wrong edit projection length")
    return literals, side, dict(stats)


def propose(data, hints, goal, baseline, compress, kernels):
    """Recompress independent literal bytes, then compare complete framed groups."""
    if (
        not hints
        or not hasattr(kernels, "edit_anchors")
        or not 2 * E.MIN_BLOCK <= len(data) <= E.MAX_GROUP
    ):
        return None
    selected = _candidate(data, hints, kernels, goal)
    if selected is None:
        return None
    base, side, stats = selected
    levels = (6, 12) if goal == "fast" else (12, 17, 19) if goal == "balanced" else (12, 17, 19, 22)
    stream = min((zstd.compress(side, level=level) for level in levels), key=len)
    del side
    if E.HEADER.size + len(stream) >= baseline:
        return None
    kind, payload, used = compress(base)
    head = E.HEADER.pack(kind, len(base), len(payload))
    if kind:
        head += hashlib.sha256(base).digest()
    if len(head) + len(payload) + len(stream) >= baseline:
        return None
    stats.update(
        base_bytes=len(payload), edit_bytes=len(stream), baseline_bytes=baseline, feature="edits"
    )
    return b"".join((head, payload, stream)), used, stats
