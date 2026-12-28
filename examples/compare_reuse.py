"""Compare reuse on a prepared sample. All files in the sample directory are read."""

import argparse
import hashlib
import io
import json
import lzma
import random
import statistics
import tarfile
import time
import zipfile
from compression import zstd
from pathlib import Path
from tempfile import TemporaryDirectory

from aca.archive import pack, read_archive
from aca.core import MIB, Inventory, require, source_roots, walk
from aca.planner import plan


def manifest(root):
    result = {}
    for entry in walk(source_roots([root]), False):
        if entry.kind == "F":
            digest = hashlib.sha256()
            for _, chunk in entry.chunks():
                digest.update(chunk)
            result[entry.name] = digest.digest()
    return result


def run(src, policy, method, folder):
    archive = folder / "test.dat"
    dest = folder / "output"
    start = time.perf_counter()
    extra = {}
    if method.startswith("aca"):
        opts = dict(
            policy,
            cross_file=method == "aca-share",
            solid=method.startswith("aca-solid"),
            long_range=method.startswith("aca-solid-long"),
            deep=method.endswith("-deep"),
        )
        result = pack([src], archive, opts)
        extra = {
            k: v
            for k, v in result.items()
            if k.startswith(("cross_", "solid_", "chunk_"))
            or k in ("exact_shared_bytes", "unique_bytes")
        }
        split = time.perf_counter()
        report = read_archive(archive, mode="restore", destination=dest)
        require(report["verified"], "Unverified output")
        if opts["solid"]:
            require(report["decoded_groups"] == result["solid_groups"], "Repeated group decode")
            extra["decoded_groups"] = report["decoded_groups"]
            extra["decoded_bytes"] = report["decoded_bytes"]
    elif method == "zip-6":
        with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for e in walk([src], False):
                if e.kind == "F":
                    z.write(e.path, e.name)
        split = time.perf_counter()
        with zipfile.ZipFile(archive) as z:
            z.extractall(dest)
    else:
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as t:
            t.add(src, arcname=src.name)
        raw = buf.getvalue()
        if method.startswith("tar-xz-"):
            packed = lzma.compress(
                raw, preset=6 if method == "tar-xz-6" else 9 | lzma.PRESET_EXTREME
            )
            decode = lzma.decompress
        else:
            c = zstd.CompressionParameter
            packed = zstd.compress(
                raw, options={c.compression_level: int(method.split("-")[-1]), c.checksum_flag: 1}
            )
            decode = zstd.decompress
        archive.write_bytes(packed)
        split = time.perf_counter()
        body = decode(archive.read_bytes())
        with tarfile.open(fileobj=io.BytesIO(body), mode="r:") as t:
            t.extractall(dest, filter="data")
    end = time.perf_counter()
    return dict(
        archive_bytes=archive.stat().st_size, pack_s=split - start, restore_s=end - split, **extra
    )


def compare(
    sample, design=None, *, rounds=3, deep=False, rules=None, solid=False, long_range=False
):
    require(1 <= rounds <= 20, "Choose 1 to 20 rounds")
    solid = solid or long_range
    src = source_roots([sample])[0]
    require(bool(src.name), "Use a named sample directory")
    started = time.perf_counter()
    p = plan(
        [design or src],
        by_extension=True,
        goal="smallest",
        deep=deep,
        infer_structures=True,
        rules=rules,
        cross_file=not solid,
        solid=solid,
    )
    planning = time.perf_counter() - started
    # Keep the chosen rules fixed while binding the plan to the evaluation files.
    inv = Inventory()
    for e in walk([src], False):
        inv.add(e)
    p["inventory"] = inv.report()
    require(inv.files > 0 and inv.logical_bytes > 0, "Empty sample")
    before = manifest(src)
    methods = ["aca", "aca-share", "zip-6", "tar-zstd-12", "tar-zstd-19", "tar-xz-6"]
    if solid:
        methods.append("aca-solid")
        if deep:
            methods.extend(["aca-solid-deep", "tar-zstd-22", "tar-xz-9e"])
    if long_range:
        methods.append("aca-solid-long")
        if deep:
            methods.append("aca-solid-long-deep")
    data = {name: [] for name in methods}
    for i in range(rounds):
        order = methods[:]
        random.Random(810 + i).shuffle(order)
        for method in order:
            with TemporaryDirectory(prefix="aca-reuse-") as name:
                temp = Path(name)
                require(
                    not temp.resolve().is_relative_to(src), "Use a separate temporary directory"
                )
                row = run(src, p, method, temp)
                require(manifest(temp / "output" / src.name) == before, "Restore mismatch")
                data[method].append(row)
    require(manifest(src) == before, "Sample changed")
    for rows in data.values():
        require(len({r["archive_bytes"] for r in rows}) == 1, "Inconsistent output size")
    return dict(
        source_bytes=inv.logical_bytes,
        design_plan_s=planning,
        recipes=p["recipes"],
        programs=p["programs"],
        compared=True,
        medians={
            m: dict(
                archive_bytes=r[0]["archive_bytes"],
                pack_s=statistics.median(i["pack_s"] for i in r),
                restore_mib_s=inv.logical_bytes
                / MIB
                / statistics.median(i["restore_s"] for i in r),
            )
            for m, r in data.items()
        },
        runs=data,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "sample", type=Path, help="Small, stable evaluation folder. TAR is buffered in memory."
    )
    parser.add_argument(
        "--design", type=Path, help="Separate folder with the same file types for rule selection"
    )
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--rules", type=Path)
    parser.add_argument("--deep", action="store_true")
    parser.add_argument(
        "--long-range", action="store_true", help="Add ACA7 and ACA6 on the same sample."
    )
    parser.add_argument(
        "--solid",
        action="store_true",
        help="Include ACA6. With --deep also test LZMA2 and high-level TAR controls.",
    )
    args = vars(parser.parse_args())
    if args["rules"]:
        args["rules"] = json.loads(args["rules"].read_text(encoding="utf-8-sig"))
    print(json.dumps(compare(**args), indent=2))
