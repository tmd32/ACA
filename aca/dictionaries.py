"""Bounded training across files and accounting for every byte of a shared dictionary."""

from __future__ import annotations

import hashlib
import struct
from collections import Counter
from compression import zstd

from .core import BLOCK

HEADER = struct.Struct("<II32s")
REFERENCE = struct.Struct("<I")
MAX_COUNT = 64
MAX_BYTES = 65536


def _samples(entry, budget):
    """Sample aligned page edges, JSON property runs, or regularly spaced record windows."""
    head = entry.read(0, min(4096, entry.size))
    page = 0
    if head.startswith(b"SQLite format 3\0") and len(head) >= 18:
        page = int.from_bytes(head[16:18], "big")
        if page == 1:
            page = 65536
        if page < 512 or page > 65536 or page & (page - 1):
            page = 0
    objects = head.lstrip().startswith((b"{", b"["))
    width = min(4096, entry.size, page or budget)
    stride = page or 64
    last = (entry.size - width) // stride
    slices = min(last + 1, max(1, budget // width), 64)
    for i in range(slices):
        pos = i * last // max(1, slices - 1) * stride
        chunk = head[:width] if not pos else entry.read(pos, width)
        if page:
            # The cell pointer array and populated end of a b-tree page carry distinct patterns.
            yield chunk[: min(1024, width // 2)]
            yield (
                entry.read(pos + page - 1024, 1024)
                if page > width and pos + page <= entry.size
                else chunk[-min(1024, width // 2) :]
            )
        else:
            for start in range(0, width, 1024):
                at = chunk.find(b'":', start, start + 256) if objects else -1
                yield chunk[at + 2 if at >= 0 else start : start + 1024]


def train(entries, by_extension, skip, monitor):
    families = {}
    for e in entries:
        if e.kind == "F" and e.size >= 128:
            key = e.plan_group(by_extension)
            if key not in skip:
                families.setdefault(key, []).append(e)
    trained = {}
    for family, files in families.items():
        if len(files) < 2 or len(trained) >= MAX_COUNT:
            continue
        count = min(128, len(files))
        samples = []
        for i in range(count):
            monitor.tick("dictionary", files=i)
            e = files[i * (len(files) - 1) // (count - 1)]
            samples.extend(s for s in _samples(e, 2 * BLOCK // count) if len(s) >= 64)
        total = sum(map(len, samples))
        if len(samples) < 8 or total < 8192:
            continue
        try:
            blob = zstd.train_dict(samples, min(MAX_BYTES, max(1024, total // 32))).dict_content
        except zstd.ZstdError:
            continue
        trained[family] = (len(trained), blob)
    return trained


class Selection:
    """Delay only profitable candidates until they pay for a complete dictionary record."""

    def __init__(self, emit, write):
        self.emit = emit
        self.write = write
        self.stats = Counter()
        self.active = set()
        self.waiting = []
        self.buffered = self.gain = 0
        self.current = None

    def flush(self):
        for meta, regular, candidate in self.waiting:
            self.write(meta, candidate if self.current in self.active else regular)
        self.waiting.clear()
        self.buffered = self.gain = 0

    def add(self, meta, dictionary, regular, candidate):
        idx = dictionary[0] if dictionary else None
        if idx != self.current:
            self.flush()
            self.current = idx
        if candidate is None:
            self.write(meta, regular)
            return
        gain = len(regular[1]) - len(candidate[1])
        if idx in self.active:
            self.stats["dictionary_saved_bytes"] += gain
            self.write(meta, candidate)
            return
        blob = dictionary[1]
        self.waiting.append((meta, regular, candidate))
        self.gain += gain
        self.buffered += len(regular[1]) + len(candidate[1])
        cost = 1 + HEADER.size + len(blob)
        if self.gain > cost:
            self.emit(b"K" + HEADER.pack(idx, len(blob), hashlib.sha256(blob).digest()) + blob)
            self.active.add(idx)
            self.stats["dictionary_saved_bytes"] += self.gain - cost
            self.stats["dictionary_bytes"] += cost
            self.flush()
        elif self.buffered >= 8 * BLOCK or len(self.waiting) >= 1024:
            self.flush()
