"""Serial memory control for the independent groups in SQLite and JSON comparisons."""

import gc
import hashlib
import itertools
import tarfile
import time

from aca import archive
from aca.core import require

from . import public_bench as bench
from . import table_memory
from .compare_optimized import EXTERNAL
from .compare_performance import path


def _check_parts(blocks, manifest):
    """Validate one or two contiguous files even if the group order differs."""
    require(1 <= len(manifest) <= 2, "Invalid case size")
    raw = memoryview(b"".join(blocks))
    for order in itertools.permutations(manifest.values()):
        offset = 0
        for size, digest in order:
            if hashlib.sha256(raw[offset : offset + size]).hexdigest() != digest:
                break
            offset += size
        else:
            if offset == len(raw):
                return
    raise ValueError("Decoded bytes do not match the input files")


def _spans(names, group_numbers, records):
    """Read the logical file order without assuming the encoder's group order."""
    positions = {k: i for i, k in enumerate(group_numbers)}
    by_name = {}
    current = None
    for tag, item in records:
        if tag == b"D":
            current = None
        elif tag == b"F":
            name, size = item
            require(
                name in names and name not in by_name and names[name][0] == size, "Unexpected file"
            )
            current = by_name[name] = []
        else:
            require(tag == b"S" and current is not None, "Not an independent file extent")
            group, start, size = item
            require(group in positions and size > 0, "Unexpected group extent")
            current.append((positions[group], start, start + size))
    require(names.keys() == by_name.keys(), "Unexpected file set")
    return by_name


def _check_files(parts, names, locations):
    """Rehash the logical files after timing, also for archives with many members."""
    groups = [memoryview(block) for block in parts]
    for name, ranges in locations.items():
        digest = hashlib.sha256()
        total = 0
        for idx, start, end in ranges:
            require(0 <= start < end <= len(groups[idx]), "Bad file extent")
            digest.update(groups[idx][start:end])
            total += end - start
        size, code = names[name]
        require(
            total == size and digest.hexdigest() == code, "Decoded bytes do not match file digest"
        )


def prepare(folder, case, key, manifest, old, *, reader_choice=None, preload=None):
    source = path(folder, case, key)
    size = source.stat().st_size
    logical = sum(pair[0] for pair in manifest.values())
    external = key in EXTERNAL
    names = {case + "/" + name: pair for name, pair in manifest.items()}
    locations = {}

    def layout(numbers, records):
        locations.update(_spans(names, numbers, records))

    if external:
        reader = "xz" if key == "xz9e" else "zstd"
        tar = bench.tarpath(folder, case)
        expected = {case + "/" + k: v[0] for k, v in manifest.items()}
        with tarfile.open(tar, "r:") as f:
            members = f.getmembers()
            require(
                all(m.isfile() for m in members)
                and len(members) == len(expected)
                and {m.name: m.size for m in members} == expected,
                "Unexpected TAR members",
            )
            locations = {m.name: [(0, m.offset_data, m.offset_data + m.size)] for m in members}
        decode = table_memory._external(
            source, key, tar.stat().st_size, bytes.fromhex(bench.sha(tar))
        )
    else:
        if reader_choice is None:
            lib, reader = (old, "aca15") if key == "aca15" else (archive, "aca16")
        else:
            lib, reader = reader_choice(key, old)
        loader = preload or table_memory._independent
        decode = loader(lib, source, logical, files=len(manifest), layout=layout)

    def once(iteration):
        gc.collect()
        start = time.perf_counter()
        parts = decode()
        elapsed = time.perf_counter() - start
        _check_files(parts, names, locations)
        return dict(
            case=case,
            key=key,
            iteration=iteration,
            reader=reader,
            bytes_in=logical,
            decoded_bytes=sum(map(len, parts)),
            archive_bytes=size,
            workers=1,
            restore_s=elapsed,
            mib_s=logical / bench.M / elapsed,
            verified=True,
        )

    return once
