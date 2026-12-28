"""AC13. Derive contiguous SQLite index references from a stable row order.

An ordinal always refers to a previously checked table cell. An index page
must prove a complete match before the encoder elides any references. Keys
are an unsigned byte projection, independent of SQL semantics or collations.
"""

from array import array

from . import templates
from .core import BLOCK

MAX_GROUP = 8 * BLOCK
MAX_MAPPING = 8

# All row groups have at most 300,000 bases.
SHIFT = 19
MASK = (1 << SHIFT) - 1
ABSENT = 0xFFFFFFFF


def limit(size):
    from .relational import limit as bound

    return bound(size)


def inverse(data, size, kernels=None):
    from .relational import inverse as decode

    return decode(data, size, kernels, ranked=True)


def append_key(keys, data, at, ordinal, slot):
    """Append a 24-bit projection. Break ties by page and logical cell slot."""
    width = data[at - 1] - 1
    if width < 2:
        return
    t, u = data[at], data[at + 1]
    p = at + width
    if t == 2:
        a = data[p] * 256 + data[p + 1]
        p += 2
    elif t == 1:
        a = data[p]
        p += 1
    elif t in (8, 9):
        a = t - 8
    else:
        return
    if u == 1:
        b = data[p]
    elif u == 2 and data[p] == 0:
        b = data[p + 1]
    elif u in (8, 9):
        b = u - 8
    else:
        return
    key = (((a << 8) | b) << SHIFT) | slot
    keys.append((key << SHIFT) | ordinal)


def order(keys, count):
    keys.sort()
    ranks = array("I", [ABSENT]) * count
    by_rank = array("I")
    for i, key in enumerate(keys):
        ordinal = key & MASK
        by_rank.append(ordinal)
        ranks[ordinal] = i
    keys.clear()
    return by_rank, ranks


class Projection:
    """Share table streams while trying alternate link and index encodings."""

    def __init__(self):
        self.keys = []
        self.perm = bytearray()
        self.refs = bytearray(1)
        self.columns = {}
        self.pages = self.rows = 0
        self.mapped_pages = self.mapped_rows = 0
        self.previous = self.gain = 0
        self.ranks = ()

    def tables(self, count, perm):
        _, self.ranks = order(self.keys, count)
        self.perm += perm

    def ranked_page(self, reverse, cells, links):
        start = None
        if links and len(cells[0][6]) >= 2:
            for link, cell in zip(links, cells, strict=True):
                if link is None or self.ranks[link] == ABSENT:
                    start = None
                    break
                delta = self.ranks[link] - cell[0]
                if delta < 0 or (start is not None and start != delta):
                    start = None
                    break
                start = delta
        if start is None:
            return False
        self.previous = links[-1]
        self.refs[0] = 1
        self.pages += 1
        self.rows += len(cells)
        templates._number(self.refs, 2 + start)
        if reverse:
            return True
        last, previous = len(cells), -2
        for link, cell in zip(links, cells, strict=True):
            ordinal = cell[0]
            d = ordinal - last
            # Equal ordinals are forbidden. Zero can instead predict that
            # this entry points at the physically adjacent table record.
            if d != -1 and link == previous + 1:
                self.perm.append(0)
            else:
                templates._number(self.perm, 2 * d if d >= 0 else -2 * d - 1)
            last, previous = ordinal, link
        return True


def predict(columns):
    """Recode exact repeats of both short and long fields as one symbol.

    Work from right to left. The predictor always sees the original tags of
    the preceding field, including compact integer values used as keys.
    """
    from compression import zstd

    predictions = 0
    for cols in columns.values():
        for j in range(len(cols) - 1, 0, -1):
            previous, current = cols[j - 1].tags, cols[j].tags
            if len(current) < 64 or max(previous) < 128:
                continue
            recent = bytearray(128)
            output = bytearray(current)
            prior = -1
            count = 0
            for i, (key, tag) in enumerate(zip(previous, current, strict=True)):
                # Serial tags 10 and 11 already reference a long field.
                long_field = 2 <= tag <= 7 or tag in (10, 11) or 16 <= tag < 128
                if key >= 128:
                    index = key - 128
                    seen = recent[index]
                    if (tag >= 128 and tag == seen) or (
                        seen == 11 and (tag == 11 or tag == 10 and prior == key)
                    ):
                        output[i] = 9
                        count += 1
                    if tag >= 128:
                        recent[index] = tag
                    elif long_field:
                        recent[index] = 11
                if long_field:
                    prior = key
            if count >= 8 and len(zstd.compress(output, level=4)) + 4 < len(
                zstd.compress(current, level=4)
            ):
                cols[j].tags = output
                predictions += count
    return predictions
