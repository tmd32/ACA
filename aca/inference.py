"""Bounded structure probes for fixed-size records. Only aggregate scores leave the process."""

from collections import Counter
from compression import zstd
from math import log2
from statistics import median

from .fields import MODES, apply_fields, compile_fields, parse_fields
from .rules import kernels


def entropy(data):
    return sum((n / len(data)) * log2(len(data) / n) for n in Counter(data).values())


def _probes(blocks):
    # The two regions can disagree, e.g. a distinct file header or a blank first tile.
    for _, data in sorted(blocks, key=lambda pair: -len(pair[1]))[:4]:
        if len(data) < 2048:
            continue
        offsets = [0]
        if len(data) >= 32768:
            offsets.append((len(data) // 4) // 128 * 128)
        for offset in offsets:
            b = data[offset : offset + 8192]
            if len(set(b)) >= 3:
                yield b


def _rank(samples):
    # Assess the uncertainty of the bytewise residual for each possible stride.
    curves = []
    for b in samples:
        n = min(3072, len(b) - 128)
        first = b[:n]
        curve = []
        for d in range(1, 129):
            deltas = bytes((x - y) & 255 for x, y in zip(b[d : d + n], first, strict=True))
            curve.append(entropy(deltas))
        curves.append(curve)
    scores = []
    for i, group in enumerate(zip(*curves, strict=True)):
        scores.append(
            dict(
                stride=i + 1,
                bits=round(sum(group) / len(group), 4),
                support=sum(v <= min(curve) + 0.18 for v, curve in zip(group, curves, strict=True)),
            )
        )
    scores.sort(key=lambda s: (s["bits"], s["stride"]))
    return scores


def _widths(cols):
    stride = len(cols)
    if stride <= 4:
        return [1] * stride
    changes = [cols[i] - cols[i - 1] for i in range(stride)]
    peaks = [i for i in range(1, stride) if changes[i] > 1.3]
    # Recurrent low-entropy high bytes often mark the ends of words.
    for w in (8, 4, 2):
        if stride % w == 0 and 2 <= stride // w <= 16 and peaks and all(i % w == 0 for i in peaks):
            return [w] * (stride // w)
    edges = [0, *peaks, stride]
    widths = []
    for start, end in zip(edges, edges[1:], strict=False):
        while end - start > 8:
            widths.append(8)
            start += 8
        widths.append(end - start)
    if len(widths) == 1:
        return [stride // 2, stride - stride // 2]
    if len(widths) > 16:
        return [8] * (stride // 8) + ([stride % 8] if stride % 8 else [])
    return widths


def _suggest(samples, stride):
    # Use whole records from each region. Resetting at block boundaries is
    # handled separately in the full program trials.
    data = b"".join(b[: len(b) // stride * stride] for b in samples[:4])
    columns = [data[j::stride] for j in range(stride)]
    bits = [entropy(col) for col in columns]
    widths = _widths(bits)
    rows = len(data) // stride
    fields = []
    hints = []
    starts = []
    start = 0
    for i, w in enumerate(widths):
        # Gather one field, then try a same-row dependency on its nearest
        # equal-size predecessor. The decoder never needs these cost estimates.
        original = bytearray(rows * w)
        for j in range(w):
            original[j::w] = columns[start + j]
        candidate_bases = [None]
        prev = next((k for k in reversed(range(i)) if widths[k] == w), None)
        if prev is not None:
            candidate_bases.append(prev)
        costs = []
        for base in candidate_bases:
            buf = bytes(original)
            if base is not None:
                other = bytearray(rows * w)
                for j in range(w):
                    other[j::w] = columns[starts[base] + j]
                buf = bytes((x - y) & 255 for x, y in zip(buf, other, strict=True))
            for mode in MODES:
                if w == 1 and mode in ("split", "word"):
                    continue
                f = {"width": w, "mode": mode}
                layout = parse_fields(compile_fields({"op": "fields", "fields": [f]}))
                residual = apply_fields(buf, layout, False, kernels)
                cost = len(zstd.compress(residual, level=3))
                if base is not None:
                    f["base"] = base
                costs.append((cost, f))
        original_size = costs[0][0]
        cost, choice = min(costs, key=lambda c: c[0])
        if cost >= original_size * 0.99:
            cost, choice = costs[0]
        hints.append(
            dict(
                start=start,
                **choice,
                estimated_bytes=cost,
                raw_zstd_bytes=original_size,
                byte_entropy=[round(x, 2) for x in bits[start : start + w]],
            )
        )
        fields.append(choice)
        starts.append(start)
        start += w
    return dict(level=12, ops=[dict(op="fields", fields=fields)]), hints


def _long_matches(blocks):
    """Sample matching nonconstant windows in bytes already authorized and read."""
    votes = Counter()
    for _, data in sorted(blocks, key=lambda pair: -len(pair[1]))[:4]:
        for pos in range(65536, len(data) - 16, 4096):
            cue = data[pos : pos + 16]
            if len(set(cue)) < 6:
                continue
            prev = data.rfind(cue, pos - 65535, pos)
            if prev >= 0:
                votes[pos - prev] += 1
    return [dict(distance=d, votes=n) for d, n in votes.most_common(4) if n >= 3]


def _long_candidate(result):
    """Use longer repeats only as a hypothesis. Real trials can reject it."""
    stride = result["stride"]
    for match in result["repeated_distances"]:
        distance = match["distance"]
        if match["votes"] < 4 or distance < 8 * stride or distance % stride:
            continue
        widths = [f["width"] for f in result["fields"]]
        # A second, wider period can represent several small words in a row.
        # Prefer a measured period that divides the longer repetition exactly.
        if stride in (2, 4, 8):
            widths = [stride]
            for score in result["top_strides"]:
                period = score["stride"]
                if (
                    period > stride
                    and period % stride == 0
                    and period // stride <= 16
                    and distance % period == 0
                    and score["support"] * 2 >= result["regions"]
                    and score["bits"] <= result["top_strides"][0]["bits"] + 0.35
                ):
                    widths = [stride] * (period // stride)
                    break
        lag = distance // sum(widths)
        if lag < 2:
            continue
        fields = [dict(width=w, mode="word" if w > 1 else "delta", lag=lag) for w in widths]
        return dict(level=12, ops=[dict(op="fields", fields=fields)])
    return None


def infer_layout(blocks):
    """Estimate one candidate per homogeneous sample, with explicit abstention."""
    samples = list(_probes(blocks))
    size = sum(map(len, samples))
    result = dict(probe_bytes=size, regions=len(samples), candidate=None)
    if not samples:
        return dict(result, reason="too_short_or_constant")
    probe = b"".join(samples)
    if sum(32 <= v <= 126 or v in (9, 10, 13) for v in probe) > size * 0.92:
        return dict(result, reason="mostly_text")
    if entropy(probe) > 7.94 and len(zstd.compress(probe, level=1)) >= size * 0.995:
        return dict(result, reason="no_compressible_structure")
    ranked = _rank(samples)
    best = ranked[0]
    # A multiple of the true stride can win on a handful of noisy pairs.
    # Prefer the fundamental period when its measured cost is almost tied.
    top = min(
        (
            s
            for s in ranked
            if best["stride"] % s["stride"] == 0
            and s["bits"] <= best["bits"] + 0.03
            and s["support"] >= best["support"]
        ),
        key=lambda s: s["stride"],
    )
    lift = median(x["bits"] for x in ranked) - top["bits"]
    result.update(top_strides=ranked[:5], contrast_bits=round(lift, 4))
    result["repeated_distances"] = _long_matches(blocks)
    if top["stride"] < 2 or lift < 0.32 or 2 * top["support"] < len(samples):
        return dict(result, reason="weak_or_inconsistent_stride")
    stride = top["stride"]
    program, hints = _suggest(samples, stride)
    result.update(stride=stride, fields=hints, candidate=program, reason="test_on_sample")
    result["lag_candidate"] = _long_candidate(result)
    return result
