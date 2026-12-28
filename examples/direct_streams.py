"""Single-file reference streams without TAR, filenames or archive metadata.

Only for the benchmark's size- and digest-pinned local fixtures. The output name
and SHA-256 come from the fixture manifest. They are free side information for
these controls. ACA must pay for all of its archive headers and checks.
"""

import gc
import hashlib
import lzma
import tempfile
import time
from compression import zstd
from pathlib import Path

from aca.core import require

from . import public_bench as bench
from . import table_memory
from .compare_performance import path

DIRECT = ("raw6", "raw22", "raw9e")
BASE = dict(zip(DIRECT, ("zstd6", "zstd22", "xz9e"), strict=True))


def single(manifest):
    require(len(manifest) == 1, "Expected a single file")
    name, (n, digest) = next(iter(manifest.items()))
    require(
        # Include the complete XGC fields. Keep a margin below the 128 MiB frame limit.
        0 < n <= 96 * bench.M
        and name.isascii()
        and name.isprintable()
        and name not in ("", ".", "..")
        and not any(c in name for c in "/\\:"),
        "Invalid direct input",
    )
    return name, n, bytes.fromhex(digest)


def pack(folder, case, key, manifest, *, inputs=None):
    name, n, expected = single(manifest)
    out = path(folder, case, key)
    start = time.perf_counter()
    raw = ((folder if inputs is None else inputs) / case / name).read_bytes()
    method = BASE[key]
    if method == "xz9e":
        data = lzma.compress(raw, preset=9 | lzma.PRESET_EXTREME)
    else:
        p = zstd.CompressionParameter
        data = zstd.compress(
            raw, options={p.compression_level: int(method[4:]), p.checksum_flag: 1}
        )
    with out.open("xb") as stream:
        stream.write(data)
    elapsed = time.perf_counter() - start
    require(len(raw) == n and hashlib.sha256(raw).digest() == expected, "Changed direct input")
    require(table_memory._external(out, method, n, expected)() == [raw], "Direct round trip failed")
    return dict(
        case=case, key=key, archive_bytes=len(data), archive_sha256=bench.sha(out), pack_s=elapsed
    )


def job(folder, case, key, manifest, *, memory):
    name, n, expected = single(manifest)
    file = path(folder, case, key)
    method = BASE[key]
    size = file.stat().st_size
    if memory:
        decode = table_memory._external(file, method, n, expected)

    def once(iteration):
        gc.collect()
        if memory:
            start = time.perf_counter()
            (data,) = decode()
            elapsed = time.perf_counter() - start
            require(
                len(data) == n and hashlib.sha256(data).digest() == expected, "Invalid direct bytes"
            )
        else:
            with tempfile.TemporaryDirectory(dir=folder, prefix="bare-") as td:
                dest = Path(td) / "out" / case
                start = time.perf_counter()
                (data,) = table_memory._external(file, method, n, expected)()
                dest.mkdir(parents=True)
                with (dest / name).open("xb") as stream:
                    stream.write(data)
                elapsed = time.perf_counter() - start
                bench.validate(dest, manifest)
        return dict(
            case=case,
            key=key,
            iteration=iteration,
            reader=method,
            bytes_in=n,
            decoded_bytes=n,
            archive_bytes=size,
            workers=1,
            restore_s=elapsed,
            mib_s=n / bench.M / elapsed,
            verified=True,
        )

    return once
