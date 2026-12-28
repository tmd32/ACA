"""Memory control for complete public TARs larger than an ACA group.

The standalone Zstd decoder uses the same pinned library as ACA. It never
appears on the archive reader's path. Only use these helpers on the
hash-verified benchmark fixtures.
"""

import gc
import hashlib
import tarfile
import time

from aca.core import require

from . import index_memory, public_bench
from .compare_performance import path


def zstd_job(folder, case, key, manifest, decode):
    """Preload one archive and audit its logical files after every timed decode."""
    require(key in ("zstd6", "zstd22"), "Expected a standalone Zstd archive")
    tar = public_bench.tarpath(folder, case)
    names = {case + "/" + name: item for name, item in manifest.items()}
    expected = {name: n for name, (n, _) in names.items()}
    with tarfile.open(tar, "r:") as stream:
        members = stream.getmembers()
        require(
            all(m.isfile() for m in members)
            and len(members) == len(names)
            and {m.name: m.size for m in members} == expected,
            "Unexpected TAR members",
        )
        locations = {m.name: [(0, m.offset_data, m.offset_data + m.size)] for m in members}
    n = tar.stat().st_size
    digest = bytes.fromhex(public_bench.sha(tar))
    payload = path(folder, case, key).read_bytes()
    logical = sum(expected.values())

    def once(iteration):
        gc.collect()
        start = time.perf_counter()
        data = decode(payload, n)
        require(
            len(data) == n and hashlib.sha256(data).digest() == digest,
            "Wrong TAR size or digest",
        )
        elapsed = time.perf_counter() - start
        index_memory._check_files([data], names, locations)
        return dict(
            case=case,
            key=key,
            iteration=iteration,
            reader="zstd",
            bytes_in=logical,
            decoded_bytes=n,
            archive_bytes=len(payload),
            workers=1,
            restore_s=elapsed,
            mib_s=logical / public_bench.M / elapsed,
            verified=True,
        )

    return once


def prepare(folder, case, key, manifest, old, *, study, large):
    if large and key in ("zstd6", "zstd22"):
        import aca_bench_zstd

        return zstd_job(folder, case, key, manifest, aca_bench_zstd.decode)
    return index_memory.prepare(folder, case, key, manifest, old, reader_choice=study.reader)
