"""Reproduce the ACA 0.9 public benchmark from pinned local inputs. Run as a module."""

import argparse
import functools
import gc
import importlib
import importlib.machinery
import importlib.util
import json
import multiprocessing
import random
import statistics
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

from aca import __version__, archive, planner, rules
from examples import public_bench as b

CURRENT = ("aca9", "deep9")
PREVIOUS = ("aca8", "deep8")
ALIASES = {"aca8_new": "aca8", "deep8_new": "deep8", "aca9_stream": "aca9", "deep9_stream": "deep9"}


def _load_reader(root, name, version, *, portable=False):
    """Load an isolated reader. Only import a native module from its own installation."""
    if name + ".archive" in sys.modules:
        pkg = sys.modules[name]
        if Path(pkg.__file__).resolve().parent.parent != root.resolve(strict=True):
            raise RuntimeError("Cannot switch reference installations within one run")
        return sys.modules[name + ".archive"]
    root = root.resolve(strict=True)
    spec = importlib.util.spec_from_file_location(name, root / "aca" / "__init__.py")
    if not spec or not spec.loader:
        raise RuntimeError("Expected ACA source or wheel root")
    package = importlib.util.module_from_spec(spec)
    sys.modules[name] = package
    spec.loader.exec_module(package)
    if package.__version__ != version:
        raise RuntimeError("Expected version " + version)
    module = "aca_kernels_v1"
    missing = object()
    current = sys.modules.pop(module, missing)
    try:
        native = importlib.machinery.PathFinder.find_spec(module, [str(root)])
        if portable or not native or not native.loader:
            sys.modules[module] = None
        else:
            kernel = importlib.util.module_from_spec(native)
            sys.modules[module] = kernel
            native.loader.exec_module(kernel)
        return importlib.import_module(name + ".archive")
    finally:
        sys.modules.pop(module, None)
        if current is not missing:
            sys.modules[module] = current


def reference(root):
    """Use the archive module from an explicitly trusted 0.8 checkout or wheel directory."""
    return _load_reader(root, "aca_reference_08", "0.8.0") if root else None


def portable_reader():
    root = Path(archive.__file__).resolve().parent.parent
    return _load_reader(root, "aca_portable_09", __version__, portable=True)


def methods(selected, old, controls):
    keys = list(dict.fromkeys(selected))
    if old:
        keys = [*(k for k in keys if k in b.base), *PREVIOUS, *(k for k in keys if k not in b.base)]
    if controls:
        keys.extend(alias for alias, key in ALIASES.items() if key in keys)
    return keys


def path(d, case, key):
    return d / (case + "-" + ALIASES.get(key, key) + ".dat")


def pack_case(d, case, keys, manifest, old):
    src = [d / case]
    before = None
    params = dict(
        by_extension=True, evolve=3, sample_mib=3, propose=functools.partial(b.advise, case)
    )
    if old:
        before = sys.modules[old.__package__ + ".planner"].plan(
            src, shared_dict=True, goal="smallest", **params
        )
    for key in keys:
        if key in ALIASES:
            continue
        dest = path(d, case, key)
        if key in b.base:
            b.packbase(d, case, key, manifest, dest)
            continue
        if key in PREVIOUS:
            p = dict(before, deep=key == "deep8")
            writer = old.pack
        else:
            deep = key == "deep9"
            p = planner.plan(
                src, auto=True, deep=deep, goal="smallest" if deep else "balanced", **params
            )
            if before and before["programs"] != p["programs"]:
                raise RuntimeError("Layout programs differ across versions")
            writer = archive.pack
        stats = writer(src, dest, p, workers=4)
        fields = (
            "solid_methods",
            "archive_bytes",
            "routes",
            "chosen_codecs",
            "dictionary_bytes",
            "dictionary_saved_bytes",
            "program_blocks",
        )
        print(
            json.dumps(
                dict(case=case, key=key, packing={k: stats[k] for k in fields if k in stats})
            ),
            flush=True,
        )


def once(d, case, key, iteration, manifest, tar, old, *, followup=False):
    serial = "_serial" in key
    actual = key.replace("_serial", "").removesuffix("_old").removesuffix("_pure")
    source = path(d, case, "aca8" if actual == "aca8_new_stream" else actual)
    if key.endswith("_pure"):
        reader = portable_reader().read_archive
    elif key in PREVIOUS or key.endswith("_old"):
        reader = old.read_archive
    else:
        reader = archive.read_archive
    opts = {"decoder": "stream"} if key.endswith("_stream") else {}
    if serial:
        opts["memory_mib"] = 1
    with tempfile.TemporaryDirectory(dir=d, prefix="restore-") as tmp:
        dest = Path(tmp) / "out"
        gc.collect()
        counts = {}
        in_flight = None
        start = time.perf_counter()
        if key in b.base:
            dest.mkdir()
            if key == "zipzstd":
                with zipfile.ZipFile(source) as z:
                    z.extractall(dest)
            else:
                subprocess.run([tar, "-xf", source, "-C", dest], check=True)
        else:
            result = reader(source, mode="restore", destination=dest, **opts)
            assert result["verified"] and result["decoded_groups"] == result["solid_groups"]
            if serial:
                assert result["max_in_flight"] == 1
            counts = result.get("decoder_counts", {})
            in_flight = result.get("max_in_flight")
        wall = time.perf_counter() - start
        peak = b.peak() if iteration == 0 else None
        assert [p.name for p in dest.iterdir()] == [case]
        b.validate(dest / case, manifest)
        size = sum(r[0] for r in manifest.values())
        row = dict(
            case=case,
            key=key,
            iteration=iteration,
            bytes_in=size,
            followup=followup,
            archive_bytes=source.stat().st_size,
            restore_s=wall,
            mib_s=size / b.M / wall,
            verified=True,
            decoder_counts=counts,
            max_in_flight=in_flight,
            peak_working_set_bytes=peak,
        )
        print(json.dumps(row), flush=True)
        return row


def aggregate(rows, inputs, keys, runs):
    """Sum one size and the median duration per corpus. Reject incomplete sets."""
    groups = {(c, k): [] for c in inputs for k in keys}
    for r in rows:
        group = groups[r["case"], r["key"]]
        if not r["verified"] or r["restore_s"] <= 0:
            raise ValueError("Unverified or invalid trial")
        group.append(r)
    total = sum(inputs.values())
    totals = {}
    for key in keys:
        size = 0
        seconds = 0
        for c in inputs:
            sample = groups[c, key]
            if sorted(r["iteration"] for r in sample) != list(range(1, runs + 1)):
                raise ValueError("Missing or repeated trial")
            lengths = {r["archive_bytes"] for r in sample}
            if len(lengths) != 1:
                raise ValueError("Inconsistent archive lengths")
            size += lengths.pop()
            seconds += statistics.median(r["restore_s"] for r in sample)
        totals[key] = dict(
            bytes_in=total,
            archive_bytes=size,
            stored_pct=100 * size / total,
            restore_s=seconds,
            mib_s=total / b.M / seconds,
        )
    return totals


def isolate(d, case, key, manifest, root):
    once(d, case, key, 0, manifest, None, reference(root))


def main():
    if not __debug__ or __version__ != "0.9.0":
        raise RuntimeError("Use ACA 0.9.0 without Python optimization flags")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("downloads", type=Path)
    parser.add_argument("--scratch", type=Path)
    parser.add_argument("--tar", default="tar", help="bsdtar with Zstd, XZ and ZIP support")
    parser.add_argument("--cases", nargs="+", choices=list(b.SOURCES), default=list(b.SOURCES))
    parser.add_argument(
        "--methods", nargs="+", choices=[*b.base, *CURRENT], default=[*b.base, *CURRENT]
    )
    parser.add_argument("--runs", type=int, default=3, choices=range(1, 10))
    parser.add_argument(
        "--reference",
        type=Path,
        help="Additionally execute trusted code from this ACA 0.8 checkout or wheel root",
    )
    parser.add_argument(
        "--controls",
        action="store_true",
        help="Compare readers on identical frames and verify backward and portable decoding",
    )
    parser.add_argument(
        "--profile",
        action="store_true",
        help="Measure peak working set for large cases on Windows in fresh processes",
    )
    args = parser.parse_args()
    if args.profile and sys.platform != "win32":
        parser.error("--profile requires Windows")
    old = reference(args.reference)
    keys = methods(args.methods, old, args.controls)
    print(
        json.dumps(
            dict(
                version=__version__,
                native_frames=hasattr(rules.kernels, "frame_decode"),
                methods=keys,
            )
        ),
        flush=True,
    )
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca-public-09-") as tmp:
        d = Path(tmp)
        manifests = {}
        for case in dict.fromkeys(args.cases):
            manifest = manifests[case] = b.prepare(args.downloads, d, case)
            pack_case(d, case, keys, manifest, old)
        pairs = [(c, k) for c in manifests for k in keys]
        timings = []
        for i in range(1, args.runs + 1):
            order = pairs[:]
            random.Random(90000 + i).shuffle(order)
            for c, k in order:
                timings.append(once(d, c, k, i, manifests[c], args.tar, old))
        if args.controls and "enwik9" in manifests:
            for i in range(1, args.runs + 1):
                seq = [
                    k + suffix
                    for k in CURRENT
                    if k in keys
                    for suffix in ("_serial", "_serial_stream")
                ]
                random.Random(91000 + i).shuffle(seq)
                for k in seq:
                    once(d, "enwik9", k, i, manifests["enwik9"], args.tar, old)
        if args.profile:
            for c, k in pairs:
                if c not in ("enwik9", "silesia") or k in b.base:
                    continue
                proc = multiprocessing.get_context("spawn").Process(
                    target=isolate, args=(d, c, k, manifests[c], args.reference)
                )
                proc.start()
                proc.join()
                if proc.exitcode:
                    raise RuntimeError("Peak trial failed")
        if args.controls:
            for c, k in pairs:
                if k in CURRENT:
                    if old:
                        once(d, c, k + "_old", -1, manifests[c], args.tar, old)
                    once(d, c, k + "_pure", -1, manifests[c], args.tar, old)
            # Follow-up on the affected reference archive. Do not pool with the main trials.
            if old and "enwik9" in manifests:
                for i in range(1, args.runs + 1):
                    readers = ["aca8", "aca8_new", "aca8_new_stream"]
                    random.Random(92000 + i).shuffle(readers)
                    for k in readers:
                        once(d, "enwik9", k, i, manifests["enwik9"], args.tar, old, followup=True)
        inputs = {c: sum(r[0] for r in m.values()) for c, m in manifests.items()}
        print(json.dumps(dict(totals=aggregate(timings, inputs, keys, args.runs))), flush=True)


if __name__ == "__main__":
    main()
