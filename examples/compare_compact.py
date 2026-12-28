"""Compare compact archives on the same pinned downloads as ACA 0.9. Run as a module."""

import argparse
import functools
import gc
import json
import multiprocessing
import random
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

from aca import __version__, archive, planner, rules
from aca.core import ACAError
from aca.fit import fit
from examples import compare_auto as previous
from examples import public_bench as bench

OLD = ("aca9", "deep9")
NEW = ("aca10", "deep10")
TARGET = "fit10"
MEMORY = "_768"


def reference(root):
    return previous._load_reader(root, "aca_previous_09", "0.9.0") if root else None


def portable():
    return previous._load_reader(
        Path(archive.__file__).resolve().parent.parent,
        "aca_portable_10",
        __version__,
        portable=True,
    )


def path(d, case, key):
    return d / (case + "-" + key.split("_")[0] + ".dat")


def pack_case(d, case, manifest, old):
    params = dict(
        by_extension=True,
        evolve=3,
        sample_mib=3,
        auto=True,
        propose=functools.partial(bench.advise, case),
    )
    for key in bench.base:
        bench.packbase(d, case, key, manifest, path(d, case, key))
    layouts = None
    for k in (*OLD, *NEW) if old else NEW:
        module = old if k in OLD else archive
        make_plan = sys.modules[old.__package__ + ".planner"].plan if k in OLD else planner.plan
        deep = k.startswith("deep")
        opts = {"compact": True} if k in NEW else {}
        policy = make_plan(
            [d / case], goal="smallest" if deep else "balanced", deep=deep, **opts, **params
        )
        if layouts is not None and policy["programs"] != layouts:
            raise RuntimeError("Different layout programs")
        layouts = policy["programs"]
        result = module.pack([d / case], path(d, case, k), policy, workers=4)
        print(json.dumps(dict(case=case, key=k, packing=result)), flush=True)


def fit_cases(d, cases, max_bytes=None):
    if max_bytes is None:
        max_bytes = sum(path(d, c, "xz9e").stat().st_size for c in cases) - 1
    pairs = [tuple(path(d, c, k) for k in (*NEW, TARGET)) for c in cases]
    return fit(pairs, max_bytes)


def schedule(cases, keys, i, controls=False):
    order = []
    for case in cases:
        order.extend((case, key) for key in keys)
        if controls:
            order.extend((case, k + MEMORY) for k in keys if k not in bench.base)
            if case == "enwik9":
                order.extend((case, k + "_stream") for k in NEW if k in keys)
    random.Random(100000 + i).shuffle(order)
    return order


def parallel_schedule(cases, keys, i):
    """Compare reader concurrency on unchanged archives after the primary tests."""
    order = []
    for c in cases:
        if "aca9" in keys:
            order.append((c, "aca9_p4"))
        for k in (TARGET, "deep10"):
            if k in keys:
                order.append((c, k + "_p8"))
                if c == "enwik9":
                    order.append((c, k + "_p4"))
    random.Random(200000 + i).shuffle(order)
    return order


def once(d, case, key, iteration, manifest, tar, old):
    k = key.split("_")[0]
    file = path(d, case, k)
    lib = old if k in OLD else portable() if key.endswith("_pure") else archive
    opts = {"memory_mib": 768 if key.endswith(MEMORY) else 512}
    parallel = key.endswith(("_p4", "_p8"))
    if parallel:
        opts["memory_mib"] = 1280
        if k in OLD:
            assert key.endswith("_p4")
        else:
            opts["group_workers"] = int(key[-1])
    if key.endswith("_stream"):
        opts["decoder"] = "stream"
    size = sum(r[0] for r in manifest.values())
    stored = file.stat().st_size
    with tempfile.TemporaryDirectory(dir=d, prefix="restore-") as tmp:
        dest = Path(tmp) / "out"
        extras = {}
        gc.collect()
        start = time.perf_counter()
        if k in bench.base:
            dest.mkdir()
            if k == "zipzstd":
                with zipfile.ZipFile(file) as z:
                    z.extractall(dest)
            else:
                subprocess.run([tar, "-xf", file, "-C", dest], check=True)
        else:
            result = lib.read_archive(file, mode="restore", destination=dest, **opts)
        elapsed = time.perf_counter() - start
        if k not in bench.base:
            assert result["verified"] and result["logical_bytes"] == size
            assert result["decoded_groups"] == result["solid_groups"]
            extras = {
                field: result[field]
                for field in (
                    "memory_mib",
                    "max_in_flight",
                    "peak_estimated_workspace_bytes",
                    "decoder_counts",
                    "decoded_bytes",
                    "decoded_groups",
                )
            }
            if parallel:
                extras["group_workers"] = result.get("group_workers", 4)
                assert extras["group_workers"] == int(key[-1])
        if iteration == 0:
            extras["peak_working_set_bytes"] = bench.peak()
        assert [p.name for p in dest.iterdir()] == [case]
        bench.validate(dest / case, manifest)
        return dict(
            case=case,
            key=key,
            iteration=iteration,
            archive_bytes=stored,
            bytes_in=size,
            restore_s=elapsed,
            mib_s=size / bench.M / elapsed,
            verified=True,
            **extras,
        )


def isolated(d, case, key, manifest, root):
    print(json.dumps(once(d, case, key, 0, manifest, None, reference(root))), flush=True)


def main():
    if not __debug__ or __version__ != "0.10.0":
        raise RuntimeError("Use ACA 0.10.0 without Python optimization flags")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("downloads", type=Path)
    p.add_argument("--scratch", type=Path)
    p.add_argument("--cases", nargs="+", choices=bench.SOURCES, default=list(bench.SOURCES))
    p.add_argument(
        "--reference",
        type=Path,
        help="Execute trusted ACA 0.9 code and its matching acceleration module from this directory",
    )
    p.add_argument("--tar", default="tar", help="bsdtar with Zstd, XZ and ZIP support")
    p.add_argument("--runs", type=int, default=3, choices=range(1, 10))
    p.add_argument(
        "--controls",
        action="store_true",
        help="Measure identical archives at 768 MiB and compare stream decoders on enwik9",
    )
    p.add_argument(
        "--profile",
        action="store_true",
        help="Check Windows peak working set in isolated processes",
    )
    p.add_argument(
        "--portable",
        action="store_true",
        help="Repeat fitted restores without the optional C module",
    )
    p.add_argument(
        "--parallel",
        action="store_true",
        help="Run the separate 1280 MiB reader concurrency experiment",
    )
    args = p.parse_args()
    if args.profile and sys.platform != "win32":
        p.error("--profile requires Windows")
    old = reference(args.reference)
    keys = [*bench.base, *(OLD if old else ()), *NEW]
    cases = list(dict.fromkeys(args.cases))
    print(
        json.dumps(
            dict(
                version=__version__,
                native_words=hasattr(rules.kernels, "word_frame"),
                native_reference=bool(old and hasattr(old.solid.rules.kernels, "frame_decode")),
            )
        ),
        flush=True,
    )
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca-public-10-") as tmp:
        d = Path(tmp)
        manifests = {}
        for c in cases:
            manifests[c] = bench.prepare(args.downloads, d, c)
            pack_case(d, c, manifests[c], old)
        try:
            result = fit_cases(d, cases)
        except ACAError as exc:
            if str(exc) not in (
                "Even the smallest combination exceeds the byte budget",
                "Fit requires groups without shared K records",
            ):
                raise
            print(json.dumps(dict(fit_unavailable=str(exc))), flush=True)
        else:
            print(json.dumps(dict(fitted=result)), flush=True)
            keys.append(TARGET)
        rows = []
        for i in range(1, args.runs + 1):
            for c, k in schedule(cases, keys, i, args.controls):
                rec = once(d, c, k, i, manifests[c], args.tar, old)
                print(json.dumps(rec), flush=True)
                if not k.endswith("_stream"):
                    rows.append(rec)
        if args.profile:
            for c, k in schedule(cases, keys, 0, args.controls):
                if c not in ("silesia", "enwik9") or k in bench.base or k.endswith("_stream"):
                    continue
                proc = multiprocessing.get_context("spawn").Process(
                    target=isolated, args=(d, c, k, manifests[c], args.reference)
                )
                proc.start()
                proc.join()
                if proc.exitcode:
                    raise RuntimeError("Failed peak measurement")
        if args.portable and TARGET in keys:
            for c in cases:
                print(
                    json.dumps(once(d, c, TARGET + "_pure", -1, manifests[c], args.tar, old)),
                    flush=True,
                )
        if args.parallel:
            parallel_rows = []
            for i in range(1, args.runs + 1):
                for c, k in parallel_schedule(cases, keys, i):
                    r = once(d, c, k, i, manifests[c], args.tar, old)
                    print(json.dumps(r), flush=True)
                    if k in ("aca9_p4", "fit10_p8", "deep10_p8"):
                        parallel_rows.append(r)
            if args.profile:
                for c, k in parallel_schedule(cases, keys, 0):
                    if c == "enwik9":
                        proc = multiprocessing.get_context("spawn").Process(
                            target=isolated, args=(d, c, k, manifests[c], args.reference)
                        )
                        proc.start()
                        proc.join()
                        if proc.exitcode:
                            raise RuntimeError("Failed parallel peak measurement")
            nbytes = {c: sum(r[0] for r in m.values()) for c, m in manifests.items()}
            listed = sorted({r["key"] for r in parallel_rows})
            print(
                json.dumps(
                    dict(
                        parallel_totals=previous.aggregate(parallel_rows, nbytes, listed, args.runs)
                    )
                ),
                flush=True,
            )
        if args.controls:
            keys.extend([k + MEMORY for k in keys if k not in bench.base])
        inputs = {c: sum(r[0] for r in m.values()) for c, m in manifests.items()}
        print(
            json.dumps(dict(totals=previous.aggregate(rows, inputs, keys, args.runs))), flush=True
        )


if __name__ == "__main__":
    main()
