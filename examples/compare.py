"""Reproducible synthetic archive comparison. Run after installing ACA."""

import hashlib
import json
import platform
import random
import time
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

from aca.archive import pack, read_archive
from aca.core import MIB
from aca.planner import plan


def tree(folder):
    return {
        p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in folder.rglob("*")
        if p.is_file()
    }


def fixtures(root):
    rng = random.Random(2027)
    page = rng.randbytes(4 * MIB)
    for i in range(4):
        folder = root / "snapshots" / f"v{i}"
        folder.mkdir(parents=True)
        image = bytearray(page)
        image[3200:7296] = rng.randbytes(4096)
        (folder / "sample.db").write_bytes(image)
        (folder / "samples.f32").write_bytes(bytes(range(256)) * 4096)
        (folder / "events.jsonl").write_bytes(b'{"event":"ok"}\n' * 16384)
        folder = root / "independent" / f"v{i}"
        folder.mkdir(parents=True)
        (folder / "noise.bin").write_bytes(rng.randbytes(4 * MIB))


def measure(root, folder, method):
    src = root / folder
    before = tree(src)
    result = {"dataset": folder, "method": method}
    size = sum(p.stat().st_size for p in src.rglob("*") if p.is_file())
    archive = root / f"{folder}-{method}.dat"
    dest = root / f"{folder}-{method}"
    start = time.perf_counter()
    if method == "aca":
        policy = plan([src], sample_mib=32, goal="smallest")
        result["recipes"] = policy["recipes"]
        result["planning_s"] = round(time.perf_counter() - start, 3)
        pack([src], archive, policy)
    else:
        codec = zipfile.ZIP_DEFLATED if method == "deflate" else zipfile.ZIP_ZSTANDARD
        with zipfile.ZipFile(archive, "x", compression=codec, compresslevel=6) as z:
            for p in sorted(src.rglob("*")):
                if p.is_file():
                    z.write(p, p.relative_to(root))
    result["create_s"] = round(time.perf_counter() - start, 3)
    start = time.perf_counter()
    if method == "aca":
        read_archive(archive, mode="restore", destination=dest)
    else:
        with zipfile.ZipFile(archive) as z:
            z.extractall(dest)
    result["restore_s"] = round(time.perf_counter() - start, 3)
    if tree(dest / folder) != before:
        raise RuntimeError("Restored tree differs from fixture")
    result.update(source_bytes=size, archive_bytes=archive.stat().st_size, compared=True)
    return result


if __name__ == "__main__":
    with TemporaryDirectory(prefix="aca-comparison-") as d:
        root = Path(d)
        fixtures(root)
        print(
            json.dumps(
                {
                    "python": platform.python_version(),
                    "os": platform.system(),
                    "synthetic": True,
                    "results": [
                        measure(root, folder, m)
                        for folder in ("snapshots", "independent")
                        for m in ("deflate", "zstd", "aca")
                    ],
                },
                indent=2,
            )
        )
