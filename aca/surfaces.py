"""AC20. A fitted integer predictor for groups of aligned 16-bit samples.

Training only runs during packing. Restoration uses the ten signed bytes
stored in the frame, with no floating point, external dictionary or model.
"""

import struct
import sys
from array import array
from collections import Counter
from compression import zstd

from . import signals
from .core import BLOCK, ACAError, require

MAX_GROUP = 64 * BLOCK
MIN_GROUP = 1 << 16
BIG, OFFSET, CENTER = 1, 2, 4
PARAMS = struct.Struct("<HB10b")
HEADER = struct.Struct("<HB10bH")
STATES = struct.Struct("<5I")
ROW = struct.Struct("<137H")
TABLE_BYTES = 20 * ROW.size
SCALE = 4096
LOW = 1 << 16


def _unpack(frame, size):
    require(
        4 <= size <= MAX_GROUP and len(frame) >= HEADER.size,
        "Invalid surface size",
    )
    width, flags, *weights, packed = HEADER.unpack_from(frame)
    require(
        16 <= width <= 4096 and flags <= 7 and sum(weights) == 64,
        "Invalid surface parameters",
    )
    start = int(bool(flags & OFFSET))
    n, tail = divmod(size - start, 2)
    at = HEADER.size + start + tail
    body = at + packed
    require(
        0 < packed <= TABLE_BYTES + 256 and STATES.size <= len(frame) - body <= STATES.size + 4 * n,
        "Invalid surface body length",
    )
    section = frame[at:body]
    try:
        info = zstd.get_frame_info(section)
        require(
            not info.dictionary_id and info.decompressed_size == TABLE_BYTES,
            "Invalid surface table size",
        )
        dec = zstd.ZstdDecompressor(options={zstd.DecompressionParameter.window_log_max: 14})
        table = dec.decompress(section, TABLE_BYTES + 1)
    except zstd.ZstdError as exc:
        raise ACAError("Invalid surface table frame") from exc
    require(
        len(table) == TABLE_BYTES and dec.eof and not dec.unused_data,
        "Incomplete surface table",
    )
    return width, flags, weights, table, start, n, tail, body


def _lookup(model):
    tables = []
    for counts in ROW.iter_unpack(model):
        total = sum(counts)
        require(total in (0, SCALE), "Invalid surface frequencies")
        row = array("I")
        for symbol, freq in enumerate(counts):
            if freq:
                base = symbol | ((freq - 1) << 8)
                row.extend(base | (offset << 20) for offset in range(freq))
        tables.append(row)
    return tables


def _residuals(src, model, n, width):
    tables = _lookup(model)
    low_bytes, *states = STATES.unpack_from(src)
    extra = STATES.size
    bound = p = extra + low_bytes
    require(
        p <= len(src) and not (len(src) - p) % 2 and min(states) >= LOW,
        "Invalid initial surface states",
    )
    codes = array("H", [0]) * n
    cols = (width + 4) // 8
    top = [0] * cols
    above = [0] * cols
    prev = last = pos = bits = used = 0
    for i in range(0, n, 8):
        ctx = (1 + top[pos] + ((prev + last) >> 2) + (above[pos] >> 1)).bit_length() - 1
        row = tables[ctx]
        if not row:
            raise ACAError("Missing surface context")
        total = 0
        for j in range(i, min(i + 8, n)):
            lane = j & 3
            x = states[lane]
            cell = row[x & 4095]
            x = (x >> 12) * (1 + ((cell >> 8) & 4095)) + (cell >> 20)
            if x < LOW:
                if p + 2 > len(src):
                    raise ACAError("Truncated surface states")
                x = (x << 16) | src[p] | (src[p + 1] << 8)
                p += 2
            states[lane] = x
            s = cell & 255
            if s >= 128:
                b = s - 121
                while used < b:
                    if extra == bound:
                        raise ACAError("Truncated surface bits")
                    bits |= src[extra] << used
                    extra += 1
                    used += 8
                s = (1 << b) | (bits & ((1 << b) - 1))
                used -= b
                bits >>= b
            codes[j] = s
            total += s
        last = above[pos] = top[pos]
        prev = top[pos] = total
        pos = (pos + 1) % cols
    require(
        states == [LOW] * 4 and p == len(src) and extra == bound and bits == 0,
        "Invalid surface termination",
    )
    return codes


def _integrate(z, w, weights):
    # Reinterpret reconstructed words as signed samples for the inner product.
    a = memoryview(z).cast("B").cast("h")
    c0, c1, c2, c3, c4, c5, c6, c7, c8, c9 = weights
    stop = min(len(z), 2 * w)
    left = 0
    for i in range(stop):
        q = z[i]
        left = z[i] = (left + ((q >> 1) ^ -(q & 1))) & 65535
    for start in range(stop, len(z), w):
        for j in range(start, min(start + w, len(z))):
            t = j - w
            q = z[j]
            delta = (q >> 1) ^ -(q & 1)
            if j < start + 2 or j >= start + w - 2:
                z[j] = (z[t] + delta) & 65535
                continue
            v = t - w
            p = (
                32
                + c0 * a[j - 1]
                + c1 * a[t]
                + c2 * a[t + 1]
                + c3 * a[t - 1]
                + c4 * a[j - 2]
                + c5 * a[v]
                + c6 * a[t - 2]
                + c7 * a[t + 2]
                + c8 * a[v - 1]
                + c9 * a[v + 1]
            )
            z[j] = ((p >> 6) + (-delta if p & 32 else delta)) & 65535


def inverse(frame, size, kernels=None):
    width, flags, weights, table, start, n, tail, body = _unpack(frame, size)
    if hasattr(kernels, "unsurface"):
        try:
            return kernels.unsurface(bytes(frame), table, size)
        except ValueError as exc:
            raise ACAError("Invalid native surface frame") from exc
    codes = _residuals(memoryview(frame)[body:], table, n, width)
    _integrate(codes, width, weights)
    if flags & CENTER:
        for i in range(n):
            codes[i] ^= 32768
    if (sys.byteorder == "big") != bool(flags & BIG):
        codes.byteswap()
    i = HEADER.size
    return b"".join((frame[i : i + start], codes, frame[i + start : i + start + tail]))


def support(data, *, quick=False):
    """Return the strongest physical layout and the number of agreeing windows."""
    if len(data) < 16384:
        return None
    size = min(65536, len(data))
    count = min(3 if quick else 7, len(data) // size)
    votes = Counter()
    for i in range(count):
        start = ((len(data) - size) * (2 * i + 1) // (2 * count)) & ~1
        code, gap = signals._pick(data[start : start + size])
        if code >= signals.RECORD or code & 7 not in (
            signals.MEAN,
            signals.GRADIENT,
            signals.MEDIAN,
        ):
            continue
        flags = (BIG if code & signals.BIG else 0) | (OFFSET if code & signals.ODD else 0)
        if 16 <= gap <= 4096:
            votes[gap, flags] += 1
    if not votes:
        return None
    (width, flags), best = votes.most_common(1)[0]
    return dict(width=width, flags=flags, agreeing=best, positive=votes.total(), windows=count)


def hint(data, *, quick=False):
    """Use short independent windows, preserving the original two-byte phase."""
    stats = support(data, quick=quick)
    if not stats or not quick and stats["agreeing"] * 3 < stats["windows"]:
        return None
    return stats["width"], stats["flags"]


def _points(data, w, flags, count):
    """Fit signed and unsigned samples without learning a byte order at decode time."""
    first = int(bool(flags & OFFSET))
    n = (len(data) - first) // 2
    raw = memoryview(data)[first : first + 2 * n]
    if (sys.byteorder == "big") != bool(flags & BIG):
        a = array("H")
        a.frombytes(raw)
        a.byteswap()
    else:
        a = raw.cast("H")
    offsets = (-1, -w, 1 - w, -w - 1, -2, -2 * w, -w - 2, 2 - w, -2 * w - 1, 1 - 2 * w, 0)
    samples = []
    signed = unsigned = 0
    for i in range(count):
        j = 2 * w + (n - 2 * w) * (2 * i + 1) // (2 * count)
        if 2 <= j % w < w - 2:
            row = tuple(a[j + k] for k in offsets)
            if any(v != row[0] for v in row[1:]):
                samples.append(row)
                signed += abs((row[0] ^ 32768) - (row[-1] ^ 32768))
                unsigned += abs(row[0] - row[-1])
    center = unsigned < signed
    flip = 0 if center else 32768
    diffs = []
    for row in samples:
        base = row[0] ^ flip
        d = tuple((v ^ flip) - base for v in row[1:])
        if max(map(abs, d)) <= 4096:
            diffs.append(d)
    return diffs, flags | (CENTER if center else 0)


def _solve(rows, rounds=6):
    """Iteratively downweight outliers. The tenth tap is the target minus left."""
    from math import sumprod

    if len(rows) < 64:
        return None
    columns = list(zip(*rows, strict=True))
    x = [0.0] * 9
    for _ in range(rounds):
        weights = [1.0 / max(1.0, abs(r[-1] - sumprod(x, r[:-1]))) for r in rows]
        matrix = []
        for i in range(9):
            weighted = [a * b for a, b in zip(weights, columns[i], strict=True)]
            out = [matrix[j][i] for j in range(i)]
            out.extend(sumprod(weighted, columns[j]) for j in range(i, 10))
            out[i] += len(rows) * 0.01
            matrix.append(out)
        # The positive diagonal penalty keeps the normal equations nonsingular.
        for i in range(9):
            pivot = matrix[i]
            s = pivot[i]
            for j in range(i, 10):
                pivot[j] /= s
            for k in range(9):
                if i == k:
                    continue
                row = matrix[k]
                s = row[i]
                for j in range(i, 10):
                    row[j] -= s * pivot[j]
        x = [r[-1] for r in matrix]
    q = [round(v * 64) for v in x]
    coeff = (64 - sum(q), *q)
    return coeff if min(coeff) >= -128 and max(coeff) <= 127 else None


def _encode(data, params, kernels):
    raw = kernels.encode_surface(data, params)
    table = zstd.compress(raw[:TABLE_BYTES], level=9)
    first = int(bool(params[2] & OFFSET))
    edges = data[:first] + (data[-1:] if (len(data) - first) & 1 else b"")
    prefix = params + struct.pack("<H", len(table)) + edges
    return b"".join((prefix, table, memoryview(raw)[TABLE_BYTES:])), len(table)


def propose(data, goal, kernels):
    """Compete on the complete frame. Preserve unpaired border bytes verbatim."""
    if not MIN_GROUP <= len(data) <= MAX_GROUP or not hasattr(kernels, "encode_surface"):
        return None
    guess = hint(data)
    if guess is None:
        return None
    width, flags = guess
    rows, flags = _points(data, width, flags, min(4096, len(data) // 32))
    fit = _solve(rows)
    default = (48, 40, 8, -16, -8, -8, 0, 0, 0, 0)
    gradient = (64, 64, 0, -64, 0, 0, 0, 0, 0, 0)
    choices = [fit or default]
    if goal == "smallest":
        choices.extend([default, gradient, (32, 32) + (0,) * 8])
    best = None
    for coeff in dict.fromkeys(choices):
        params = PARAMS.pack(width, flags, *coeff)
        frame, size = _encode(data, params, kernels)
        if best is None or len(frame) < len(best):
            best = frame
            info = dict(
                model_bytes=size,
                fitted_groups=int(coeff == fit),
                surface_trials=len(set(choices)),
                transformed_bytes=len(data),
            )
        del frame
    return best, info
