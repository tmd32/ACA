"""Streaming ACA writer, shared block index and standalone reader."""

from __future__ import annotations

import hashlib
import os
import struct
import time
from collections import Counter, OrderedDict, deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path

from . import solid
from .codecs import (
    ANCHORED,
    DELTA,
    FIELD_RULE,
    PROGRAM_CODECS,
    RAW,
    RULE_DELTA,
    STRUCTURE_RULE,
    decode,
    encode_block,
    make_parent,
)
from .core import (
    BLOCK,
    MAX_NAME,
    Inventory,
    Monitor,
    linked,
    outside,
    parts,
    require,
    source_roots,
    stamp,
    walk,
)
from .planner import check_plan
from .rules import uses_base
from .sharing import CROSS, CROSS_CODECS, MIN_BYTES, SHARED, Index, signature, unpack_structure
from .structures import is_structured, structure_name

MAGIC = b"ACA1\r\n\x1a\n"
MAGIC2 = b"ACA2\r\n\x1a\n"
MAGIC3 = b"ACA3\r\n\x1a\n"
MAGIC4 = b"ACA4\r\n\x1a\n"
MAGIC5 = b"ACA5\r\n\x1a\n"
VERSIONS = {
    MAGIC: DELTA,
    MAGIC2: RULE_DELTA,
    MAGIC3: FIELD_RULE,
    MAGIC4: STRUCTURE_RULE,
    MAGIC5: SHARED,
}
U32, U64 = struct.Struct("<I"), struct.Struct("<Q")
META = struct.Struct("<BIIQ32s")
REF = struct.Struct("<Q")
PARALLEL_THRESHOLD = 32 * BLOCK


def exact(stream, count):
    b = stream.read(count)
    require(len(b) == count, "Truncated archive")
    return b


def materialize(header, payload, anchor=None):
    codec, n, _, _, digest = header
    b = decode(codec, payload, n, anchor)
    require(hashlib.sha256(b).digest() == digest, "Block checksum mismatch")
    return b


def fetch(stream, offset, size, allow_delta=True, *, dictionary=False, packing=False):
    """Revisit a prior block. Delta parents must be independent literals."""
    resume = stream.tell()
    try:
        stream.seek(offset)
        require(exact(stream, 1) == b"B", "Invalid block pointer")
        header = META.unpack(exact(stream, META.size))
        codec, n, stored, parent, _ = header
        require(
            (size is None or n == size) and 0 < stored <= n <= BLOCK, "Invalid referenced length"
        )
        require(
            (codec in ANCHORED and allow_delta and 0 < parent < offset)
            or (codec not in ANCHORED and not parent),
            "Invalid delta pointer",
        )
        payload = exact(stream, stored)
        if dictionary:
            require(codec == STRUCTURE_RULE and not parent, "Bad structure dictionary")
            return unpack_structure(payload, n)
        anchor = (
            fetch(
                stream,
                parent,
                None if codec in CROSS_CODECS else n,
                False,
                dictionary=codec == SHARED,
            )
            if parent
            else None
        )
        data = materialize(header, payload, anchor)
        return make_parent(data, codec, payload) if packing else data
    finally:
        stream.seek(resume)


def build(stream, roots, policy, workers, monitor):
    inventory = Inventory()
    sha = hashlib.sha256()
    offsets, anchors = {}, {}
    pending = deque()
    stats = Counter()
    structures = Counter()
    groups = Counter()
    indexer = Index() if policy.get("cross_file", False) else None
    last_parent = (None, None)

    def emit(b):
        sha.update(b)
        stream.write(b)

    def drain():
        kind, value = pending.popleft()
        if kind == "entry":
            emit(value)
            return
        digest, size, key, base, future, group, owner, sketch, prior = value
        if digest in offsets:
            emit(b"R" + REF.pack(offsets[digest]))
            stats["shared_bytes"] += size
            stats["references"] += 1
            return
        codec, payload, saved, streams = future.result()
        start = stream.tell()
        offsets[digest] = start
        stats["attempts"] += bool(prior)
        if saved:
            base = prior
            stats["cross"] += 1
            stats["cross_xor"] += codec == DELTA
            stats["saved"] += saved
            groups[group] += saved
            if codec == SHARED:
                stats["structured"] += 1
                stats["streams"] += payload[payload[0] + 1]
                stats["stream_bytes"] += streams
        if codec in PROGRAM_CODECS:
            stats["rules"] += 1
            stats["program_bytes"] += 1 + payload[0]
            if codec in (STRUCTURE_RULE, SHARED):
                structures[structure_name(payload)] += 1
            if codec == SHARED:
                stats["program_bytes"] += 1 + 2 * payload[payload[0] + 1]
        if codec in ANCHORED:
            stats["deltas"] += codec not in CROSS_CODECS
        else:
            if indexer is not None and sketch is not None:
                indexer.add(start, group, owner, sketch)
            if key:
                anchors.setdefault(key, start)
            base = 0
        stats["raw_blocks" if codec == RAW else "coded_blocks"] += 1
        emit(b"B" + META.pack(codec, size, len(payload), base, digest))
        emit(payload)

    def queue(kind, value):
        pending.append((kind, value))
        if len(pending) >= (8 if indexer is not None else 2 * workers):
            drain()

    programs = policy.get("programs", {})
    has_fields = any(p["ops"][0]["op"] == "fields" for p in programs.values())
    has_structure = any(is_structured(p) for p in programs.values())
    emit(
        MAGIC5
        if indexer is not None
        else MAGIC4
        if has_structure
        else MAGIC3
        if has_fields
        else MAGIC2
        if programs
        else MAGIC
    )
    processed = 0
    with ThreadPoolExecutor(workers) as pool:
        for e in walk(roots, policy["skip_links"]):
            monitor.tick("pack", files=inventory.files, bytes=processed)
            inventory.add(e)
            if e.kind == "L":
                continue
            name = e.name.encode()
            field = e.kind.encode() + U32.pack(len(name)) + name
            if e.kind == "D":
                queue("entry", field)
                continue
            queue("entry", field + U64.pack(e.size))
            group = e.plan_group(policy.get("by_extension", False))
            recipe = policy["recipes"].get(group)
            require(recipe or not e.size, "Missing recipe. Refresh the plan.")
            program = programs.get(group)
            cross = recipe == "snapshot" or (program is not None and uses_base(program))
            share = indexer is not None and recipe != "store" and e.size >= MIN_BYTES
            owner = (inventory.files, e.name.rpartition("/")[0])
            if (cross and e.size >= BLOCK) or (share and not indexer.local(group, owner)):
                # The previous file must have published its anchors.
                while pending:
                    drain()
            seed = share and not indexer.local(group, owner)
            for index, b in e.chunks():
                monitor.tick("pack", files=inventory.files, bytes=processed)
                digest = hashlib.sha256(b).digest()
                size = len(b)
                key = (group, index) if cross and size == BLOCK else None
                base = anchors.get(key, 0)
                sketch = prior = None
                if digest in offsets:
                    future = None
                else:
                    anchor = fetch(stream, base, size, False) if base else None
                    parent = None
                    if share and size >= MIN_BYTES:
                        sketch = signature(b)
                        prior = indexer.find(group, owner, sketch)
                        if prior:
                            if prior != last_parent[0]:
                                last_parent = (
                                    prior,
                                    fetch(stream, prior, None, False, packing=True),
                                )
                            parent = last_parent[1]
                    future = pool.submit(encode_block, b, recipe, anchor, program, parent, seed)
                queue(
                    "block",
                    (digest, size, key, base, future, group, owner, sketch, prior),
                )
                processed += size
        while pending:
            drain()
    require(inventory.report() == policy["inventory"], "Inventory changed. Refresh the plan.")
    monitor.tick("finalize", files=inventory.files, bytes=processed)
    emit(b"E")
    stream.write(sha.digest())
    return dict(
        **inventory.report(),
        archive_bytes=stream.tell(),
        references=stats["references"],
        exact_shared_bytes=stats["shared_bytes"],
        delta_blocks=stats["deltas"],
        cross_trials=stats["attempts"],
        cross_blocks=stats["cross"],
        cross_xor=stats["cross_xor"],
        cross_saved_bytes=stats["saved"],
        cross_structures=stats["structured"],
        cross_streams=stats["streams"],
        cross_stream_bytes=stats["stream_bytes"],
        cross_groups=dict(groups),
        program_blocks=stats["rules"],
        structure_blocks=dict(structures),
        program_bytes=stats["program_bytes"],
        raw_blocks=stats["raw_blocks"],
        coded_blocks=stats["coded_blocks"],
        stream_sha256=sha.hexdigest(),
    )


def pack(sources, target, policy, *, workers=4, monitor=None, pack_memory_mib=None):
    started = time.monotonic()
    monitor = monitor or Monitor()
    check_plan(policy)
    require(type(workers) is int and 1 <= workers <= 16, "Choose 1 to 16 workers")
    if pack_memory_mib is None:
        pack_memory_mib = 2048 if policy.get("optimize") else 0
    require(
        type(pack_memory_mib) is int
        and 0 <= pack_memory_mib <= 1 << 20
        and (not pack_memory_mib or policy.get("solid")),
        "Pack memory is a 0 to 1048576 MiB solid-group target",
    )
    roots = source_roots(sources)
    target = Path(target)
    outside(target, roots)
    inv = Inventory()
    for e in walk(roots, policy["skip_links"]):
        monitor.tick("check_plan", files=inv.files)
        inv.add(e)
    require(inv.report() == policy["inventory"], "Stale plan. Re-run planning on the same inputs.")
    stream = target.open("x+b")
    try:
        with stream:
            if policy.get("solid"):
                report = solid.build(stream, roots, policy, workers, monitor, pack_memory_mib)
            else:
                report = build(stream, roots, policy, workers, monitor)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    return dict(report, seconds=round(time.monotonic() - started, 4))


class Reader:
    def __init__(self, stream, monitor, cache_bytes=0, pool=None):
        self.stream = stream
        self.monitor = monitor
        self.pool = pool
        # Per-open-file cache. Entries are admitted only after decoding and SHA-256.
        self.capacity = cache_bytes
        self.cache = OrderedDict()
        self.ordinary = OrderedDict()
        self.used = 0
        self.dictionary = (None, None)

    def remember(self, pos, data, *, program=False, replay=False):
        # Replaying a sequential scan must not evict its verified tail before
        # reaching it. Retain expensive inverse transforms ahead of plain data.
        if replay or len(data) > self.capacity:
            return data
        if self.capacity and pos not in self.cache:
            self.cache[pos] = data
            if not program:
                self.ordinary[pos] = None
            self.used += len(data)
            while self.used > self.capacity or len(self.cache) > 2048:
                victim = next(iter(self.ordinary or self.cache))
                self.ordinary.pop(victim, None)
                self.used -= len(self.cache.pop(victim))
        return data

    def prior(self, pos, n, allow_delta=True):
        if pos in self.cache:
            self.cache.move_to_end(pos)
            if pos in self.ordinary:
                self.ordinary.move_to_end(pos)
            return self.cache[pos]
        return self.remember(pos, fetch(self.stream, pos, n, allow_delta))

    def parent(self, base, size, codec):
        if not base:
            return None
        if codec == SHARED:
            if base != self.dictionary[0]:
                self.dictionary = (base, fetch(self.stream, base, None, False, dictionary=True))
            return self.dictionary[1]
        return self.prior(base, None if codec == CROSS else size, False)

    def finish_block(self, pending, out):
        pos, future, program = pending.popleft()
        data = self.remember(pos, future.result(), program=program, replay=out is not None)
        if out:
            out.write(data)

    def process(
        self, *, listing=False, offset=0, limit=30, destination=None, member=None, max_bytes=None
    ):
        stream = self.stream
        stream.seek(0)
        sha = hashlib.sha256()
        known = {}
        names = {}
        seen = set()
        matches = []
        entries = selected = files = written = total = 0
        phase = "list" if listing else "restore" if destination else "verify"

        def read(n):
            b = exact(stream, n)
            if not listing:
                sha.update(b)
            return b

        magic = read(len(MAGIC))
        require(magic in VERSIONS, "Unrecognized ACA format")
        max_codec = VERSIONS[magic]
        while True:
            self.monitor.tick(phase, entries=entries, bytes=total)
            tag = read(1)
            if tag == b"E":
                break
            require(tag in (b"D", b"F"), "Invalid entry")
            count = U32.unpack(read(4))[0]
            require(0 < count <= MAX_NAME, "Bad name length")
            name = read(count).decode("utf-8")
            path_parts = parts(name)
            parent = name.rpartition("/")[0]
            folded = name.casefold()
            require(
                folded not in seen and (not parent or parent in names),
                "Duplicate entry or missing parent",
            )
            seen.add(folded)
            is_dir = tag == b"D"
            if is_dir:
                names[name] = True
            n = 0 if is_dir else U64.unpack(read(8))[0]
            if listing and offset <= entries < offset + limit:
                matches.append(dict(name=name, bytes=n, directory=is_dir))
            entries += 1
            files += not is_dir
            choose = member is None or name == member or name.startswith(member + "/")
            if choose:
                selected += 1
                written += n
                require(max_bytes is None or written <= max_bytes, "Restore exceeds byte limit")
            out = None
            if destination and choose:
                path = destination.joinpath(*path_parts)
                if is_dir:
                    path.mkdir(parents=True, exist_ok=False)
                else:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    out = path.open("xb")
            try:
                left = n
                file_start = stream.tell()
                parallel = n > PARALLEL_THRESHOLD and self.pool is not None
                pending = deque()
                while left:
                    self.monitor.tick(phase, entries=entries, bytes=total)
                    expected = min(left, BLOCK)
                    pos = stream.tell()
                    kind = read(1)
                    if kind == b"B":
                        header = META.unpack(read(META.size))
                        codec, size, length, base, _ = header
                        require(
                            size == expected and 0 < length <= size and codec <= max_codec,
                            "Invalid block header",
                        )
                        if codec in CROSS_CODECS:
                            require(
                                base < file_start
                                and base in known
                                and known[base][1] not in ANCHORED
                                and known[base][0] >= MIN_BYTES
                                and size >= MIN_BYTES
                                and (codec != SHARED or known[base][1] == STRUCTURE_RULE),
                                "Invalid cross-file anchor",
                            )
                        else:
                            require(
                                (
                                    codec in ANCHORED
                                    and base in known
                                    and known[base][0] == size
                                    and known[base][1] not in ANCHORED
                                )
                                or (codec not in ANCHORED and base == 0),
                                "Invalid delta anchor",
                            )
                        if listing:
                            stream.seek(length, os.SEEK_CUR)
                        else:
                            payload = read(length)
                            if destination is None or out:
                                if parallel and not base and pos not in self.cache:
                                    # Workers never touch the stream or the ordered output.
                                    future = self.pool.submit(materialize, header, payload)
                                    pending.append((pos, future, codec in PROGRAM_CODECS))
                                    known[pos] = (size, codec)
                                    if len(pending) >= 8:
                                        self.finish_block(pending, out)
                                    total += expected
                                    left -= expected
                                    continue
                                if pos in self.cache:
                                    data = self.cache[pos]
                                else:
                                    anchor = self.parent(base, size, codec)
                                    data = self.remember(
                                        pos,
                                        materialize(header, payload, anchor),
                                        program=codec in PROGRAM_CODECS,
                                        replay=out is not None,
                                    )
                        known[pos] = (size, codec)
                    elif kind == b"R":
                        ref = REF.unpack(read(REF.size))[0]
                        require(ref in known and known[ref][0] == expected, "Invalid reference")
                        if out:
                            data = self.prior(ref, expected)
                    else:
                        raise ValueError("Unknown block type")
                    while pending:
                        self.finish_block(pending, out)
                    if out:
                        out.write(data)
                    total += expected
                    left -= expected
                while pending:
                    self.finish_block(pending, out)
            finally:
                if out:
                    out.close()
        footer = exact(stream, 32)
        require(not stream.read(1), "Trailing bytes")
        require(member is None or selected, "No such archive member")
        report = dict(
            entries=entries, files=files, logical_bytes=total, archive_bytes=stream.tell()
        )
        if listing:
            return dict(
                report,
                verified=False,
                members=matches,
                offset=offset,
                next_offset=offset + limit if offset + limit < entries else None,
            )
        require(sha.digest() == footer, "Archive checksum mismatch")
        return dict(
            report,
            verified=True,
            stream_sha256=sha.hexdigest(),
            selected_entries=selected,
            selected_bytes=written,
        )


def read_archive(
    archive,
    *,
    mode="verify",
    destination=None,
    member=None,
    receipt=None,
    offset=0,
    limit=30,
    max_bytes=None,
    memory_mib=512,
    decoder="auto",
    group_workers=4,
    monitor=None,
):
    started = time.monotonic()
    require(mode in ("list", "verify", "restore"), "Unknown archive operation")
    require(decoder in ("auto", "stream", "native"), "Unknown frame decoder")
    require(0 <= offset and 1 <= limit <= 200, "Invalid page")
    require(max_bytes is None or max_bytes >= 0, "Invalid size limit")
    require(type(memory_mib) is int and 0 <= memory_mib <= 65536, "Invalid memory target")
    require(type(group_workers) is int and 1 <= group_workers <= 8, "Choose 1 to 8 group workers")
    require(not member or mode == "restore", "Member selection requires restore")
    if receipt is not None:
        require(mode == "restore" and member is not None, "A receipt requires a member restore")
        solid.validate_receipt(receipt)
    if member is not None:
        require(type(member) is str, "Expected a member name")
        parts(member)
    archive = Path(archive)
    require(archive.is_file() and not linked(archive.lstat()), "Expected regular archive file")
    with archive.open("rb") as stream, ExitStack() as stack:
        before = stamp(os.fstat(stream.fileno()))
        if stream.read(8) in solid.VERSION:
            pool = stack.enter_context(ThreadPoolExecutor(max_workers=group_workers))
            result = solid.read(
                stream,
                mode,
                monitor or Monitor(),
                pool,
                member,
                offset,
                limit,
                max_bytes,
                destination,
                before,
                memory_mib,
                decoder,
                group_workers,
                receipt=receipt,
            )
            require(stamp(os.fstat(stream.fileno())) == before, "Archive changed")
            return dict(result, seconds=round(time.monotonic() - started, 4))
        require(receipt is None, "A member receipt requires a solid archive")
        require(decoder != "native", "Native frame decoder requires ACA7 or later")
        pool = stack.enter_context(ThreadPoolExecutor(max_workers=4))
        reader = Reader(stream, monitor or Monitor(), 32 * BLOCK if mode == "restore" else 0, pool)
        if mode == "list":
            result = reader.process(listing=True, offset=offset, limit=limit)
        else:
            # Verify every unique block and the entire stream before creating any output.
            result = reader.process(member=member, max_bytes=max_bytes)
            if mode == "restore":
                require(destination is not None, "Specify a new destination")
                dest = Path(destination)
                require(not os.path.lexists(dest), "Restore destination already exists")
                require(stamp(os.fstat(stream.fileno())) == before, "Archive changed")
                dest.mkdir()
                reader.process(destination=dest, member=member, max_bytes=max_bytes)
        require(stamp(os.fstat(stream.fileno())) == before, "Archive changed")
    return dict(result, seconds=round(time.monotonic() - started, 4))
