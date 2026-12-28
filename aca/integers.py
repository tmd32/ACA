"""AC14. Signed integer columns for the bounded SQLite record layout.

Resolve an eligible column to its actual stored numbers before prediction.
Both predictor and literal descriptors live in the archive. The decoder
does not need a SQL engine, a trained model or a table of previous rows.
"""

from compression import zstd

from .core import BLOCK

MAX_GROUP = 8 * BLOCK

PLAIN, DELTA, DIRECT = range(3)
NULL = 254
WIDE = 255
MASK = (1 << 32) - 1
MIN_ROWS = 128


def limit(size):
    from .relational import limit as bound

    return bound(size)


def inverse(data, size, kernels=None):
    from .relational import inverse as decode

    return decode(data, size, kernels, integer_columns=True)


def _encode(tags, body, preceding, mode):
    """Reject values with a nonminimal serial type or an unresolved history."""
    from .templates import _number

    if 9 in tags or (11 in tags and (not preceding or 9 in preceding)):
        return None
    previous = at = 0
    last = None
    contexts = {}
    codes, extra = bytearray(), bytearray()
    for row, t in enumerate(tags):
        if t >= 128:
            value = t - 128
        elif t == 0:
            codes.append(NULL)
            continue
        elif 1 <= t <= 4:
            value = int.from_bytes(body[at : at + t], "big", signed=True)
            at += t
            if t == 1:
                # 0 and 1 must use SQLite serial types 8 and 9. The encoder
                # already represented positive one-byte numbers with 128+n.
                if value >= 0:
                    return None
            else:
                bound = 1 << (8 * t - 9)
                if -bound <= value < bound:
                    return None
        elif t in (10, 11):
            value = last if t == 10 else contexts.get(preceding[row])
            if value is None:
                return None
        else:
            return None
        if t in (2, 3, 4, 10, 11):
            last = value
            if preceding and preceding[row] >= 128:
                contexts[preceding[row]] = value
        # Unsigned arithmetic preserves INT_MIN to INT_MAX transitions.
        diff = (value - previous) & MASK
        code = ((diff << 1) ^ -(diff >> 31)) & MASK
        if code >= NULL:
            _number(extra, code - NULL)
            code = WIDE
        codes.append(code)
        if mode == DELTA:
            previous = value
    if at == len(body):
        return codes, extra
    return None


def candidate(tags, body, preceding):
    """Filter on complete streams before the full archive frame competition."""
    if len(tags) < MIN_ROWS or len(body) < 16:
        return None
    delta = _encode(tags, body, preceding, DELTA)
    if delta is None:
        return None
    baseline = len(zstd.compress(tags + body, level=4))
    best = baseline
    choice = None
    if baseline < 80:
        return None
    for mode in (DELTA, DIRECT):
        codes, extra = delta if mode == DELTA else _encode(tags, body, preceding, mode)
        cost = len(zstd.compress(codes + extra, level=4))
        if cost + 24 < best:
            choice = (mode, codes, extra, baseline - cost)
            best = cost
        # A highly predictable series is unlikely to benefit from direct coding.
        if best * 2 < baseline:
            break
    return choice
