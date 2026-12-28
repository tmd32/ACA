"""Single-thread control for compare_tables. Only for the four trusted, local fixtures.

Decode preloaded frames into checked buffers. ACA checks one SHA-256 per group
inside expand(). The external decoders produce the canonical TAR and check its
SHA-256 inside the timer too. Audit the actual file bytes again after timing.
"""

from __future__ import annotations

import gc
import hashlib
import lzma
import tarfile
import time

from aca import archive, rules, solid
from aca.core import require

from . import compare_optimized as previous
from . import public_bench as bench
from .compare_performance import path


def _independent(reader, source, logical, *, files=1, layout=None):
    info = reader.read_archive(source)
    require(
        info["verified"]
        and info["files"] == files
        and info["logical_bytes"] == logical
        and 0 < info["decoded_bytes"] <= logical
        and (layout is not None or info["decoded_bytes"] == logical)
        and not info["dictionary_count"]
        and not info["predicted_blocks"],
        "Expected independent groups covering the original files",
    )
    groups, ids, pages = [], [], []
    with source.open("rb") as f:

        def take(n):
            return solid._exact(f, n)

        require(
            take(8)
            in (
                solid.MAGIC11,
                solid.MAGIC12,
                solid.MAGIC13,
                solid.MAGIC14,
                solid.MAGIC15,
                solid.MAGIC16,
                solid.MAGIC17,
                solid.MAGIC18,
                solid.MAGIC19,
                solid.MAGIC20,
                solid.MAGIC21,
                solid.MAGIC22,
                getattr(solid, "MAGIC23", None),
                getattr(solid, "MAGIC24", None),
                getattr(solid, "MAGIC25", None),
                getattr(solid, "MAGIC26", None),
            ),
            "Wrong benchmark format",
        )
        while (tag := take(1)) != b"E":
            if tag == b"M":
                raw, n = solid.PAGE_HEAD.unpack(take(solid.PAGE_HEAD.size))
                pages.append((f.tell(), n, raw))
                require(0 < n <= solid.PAGE + 4096, "Bad benchmark page")
                take(n)
                continue
            require(tag == b"G", "Expected a group")
            idx, n, length, kind, digest = solid.GHEAD.unpack(take(solid.GHEAD.size))
            ids.append(idx)
            require(0 < length <= n <= solid.LONG_GROUP, "Invalid benchmark group")
            groups.append((kind, take(length), n, digest))
        require(take(32).hex() == info["stream_sha256"] and not f.read(1), "Changed benchmark")
        if layout is not None:
            layout(ids, reader.solid._records(f, pages, True, True))
    require(
        len(groups) == info["solid_groups"] and sum(r[2] for r in groups) == info["decoded_bytes"],
        "Unexpected group size or count",
    )

    def decode():
        return [reader.solid.expand(*args, wide=True) for args in groups]

    return decode


def _external(source, key, size, digest):
    frame = source.read_bytes()
    native_zstd = getattr(rules.kernels, "frame_decode", None)

    def decode():
        if key == "xz9e":
            decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=256 * bench.M)
            result = decoder.decompress(frame, max_length=size + 1)
            require(decoder.eof and not decoder.unused_data, "Incomplete XZ control")
        elif native_zstd:
            # Use the same contiguous decoder as native ACA frames.
            result = native_zstd(1, frame, size, False, b"")
        else:
            result = solid._inflate(frame, size, wide=True)
        require(result is not None and len(result) == size, "Wrong control size")
        require(hashlib.sha256(result).digest() == digest, "TAR checksum mismatch")
        return [result]

    return decode


def _prepare(folder, case, key, manifest, old):
    require(len(manifest) == 1, "One file required")
    name, (logical, digest) = next(iter(manifest.items()))
    source = path(folder, case, key)
    external = key in previous.EXTERNAL
    size = source.stat().st_size
    if external:
        tar = bench.tarpath(folder, case)
        with tarfile.open(tar, "r:") as f:
            members = f.getmembers()
            require(
                len(members) == 1
                and members[0].isfile()
                and members[0].name == case + "/" + name
                and members[0].size == logical,
                "Expected one regular TAR member",
            )
            offset = members[0].offset_data
        run = _external(source, key, tar.stat().st_size, bytes.fromhex(bench.sha(tar)))
    else:
        lib = old if key == "aca14" else archive
        run = _independent(lib, source, logical)

    def once(iteration):
        gc.collect()
        start = time.perf_counter()
        blocks = run()
        elapsed = time.perf_counter() - start
        if external:
            blocks = [memoryview(blocks[0])[offset : offset + logical]]
        actual = hashlib.sha256()
        for part in blocks:
            actual.update(part)
        require(sum(map(len, blocks)) == logical and actual.hexdigest() == digest, "Wrong payload")
        return dict(
            case=case,
            key=key,
            iteration=iteration,
            reader="xz"
            if key == "xz9e"
            else "zstd"
            if external
            else "aca14"
            if key == "aca14"
            else "aca15",
            bytes_in=logical,
            archive_bytes=size,
            workers=1,
            restore_s=elapsed,
            mib_s=logical / bench.M / elapsed,
            verified=True,
        )

    return once


def trials(folder, manifests, keys, rounds, old):
    require(1 <= rounds <= 25, "Invalid repeat count")
    jobs = {
        (c, k): _prepare(folder, c, k, manifest, old)
        for c, manifest in manifests.items()
        for k in keys
    }
    for i in range(1, rounds + 1):
        for pair in previous.schedule(i, tuple(manifests), keys):
            yield jobs[pair](i)
