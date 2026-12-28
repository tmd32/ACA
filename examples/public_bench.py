"""Repeat the 0.8 comparison using local public downloads. Run from the checkout as a module."""

import argparse
import ctypes
import functools
import gc
import hashlib
import importlib
import importlib.util
import json
import lzma
import mmap
import multiprocessing
import random
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from compression import zstd
from pathlib import Path, PurePosixPath

from aca import __version__
from aca.archive import pack, read_archive
from aca.core import parts
from aca.planner import plan

SOURCES = {
    "enwik9": {"enwik9.zip": "99cdb5ac84392252d3f0912ccedd195bc95bd80cbef3b0cdf2eee4ad9a3b7a51"},
    "silesia": {"silesia.zip": "0626e25f45c0ffb5dc801f13b7c82a3b75743ba07e3a71835a41e3d9f63c77af"},
    "sqlite": {
        "Chinook.sqlite": "7651ba378ac2fcd0dfc3c66fb101f7a7eed3ba39a612ec642b96e20702061f15",
        "northwind.sqlite": "2f4f5c68dfcd33ba27373eae48c7a4869800c68095ee0f9f0da494f83382a877",
    },
    "cpython": {
        "cpython.tar.xz": "d984bcc57cd67caab26f7def42e523b1c015bbc5dc07836cf4f0b63fa159eb56"
    },
    "cldr": {"cldr.tgz": "aa4ec9fe41f43452bc2eaeb28e81535a6a6e3f803f5774f5d41398c644c66873"},
}
M = 1 << 20
base = ("zstd22", "long19", "zstd19", "zstd6", "xz9e", "xz6", "zip", "zipzstd")


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def tarpath(d, case):
    return d / (case + ".tar")


def newtar(d, f, p):
    ti = tarfile.TarInfo(p.relative_to(d).as_posix())
    ti.size = p.stat().st_size
    ti.mode = 0o644
    ti.mtime = 1000000000
    with p.open("rb") as b:
        f.addfile(ti, b)


def prepare(downloads, d, case):
    root = d / case
    for file, expected in SOURCES[case].items():
        if sha(downloads / file) != expected:
            raise ValueError("Wrong SHA-256 for " + file)
    root.mkdir()
    seen = set()
    contains = {}

    def put(name, f, size):
        name = "/".join(parts(name))
        assert name.casefold() not in seen and len(seen) < 20000
        target = root / name
        assert target.resolve().is_relative_to(root.resolve()) and 0 <= size <= 10**9
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as out:
            shutil.copyfileobj(f, out, M)
        assert target.stat().st_size == size
        seen.add(name.casefold())
        contains[name] = [size, sha(target)]

    if case in ("enwik9", "silesia"):
        z = downloads / (case + ".zip")

        with zipfile.ZipFile(z) as f:
            rows = f.infolist()
            assert sum(x.file_size for x in rows) == (
                1000000000 if case == "enwik9" else 211938580
            ) and len(rows) == (1 if case == "enwik9" else 12)
            for m in rows:
                assert not m.is_dir() and "/" not in m.filename
                with f.open(m) as x:
                    put(m.filename, x, m.file_size)
    elif case == "sqlite":
        for name in ("Chinook.sqlite", "northwind.sqlite"):
            path = downloads / name

            with path.open("rb") as f:
                assert f.read(16) == b"SQLite format 3\0"
                f.seek(0)
                put(name, f, path.stat().st_size)
    else:
        path = downloads / ("cldr.tgz" if case == "cldr" else "cpython.tar.xz")

        with tarfile.open(path, mode="r|*") as f:
            for m in f:
                if not m.isfile():
                    continue
                p = PurePosixPath(m.name)
                if len(p.parts) < 2:
                    continue
                rel = PurePosixPath(*p.parts[1:])
                if case == "cldr":
                    if rel.parts[0] != "main" or rel.suffix != ".json":
                        continue
                elif rel.parts[0] not in (
                    "Objects",
                    "Python",
                    "Include",
                    "Modules",
                    "Parser",
                ) or rel.suffix not in (".h", ".c"):
                    continue
                with f.extractfile(m) as x:
                    put(rel.as_posix(), x, m.size)
    assert contains
    with tarfile.open(tarpath(d, case), "x", format=tarfile.PAX_FORMAT) as f:
        for rel in sorted(contains):
            newtar(d, f, root / rel)
    return contains


def packbase(d, case, key, manifest, target):
    if key.startswith("zip"):
        codec = zipfile.ZIP_ZSTANDARD if key == "zipzstd" else zipfile.ZIP_DEFLATED
        with zipfile.ZipFile(target, "x", compression=codec, compresslevel=6) as f:
            for path in sorted(manifest):
                src = d / case / path
                f.write(src, src.relative_to(d))
    else:
        with (
            tarpath(d, case).open("rb") as f,
            mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data,
        ):
            if key.startswith("xz"):
                payload = lzma.compress(data, preset=6 if key == "xz6" else 9 | lzma.PRESET_EXTREME)
            else:
                c = zstd.CompressionParameter
                opts = {c.compression_level: int(key[4:]), c.checksum_flag: 1}
                if key == "long19":
                    opts.update({c.window_log: 26, c.enable_long_distance_matching: 1})
                payload = zstd.compress(data, options=opts)
            with target.open("xb") as out:
                out.write(payload)


def advise(case, f):
    g = f["group"]
    n = f["generation"]

    def prog(op, **args):
        return dict(level=12, ops=[dict(op=op, **args)])

    if n == 1:
        if case == "cldr":
            return [
                prog("json", values="strings", min_count=2, columns=128),
                prog("json", values="varying", min_count=2, columns=64),
            ]
        if case == "sqlite":
            return [
                prog("sqlite", page_size=4096),
                prog("predict", taps=[[128, 1]]),
                prog("predict", taps=[[4096, 1]]),
            ]
        if case == "silesia":
            return [
                prog("regions", widths=[2, 4, 8, 16, 32], kib=32),
                prog("fields", fields=[dict(width=2, mode="split")]),
            ]
        dist = 47 if case == "enwik9" else (26 if g == "ext.h" else 36)
        return [prog("predict", taps=[[dist, 1]]), prog("regions", widths=[1, 2, 4], kib=32)]
    if n == 2 and f["previous"] and f["previous"][0]["best_bytes"] >= f["raw_bytes"]:
        if case == "cldr":
            return [prog("json", values="varying", columns=8, min_count=6)]
        if case == "sqlite":
            return [prog("regions", kib=16, widths=[2, 4, 8, 16], delta=False)]
        return [prog("regions", kib=128, widths=[2, 4, 16], delta=False)]
    return []


def validate(root, m):
    files = {}
    dirs = set()
    for p in root.rglob("*"):
        rel = p.relative_to(root).as_posix()
        assert not p.is_symlink() and not p.is_junction()
        if p.is_dir():
            dirs.add(rel)
        elif p.is_file():
            files[rel] = [p.stat().st_size, sha(p)]
        else:
            raise RuntimeError("nonregular output")
    assert files == m, ("file mismatch", len(files))
    assert dirs == {
        q.as_posix() for n in files for q in PurePosixPath(n).parents if q.as_posix() != "."
    }, "dir mismatch"


def peak():
    from ctypes import wintypes as wt

    class Counters(ctypes.Structure):
        _fields_ = [
            ("cb", wt.DWORD),
            ("faults", wt.DWORD),
            ("peak", ctypes.c_size_t),
            ("working", ctypes.c_size_t),
        ] + [("q" + str(i), ctypes.c_size_t) for i in range(6)]

    h = ctypes.windll.kernel32.GetCurrentProcess
    h.restype = wt.HANDLE
    data = Counters()
    data.cb = ctypes.sizeof(data)
    fn = ctypes.windll.psapi.GetProcessMemoryInfo
    fn.argtypes = [wt.HANDLE, ctypes.POINTER(Counters), wt.DWORD]
    assert fn(h(), ctypes.byref(data), data.cb)
    return data.peak


def load_reference(root):
    """Only execute an explicitly supplied, trusted 0.7 installation."""
    if root is None:
        return None
    name = "aca_public_reference"
    spec = importlib.util.spec_from_file_location(name, root / "aca" / "__init__.py")
    if not spec or not spec.loader:
        raise RuntimeError("Expected an ACA source tree")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    if module.__version__ != "0.7.0":
        raise RuntimeError("Reference must be version 0.7.0")
    return importlib.import_module(name + ".archive")


def pack_key(key):
    return {"aca8_one": "aca8", "aca8_full": "aca8", "aca7_new": "aca7"}.get(key, key)


def compare_keys(case, methods, controls, reference):
    keys = list(dict.fromkeys(methods))
    if reference:
        keys += ["aca7", "aca7_new"]
    if controls:
        if case in ("cldr", "cpython"):
            keys += ["file_plain", "file_dict"]
        if case in ("sqlite", "cldr"):
            keys += ["no_evolve"]
        if case in ("enwik9", "silesia") and "aca8" in keys:
            keys += ["aca8_one", "aca8_full"]
    return list(dict.fromkeys(keys))


def compress(d, case, keys, reference):
    src = [d / case]
    p = plan(
        src,
        by_extension=True,
        shared_dict=True,
        evolve=3,
        sample_mib=3,
        goal="smallest",
        propose=functools.partial(advise, case),
    )
    for key in keys:
        cfg = dict(
            p,
            deep=key == "deep8",
            file_frames=key.startswith("file"),
            shared_dict=key != "file_plain",
        )
        if key == "no_evolve":
            cfg.update(evolve=0, programs={}, recipes={g: "zstd-12" for g in cfg["recipes"]})
        if key == "aca7":
            cfg = dict(
                format="aca-plan-1",
                inventory=p["inventory"],
                by_extension=True,
                recipes={g: "zstd-19" for g in p["recipes"]},
                skip_links=False,
                long_range=True,
                solid=True,
                cdc=True,
                deep=False,
                targets_met=True,
                programs={},
            )
        encoder = reference.pack if key == "aca7" else pack
        result = encoder(src, d / (case + "-" + key + ".dat"), cfg)
        fields = (
            "archive_bytes",
            "solid_methods",
            "dictionary_saved_bytes",
            "dictionary_bytes",
            "program_blocks",
        )
        print(
            json.dumps(
                dict(case=case, key=key, packing={k: result[k] for k in fields if k in result})
            ),
            flush=True,
        )


def restore(d, tar, case, key, it, manifest, reference):
    a = d / (case + "-" + pack_key(key) + ".dat")
    decoder = reference.read_archive if key == "aca7" else read_archive
    options = (
        {} if key == "aca7" else dict(memory_mib={"aca8_one": 1, "aca8_full": 0}.get(key, 512))
    )
    with tempfile.TemporaryDirectory(dir=d) as workdir:
        dest = Path(workdir) / "out"
        gc.collect()
        t = time.perf_counter()
        if key not in base:
            result = decoder(a, mode="restore", destination=dest, **options)
            assert result["verified"] and result["decoded_groups"] == result["solid_groups"]
        elif key == "zipzstd":
            dest.mkdir()
            with zipfile.ZipFile(a) as z:
                z.extractall(dest)
        else:
            dest.mkdir()
            subprocess.run([tar, "-xf", a, "-C", dest], check=True)
        wall = time.perf_counter() - t
        memory = peak() if it == 0 else None
        assert [p.name for p in dest.iterdir()] == [case]
        validate(dest / case, manifest)
        return dict(
            case=case,
            key=key,
            iteration=it,
            archive_bytes=a.stat().st_size,
            restore_s=wall,
            mib_s=sum(v[0] for v in manifest.values()) / M / wall,
            verified=True,
            peak_working_set_bytes=memory,
        )


def measure_peak(d, case, key, manifest, root):
    result = restore(d, None, case, key, 0, manifest, load_reference(root))
    print(json.dumps(result), flush=True)


def main():
    if __version__ == "0.10.0":
        from examples.compare_compact import main as compact_bench

        return compact_bench()
    if __version__ == "0.9.0":
        from examples.compare_auto import main as current_bench

        return current_bench()
    if not __debug__ or __version__ != "0.8.0":
        raise RuntimeError("Run ACA 0.8.0 without Python optimization flags")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("downloads", type=Path)
    parser.add_argument(
        "--scratch", type=Path, help="Existing parent for the disposable benchmark tree"
    )
    parser.add_argument(
        "--tar", default="tar", help="bsdtar executable with Zstd, XZ and ZIP support"
    )
    parser.add_argument("--cases", nargs="+", default=list(SOURCES), choices=list(SOURCES))
    parser.add_argument("--runs", type=int, default=3, choices=range(1, 10))
    parser.add_argument(
        "--methods",
        nargs="+",
        default=[*base, "aca8", "deep8"],
        choices=[*base, "aca8", "deep8", "file_dict", "file_plain", "no_evolve"],
    )
    parser.add_argument(
        "--controls",
        action="store_true",
        help="Add the per-corpus file, layout and memory controls",
    )
    parser.add_argument(
        "--reference",
        type=Path,
        help="Additionally run trusted Python code from this ACA 0.7 checkout",
    )
    parser.add_argument(
        "--profile",
        action="store_true",
        help="Repeat large ACA restores in fresh Windows processes for peak working set",
    )
    args = parser.parse_args()
    if args.profile and sys.platform != "win32":
        parser.error("Peak working set collection requires Windows")
    reference = load_reference(args.reference)
    with tempfile.TemporaryDirectory(prefix="aca-public-", dir=args.scratch) as tmp:
        d = Path(tmp)
        manifests = {}
        pairs = []
        for case in dict.fromkeys(args.cases):
            manifest = manifests[case] = prepare(args.downloads, d, case)
            keys = []
            for key in compare_keys(case, args.methods, args.controls, reference):
                pairs.append((case, key))
                if key != pack_key(key):
                    continue
                if key in base:
                    packbase(d, case, key, manifest, d / (case + "-" + key + ".dat"))
                else:
                    keys.append(key)
            if keys:
                compress(d, case, keys, reference)
        for it in range(1, args.runs + 1):
            order = pairs[:]
            random.Random(80000 + it).shuffle(order)
            for case, key in order:
                print(
                    json.dumps(restore(d, args.tar, case, key, it, manifests[case], reference)),
                    flush=True,
                )
        if args.profile:
            context = multiprocessing.get_context("spawn")
            for case, key in pairs:
                if key in base or case not in ("enwik9", "silesia"):
                    continue
                process = context.Process(
                    target=measure_peak, args=(d, case, key, manifests[case], args.reference)
                )
                process.start()
                process.join()
                if process.exitcode:
                    raise RuntimeError("Peak measurement failed")


if __name__ == "__main__":
    main()
