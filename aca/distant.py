"""Cross-file record prediction. Only independently stored spans can become bases."""

import hashlib
import struct
from collections import Counter, OrderedDict
from compression import zstd

from . import rules
from .codecs import shuffle, unshuffle, xor
from .core import BLOCK, ACAError, require

STRUCTURAL = ("records", "schema", "predict")
FEATURES = (
    *STRUCTURAL,
    "tables",
    "indexes",
    "integers",
    "values",
    "decimals",
    "grids",
    "utf8",
    "units16",
    "surfaces",
    "alphabets",
    "edits",
    "precision",
    "deflate",
    "mesh",
    "midi",
)
# Smallest also enables phrase search on eligible streams.
ALL_FEATURES = (*FEATURES, "phrases", "shifts")
PATCH = struct.Struct("<IIIBI32s")
PREFIX = struct.Struct("<IIIII32s")
MIN_PREFIX = 2048
LANDMARK = struct.Struct("<16Q")
MASK = (1 << 64) - 1
WIDTHS = (1, 2, 3, 4, 6, 8, 12, 16, 20, 24, 32, 40, 48, 56, 64)
MIN_BYTES = 8192
MAX_FRAME = 65536
MAX_EDIT = 192 * 1024  # Fits one metadata page with framing.
EDIT = -1  # Internal dispatch only. On disk a separate tag names the transform.
MAX_METADATA = 32 * BLOCK
MAX_PATCHES = 8192
MAX_BASES = 16384


def validate(values):
    require(
        type(values) is list
        and len(values) <= len(ALL_FEATURES)
        and all(type(k) is str and k in ALL_FEATURES for k in values)
        and len(set(values)) == len(values),
        "Invalid structure features",
    )


def _keys(group, data):
    # Same-length, same-family candidates vote at staggered byte positions.
    # Several matching anchors tolerate frequently changing record fields.
    n = len(data)
    return [(group, n, i, data[p : p + 8]) for i in range(16) if (p := (n - 8) * i // 15) >= 0]


def _residual(base, data):
    delta = xor(data, base)
    head = delta[:32768]

    def sample(width):
        return len(zstd.compress(shuffle(head, width) if width > 1 else head, level=1))

    best = min(WIDTHS, key=sample)
    plain = zstd.compress(delta, level=12)
    if best > 1:
        columns = zstd.compress(shuffle(delta, best), level=12)
        if len(columns) * 100 < len(plain) * 98:
            return best, columns
    return 1, plain


def _landmarks(data):
    """Minima of mixed eight-byte shingles from at most five 4 KiB windows."""
    best = [MASK] * 16
    window = 4096
    n = len(data)
    if n <= 5 * window:
        spans = [(0, n)]
    else:
        spans = [(start, start + window) for j in range(5) if (start := (n - window) * j // 4) >= 0]
    for start, stop in spans:
        v = int.from_bytes(data[start : start + 7], "big")
        for c in data[start + 7 : stop]:
            v = (v << 8 | c) & MASK
            # Uniform eight-byte runs are poor anchors on sparse data.
            if (v ^ (v >> 8)) & 0x00FFFFFFFFFFFFFF == 0:
                continue
            h = ((v ^ (v >> 29)) * 0x9E3779B185EBCA87) & MASK
            slot = h >> 60
            if h < best[slot]:
                best[slot] = h
    return best


def _more_keys(entry, group, data, ordinal):
    if type(data) is bytes and hasattr(rules.kernels, "landmarks"):
        values = LANDMARK.unpack(rules.kernels.landmarks(data))
    else:
        values = _landmarks(data)
    result = [(group, h) for h in values if h != MASK]
    if getattr(entry, "name", None):
        result.append((group, entry.name.rpartition("/")[2].casefold(), ordinal))
    return result


def _prefix(base, data):
    # as_prefix consumes exactly one frame. The raw byte string can have any header.
    params = zstd.CompressionParameter
    return zstd.compress(
        data,
        zstd_dict=zstd.ZstdDict(base, is_raw=True).as_prefix,
        options={params.compression_level: 10, params.window_log: 21},
    )


def restore_prefix(base, size, frame, digest):
    require(
        MIN_PREFIX <= len(base) <= BLOCK
        and MIN_PREFIX <= size <= BLOCK
        and 0 < len(frame) <= MAX_FRAME,
        "Invalid prefix bounds",
    )
    try:
        decoder = zstd.ZstdDecompressor(
            zstd_dict=zstd.ZstdDict(base, is_raw=True).as_prefix,
            options={zstd.DecompressionParameter.window_log_max: 21},
        )
        data = decoder.decompress(frame, size + 1)
    except zstd.ZstdError as exc:
        raise ACAError("Invalid prefix frame") from exc
    require(
        decoder.eof
        and not decoder.unused_data
        and len(data) == size
        and hashlib.sha256(data).digest() == digest,
        "Invalid prefix result",
    )
    return data


def restore_edit(base, size, frame, digest, *, direct=True):
    """Materialize one checked block. Metadata edits cannot refer to other patches."""
    from . import edits

    require(
        MIN_PREFIX <= len(base) <= BLOCK
        and MIN_PREFIX <= size <= BLOCK
        and size <= 2 * len(base)
        and len(base) <= 2 * size
        and 0 < len(frame) <= MAX_EDIT,
        "Invalid edit extent bounds",
    )
    script = edits._inflate(frame, 2 * size + 64, window_log=22)
    if direct and hasattr(rules.kernels, "apply_edit"):
        try:
            data = rules.kernels.apply_edit(bytes(base), size, script)
        except ValueError as exc:
            raise ACAError("Invalid native edit extent") from exc
    else:
        data = edits._restore(bytes(base), size, script)
    require(
        len(data) == size and hashlib.sha256(data).digest() == digest,
        "Edit extent checksum mismatch",
    )
    return data


def _edit_block(base, data):
    """Use a stable budget across goals so paired archives can share a manifest."""
    from . import edit_search

    trial = edit_search.choose(base, data, "balanced", rules.kernels)
    if not trial:
        return None
    script, *_ = trial
    return min((zstd.compress(script, level=level) for level in (12, 17)), key=len)


class Index:
    """A bounded encoder-only index. Source bytes are re-read only after an anchor match."""

    def __init__(self, extended=False, *, local=False):
        self.local = local
        self.related = ()
        self.extended = extended
        self.minimum = MIN_PREFIX if extended else MIN_BYTES
        self.pending = None
        self.bases = OrderedDict()
        self.lookup = {}
        self.stats = Counter()

    def remember(self, entry, ordinal, group, data, spans, offset, *, source_offset=None):
        if len(data) < self.minimum or len(spans) != 1 or spans[0][2] != len(data):
            return
        if self.pending is not None and self.pending[0] == offset:
            _, keys = self.pending
            self.pending = None
        else:
            keys = _keys(group, data) if len(data) >= MIN_BYTES else []
            if self.extended:
                keys.extend(_more_keys(entry, group, data, ordinal))
        digest = hashlib.sha256(data).digest()
        # Aligned UTF-8 blocks can start a few bytes before the old ordinal boundary.
        position = ordinal * BLOCK if source_offset is None else source_offset
        self.bases[offset] = (entry, position, spans[0], digest, keys)
        for key in keys:
            self.lookup[key] = offset
        if len(self.bases) > MAX_BASES:
            number, (_, _, _, _, keys) = self.bases.popitem(last=False)
            for key in keys:
                if self.lookup.get(key) == number:
                    del self.lookup[key]

    def predict(self, entry, group, data, offset, active, ordinal=0):
        self.pending = None
        self.related = ()
        if (
            len(data) < self.minimum
            or self.stats["blocks"] >= MAX_PATCHES
            or self.stats["metadata_bytes"] >= MAX_METADATA
        ):
            return None
        keys = _keys(group, data) if len(data) >= MIN_BYTES else []
        if self.extended:
            keys.extend(_more_keys(entry, group, data, ordinal))
        self.pending = (offset, keys)
        votes = Counter()
        for key in keys:
            prior = self.lookup.get(key)
            if prior is not None:
                votes[prior] += 4 if len(key) == 3 else 1
        candidates = []
        local = []
        for n, hits in votes.items():
            old, _, span, _, _ = self.bases[n]
            if hits < 3 or old is entry or len(data) > 2 * span[2] or span[2] > 2 * len(data):
                continue
            if span[0] not in active:
                candidates.append((hits, n))
            elif self.local:
                local.append((hits, n))
        # Only offsets are retained. The group worker reads immutable bytes.
        self.related = tuple(self.bases[n][2] for _, n in sorted(local, reverse=True)[:2])
        if not candidates:
            return None
        self.stats["matched"] += 1
        digest = hashlib.sha256(data).digest()
        best = None
        for _, n in sorted(candidates, reverse=True)[:2]:
            old, position, span, old_hash, _ = self.bases[n]
            if old_hash == digest:
                return None
            prior = old.read(position, span[2])
            require(hashlib.sha256(prior).digest() == old_hash, "Prediction source changed")
            options = []
            if self.extended:
                options.append((0, _prefix(prior, data)))
            if len(prior) == len(data) and len(data) >= MIN_BYTES:
                options.append(_residual(prior, data))
            if self.local and hasattr(rules.kernels, "edit_anchors"):
                if patch := _edit_block(prior, data):
                    options.append((EDIT, patch))
            for width, frame in options:
                size = 1 + (PATCH if width > 0 else PREFIX).size + len(frame)
                limit = MAX_EDIT if width == EDIT else MAX_FRAME
                if len(frame) <= limit and (not best or size < best[0]):
                    best = size, frame, width, span, n, prior
        if not best:
            return None
        size, frame, width, span, n, prior = best
        if self.stats["metadata_bytes"] + size > MAX_METADATA or size * 100 > (
            70 if width > 0 else 55 if width == EDIT else 50
        ) * len(zstd.compress(data, level=6)):
            return None
        if width == EDIT:
            require(
                restore_edit(prior, len(data), frame, digest) == data, "Edit extent trial failed"
            )
            header = b"Z" + PREFIX.pack(*span, len(data), len(frame), digest)
            self.stats["edit_blocks"] += 1
            self.stats["changed_lengths"] += int(len(prior) != len(data))
        elif width:
            require(inverse(prior, width, frame, digest) == data, "Prediction trial failed")
            header = b"X" + PATCH.pack(*span, width, len(frame), digest)
            self.stats["transposed"] += int(width != 1)
        else:
            require(restore_prefix(prior, len(data), frame, digest) == data, "Prefix trial failed")
            header = b"Y" + PREFIX.pack(*span, len(data), len(frame), digest)
            self.stats["prefix_blocks"] += 1
            self.stats["changed_lengths"] += int(len(prior) != len(data))
        self.stats["blocks"] += 1
        self.stats["logical_bytes"] += len(data)
        self.stats["metadata_bytes"] += size
        self.stats["max_distance_bytes"] = max(self.stats["max_distance_bytes"], offset - n)
        return header + frame


def inverse(base, width, frame, digest):
    require(
        MIN_BYTES <= len(base) <= BLOCK and width in WIDTHS and 0 < len(frame) <= MAX_FRAME,
        "Invalid prediction bounds",
    )
    try:
        dec = zstd.ZstdDecompressor(options={zstd.DecompressionParameter.window_log_max: 20})
        body = dec.decompress(frame, len(base) + 1)
    except zstd.ZstdError as exc:
        raise ACAError("Invalid prediction frame") from exc
    require(dec.eof and not dec.unused_data and len(body) == len(base), "Bad residual length")
    if width > 1:
        if hasattr(rules.kernels, "unlanes"):
            body = rules.kernels.unlanes(body, width)
        else:
            body = unshuffle(body, width)
    result = xor(body, base)
    require(hashlib.sha256(result).digest() == digest, "Prediction checksum mismatch")
    return result
