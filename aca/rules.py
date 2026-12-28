"""A bounded byte-transform language. Programs contain data, never executable code."""

from __future__ import annotations

import struct
from collections import Counter

from .core import EXTENSION_GROUPS, FAMILIES, require
from .fields import FIELDS, apply_fields, compile_fields, parse_fields
from .structures import STRUCTURES, is_structured, validate_op

try:
    import aca_kernels_v1 as kernels
except ImportError:
    kernels = None

LANES, PREDICT, ALIGN = 1, 2, 3
TAP = struct.Struct("<Hb")
SHIFT = struct.Struct("<h")
MAX_STEPS = 4
MAX_CODE = 83


def integer(x, low, high):
    require(type(x) is int and low <= x <= high, "Rule parameter out of range")
    return x


def validate_program(p):
    require(type(p) is dict and p.keys() == {"ops", "level"}, "Expected ops and level")
    ops = p["ops"]
    require(type(ops) is list and 1 <= len(ops) <= MAX_STEPS, "Use one through four operations")
    structural = type(ops[0]) is dict and ops[0].get("op") in STRUCTURES
    integer(p["level"], 1, 19 if structural else 12)
    for i, op in enumerate(ops):
        require(type(op) is dict, "Invalid instruction")
        if op.get("op") in STRUCTURES:
            require(len(ops) == 1, "Use one structure operation per program")
            validate_op(op)
        elif op.get("op") == "fields":
            require(len(ops) == 1, "Use fields as a standalone operation")
            compile_fields(op)
        elif op.get("op") == "lanes":
            require(op.keys() == {"op", "width"}, "Expected lanes width")
            integer(op["width"], 2, 64)
        elif op.get("op") == "predict":
            require(op.keys() == {"op", "taps"}, "Expected predictor taps")
            taps = op["taps"]
            require(type(taps) is list and 1 <= len(taps) <= 4, "Choose 1 to 4 taps")
            last = 0
            for pair in taps:
                require(type(pair) is list and len(pair) == 2, "Expected [distance, weight]")
                last = integer(pair[0], last + 1, 65535)
                require(integer(pair[1], -127, 127) != 0, "Zero weight")
        else:
            require(
                op.get("op") == "align" and not i and op.keys() == {"op", "radius"},
                "Unknown operation or misplaced align",
            )
            integer(op["radius"], 1, 32767)
    return p


def validate_rules(rules, by_extension=False):
    groups = EXTENSION_GROUPS if by_extension else FAMILIES
    require(type(rules) is dict and all(g in groups for g in rules), "Unknown rule family")
    for options in rules.values():
        require(type(options) is list and 1 <= len(options) <= 4, "Use 1 to 4 rules per family")
        for option in options:
            validate_program(option)


def check_synthetic(program):
    """Smoke-test one validated program including odd sizes and missing anchors."""
    validate_program(program)
    if is_structured(program):
        from .structures import check_structure

        return check_structure(program["ops"][0], kernels)
    lengths = [1, 7, 127, 4099, 65539]
    for n in lengths:
        sample = (bytes(range(251)) * (1 + n // 251))[:n]
        for anchor in (None, sample[3:] + sample[:3]):
            code, data = transform(sample, program, anchor)
            if code:
                steps = parse(code, anchor is not None and uses_base(program))
                data = inverse(data, steps, anchor)
            require(data == sample, "Rule failed the synthetic inverse check")
    return dict(round_trip=True, cases=2 * len(lengths), backend="native" if kernels else "python")


def uses_base(program):
    return program["ops"][0]["op"] == "align"


def combine(a, b):
    require(len(a) == len(b), "Mismatched anchor size")
    if kernels:
        return kernels.combine(a, b)
    return (int.from_bytes(a, "little") ^ int.from_bytes(b, "little")).to_bytes(len(a), "little")


def predict(data, spec, reverse):
    if kernels:
        return kernels.predict(data, spec, reverse)
    taps = list(TAP.iter_unpack(spec))
    out = bytearray(data)
    reference = out if reverse else data
    if not reverse:
        taps = [(d, -w) for d, w in taps]
    # Preserve the initial history. Each dependency points strictly backwards.
    for i in range(taps[-1][0], len(data)):
        v = data[i]
        for distance, coefficient in taps:
            v += reference[i - distance] * coefficient
        out[i] = v & 255
    return bytes(out)


def find_shift(block, base, radius):
    """Vote with short probes. A bad vote costs space, never correctness."""
    votes = Counter()
    step = max(1, len(block) // 11)
    for i in range(step, len(block) - 32, step):
        at = base.find(block[i : i + 32], max(0, i - radius), i + radius + 32)
        if at >= 0:
            votes[at - i] += 1
    return votes.most_common(1)[0][0] if votes else 0


def shifted(base, shift):
    if shift == 0:
        return base
    return base[shift:] + base[:shift]


def transform(data, program, anchor):
    """Return the inverse description together with transformed bytes."""
    require(not is_structured(program), "Use the structure encoder for ACA4")
    code = bytearray()
    for op in program["ops"]:
        if op["op"] == "fields":
            layout = compile_fields(op)
            return layout, apply_fields(data, parse_fields(layout), False, kernels)
        if op["op"] == "align":
            if anchor is not None:
                shift = find_shift(data, anchor, op["radius"])
                data = combine(data, shifted(anchor, shift))
                code.append(ALIGN)
                code.extend(SHIFT.pack(shift))
        elif op["op"] == "lanes":
            width = op["width"]
            data = b"".join(data[i::width] for i in range(width))
            code.extend((LANES, width))
        else:
            spec = b"".join(TAP.pack(*p) for p in op["taps"])
            data = predict(data, spec, False)
            code.extend((PREDICT, len(op["taps"])))
            code.extend(spec)
    return bytes(code), data


def parse(code, anchored):
    """Validate all instructions before running even the first inverse operation."""
    require(1 <= len(code) <= MAX_CODE, "Invalid program length")
    if code[0] == FIELDS:
        require(not anchored, "Field programs cannot use an anchor")
        return [(FIELDS, parse_fields(code))]
    require(len(code) <= 56, "Invalid ACA2 program length")
    steps = []
    pos = 0
    while pos < len(code):
        require(len(steps) < MAX_STEPS and pos + 2 <= len(code), "Invalid instruction boundary")
        op, n = code[pos : pos + 2]
        pos += 2
        if op == ALIGN:
            require(not steps and anchored and pos < len(code), "Invalid anchor instruction")
            arg = SHIFT.unpack_from(code, pos - 1)[0]
            require(-32767 <= arg <= 32767, "Shift out of range")
            pos += 1
        elif op == LANES:
            arg = integer(n, 2, 64)
        else:
            require(op == PREDICT and 1 <= n <= 4 and pos + 3 * n <= len(code), "Invalid predictor")
            arg = code[pos : pos + 3 * n]
            last = 0
            for d, c in TAP.iter_unpack(arg):
                require(last < d and -127 <= c <= 127 and c != 0, "Invalid dependency")
                last = d
            pos += 3 * n
        steps.append((op, arg))
    require((steps[0][0] == ALIGN) == anchored, "Anchor flag mismatch")
    return steps


def inverse(data, steps, anchor):
    for op, arg in reversed(steps):
        if op == FIELDS:
            data = apply_fields(data, arg, True, kernels)
        elif op == ALIGN:
            data = combine(data, shifted(anchor, arg))
        elif op == LANES:
            if hasattr(kernels, "unlanes"):
                data = kernels.unlanes(data, arg)
                continue
            out = bytearray(len(data))
            p = 0
            for i in range(arg):
                n = len(range(i, len(data), arg))
                out[i::arg] = data[p : p + n]
                p += n
            data = bytes(out)
        else:
            data = predict(data, arg, True)
    return data


def signals(blocks):
    """Content-free diagnostics for authors. Inspect at most 64 KiB of already-read data."""
    sample = max((b for _, b in blocks), key=len, default=b"")[:65536]
    # The first differences' concentration detects smooth signals even when
    # consecutive bytes almost never match. Include common page and row sizes.
    scores = []
    for lag in [*range(1, 65), 96, 128, 192, 256, 512, 1024, 2048, 4096]:
        if len(sample) < lag + 128:
            continue
        n = min(3072, len(sample) - lag)
        counts = Counter(
            (a - b) & 255 for a, b in zip(sample[lag : lag + n], sample[:n], strict=True)
        )
        scores.append(
            {
                "lag": lag,
                "equal": round(counts[0] / n, 4),
                "small_delta": round(sum(counts[i & 255] for i in range(-3, 4)) / n, 4),
                "modal_delta_share": round(max(counts.values()) / n, 4),
            }
        )
    scores.sort(key=lambda r: -(r["small_delta"] + r["equal"] + r["modal_delta_share"]))
    shifts = []
    bases = {}
    for j, b in blocks:
        key = (j, len(b))
        if key in bases and len(b) >= 4096 and b != bases[key] and len(shifts) < 16:
            shift = find_shift(b, bases[key], 32767)
            if shift:
                shifts.append(shift)
        else:
            bases.setdefault(key, b)
    return dict(top_lags=scores[:6], observed_shifts=shifts, probe_bytes=len(sample))
