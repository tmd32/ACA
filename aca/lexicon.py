"""A group-local, self-describing word transform. No external dictionary is needed."""

import re
import struct
from collections import Counter

from .core import BLOCK, ACAError, require

LIMIT = 48000
WIDTH = 48
SINGLE = 64
# Tabs and line breaks stay literal. All bytes outside the literal alphabet are escaped.
MARKS = bytes([*range(5, 9), 11, 12, *range(14, 32), *range(127, 255)])
DOUBLE = (len(MARKS) - SINGLE) * 256
SLOTS = {v: i for i, v in enumerate(MARKS)}
HEAD = struct.Struct("<I")
TOKENS = re.compile(rb"[a-zA-Z]+|[\x80-\xff]+|[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
WORD = re.compile(rb"[a-zA-Z]{1,48}")
LITERALS = re.compile(rb"[\x09\x0a\x0d\x20-\x7e]+")
MAX_KEYS = 1 << 19


def symbol(i):
    if i < SINGLE:
        return bytes([MARKS[i]])
    if i < SINGLE + DOUBLE:
        return bytes([MARKS[SINGLE + (i - SINGLE) // 256], (i - SINGLE) & 255])
    return b"\xff" + (i - SINGLE - DOUBLE).to_bytes(2, "little")


def vocabulary(data):
    freq = Counter()
    for m in TOKENS.finditer(data):
        if m.end() - m.start() > WIDTH:
            continue
        word = m[0]
        if not 65 <= word[0] <= 122:
            continue
        if word[0] <= 90 and (word.istitle() or word.isupper()):
            word = word.lower()
        if len(freq) < MAX_KEYS or word in freq:
            freq[word] += 1
    words = [w for w, n in freq.most_common(LIMIT) if n >= 5 and (len(w) > 1 or n > 8192)]
    # Group words by frequency first, then cluster similar spellings within each band.
    for i in range(SINGLE, len(words), 1024):
        words[i : i + 1024] = sorted(words[i : i + 1024])
    return words


def transform(data):
    """Use a short code for recurring ASCII words. Return None if the filter is unsuitable."""
    from . import rules

    if not 4096 <= len(data) <= 128 * BLOCK:
        return None
    if type(data) is bytes and hasattr(rules.kernels, "encode_words"):
        try:
            return rules.kernels.encode_words(data, LIMIT)
        except OverflowError:
            # A bounded native probe chain can decline a colliding table.
            pass
    return _transform(data)


def _transform(data):
    words = vocabulary(data)
    if len(words) < 16:
        return None
    codes = {}
    for i, w in enumerate(words):
        token = symbol(i)
        codes[w] = token
        if w.islower():
            codes[w.title()] = b"\x01" + token
            if len(w) > 1:
                codes[w.upper()] = b"\x02" + token
    out = bytearray(HEAD.pack(len(words)) + b"\0".join(words) + b"\0")
    end = 0
    last = False
    for m in TOKENS.finditer(data):
        start = m.start()
        w = m[0]
        code = codes.get(w)
        if code:
            if not (last and start == end + 1 and data[end] == 32):
                out += data[end:start]
            out += code
            last = True
        else:
            out += data[end:start]
            if w[0] < 65 or w[0] > 122:
                for j in range(0, len(w), 255):
                    part = w[j : j + 255]
                    out += bytes([0, len(part)]) + part
            else:
                out += w
            last = False
        end = m.end()
        if len(out) >= len(data):
            return None
    out += data[end:]
    return bytes(out) if len(out) < len(data) else None


_LITERAL = -1
_INVALID = -2


def _base(c):
    """Return a literal marker or the first index covered by this prefix."""
    if c in SLOTS:
        i = SLOTS[c]
        return i if i < SINGLE else SINGLE + ((i - SINGLE) << 8)
    if c == 255:
        return SINGLE + DOUBLE
    return _LITERAL if c in (9, 10, 13) or 32 <= c < 127 else _INVALID


_WORD_BASE = tuple(_base(c) for c in range(256))


def inverse(data, size):
    """Reference inverse for ACA9, bounded by the declared raw output size."""
    require(4 < len(data) < size <= 128 * BLOCK, "Invalid word group size")
    count = HEAD.unpack_from(data)[0]
    require(0 < count <= LIMIT, "Invalid word count")
    words = []
    pos = 4
    for _ in range(count):
        stop = data.find(b"\0", pos, pos + WIDTH + 1)
        require(stop > pos and WORD.fullmatch(data, pos, stop), "Invalid word table")
        words.append(b" " + data[pos:stop])
        pos = stop + 1
    # Each entry already contains the space between consecutive words.
    # Strip it for the first word and after a literal or escape.
    first = True
    # A whole entry fits up to this offset, including its leading space.
    safe = size - WIDTH - 1
    end = len(data)
    kinds = _WORD_BASE
    out = bytearray()
    while pos < end:
        c = data[pos]
        pos += 1
        idx = kinds[c]
        if idx == _LITERAL:
            # Skip the regexp on the frequent single punctuation byte.
            if pos == end or kinds[data[pos]] != _LITERAL:
                if len(out) == size:
                    raise ACAError("Excess word literals")
                out.append(c)
            else:
                stop = LITERALS.match(data, pos).end()
                if len(out) + stop - pos + 1 > size:
                    raise ACAError("Excess word literals")
                out += data[pos - 1 : stop]
                pos = stop
            first = True
            continue
        case = 0
        if idx < 0:
            if not c:
                require(pos < end and data[pos] > 0, "Invalid word escape")
                n = data[pos]
                pos += 1
                require(pos + n <= end and len(out) + n <= size, "Invalid word literal run")
                out += data[pos : pos + n]
                pos += n
                first = True
                continue
            if c not in (1, 2):
                raise ACAError("Invalid word symbol")
            if pos == end:
                raise ACAError("Missing cased word")
            case = c
            c = data[pos]
            pos += 1
            idx = kinds[c]
            if idx < 0:
                raise ACAError("Invalid word symbol")
        if idx >= SINGLE:
            if c == 255:
                if pos + 2 > end:
                    raise ACAError("Short word index")
                idx += data[pos] + (data[pos + 1] << 8)
                pos += 2
            else:
                if pos == end:
                    raise ACAError("Short word index")
                idx += data[pos]
                pos += 1
        if idx >= count:
            raise ACAError("Unknown word index")
        w = words[idx][1:] if first else words[idx]
        if len(out) > safe and len(out) + len(w) > size:
            raise ACAError("Excess word expansion")
        if case == 1:
            letters = 1 if first else 2
            w = w[:letters].upper() + w[letters:]
        elif case == 2:
            w = w.upper()
        out += w
        first = False
    require(len(out) == size, "Short word output")
    del words
    return bytes(out)
