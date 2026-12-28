"""Repeat the AC12 comparisons with local public data and a separate 0.14 install."""

from __future__ import annotations

import argparse
import json
import shutil
import tarfile
import tempfile
import time
from pathlib import Path

from aca import __version__, archive, planner, rules

from . import compare_optimized as previous
from . import public_bench as bench
from . import table_memory, table_study
from .compare_auto import _load_reader
from .compare_performance import path, timed_restore

FILES = {
    "weather": ("1890.csv", "d06eb41f50aa7886b01a76c6c6b1a63cb4b1fdcbe36f410ec799ca91d7c4d209"),
    "power": (
        "household_power_consumption.txt",
        "4259c9d7ece5dbee9ab8d53682baac68d791c864f0f64a52b4043cb3b90894b7",
    ),
    "air": (
        "AirQualityUCI.csv",
        "13277ae5d8581e80b7be09d47c7d3d06fe9b8e957078f2cf6e859f955e62f996",
    ),
    "flights": (
        "flights-200k.json",
        "82c60682ccdec1a9cf1102b2a011bef789243053f1ac01a531580c72be3d8bc0",
    ),
}
PRIMARY = ("aca14", "aca15", *previous.EXTERNAL)
CASES = tuple(FILES)


def reference(root):
    return _load_reader(root, "aca_reference14", "0.14.0")


def prepare(inputs, folder, case, *, files=FILES):
    if case in bench.SOURCES:
        return bench.prepare(inputs, folder, case)
    name, digest = files[case]
    source = inputs / name
    if bench.sha(source) != digest:
        raise ValueError("Input digest mismatch for " + name)
    root = folder / case
    root.mkdir()
    raw = root / name
    with source.open("rb") as reader, raw.open("xb") as writer:
        shutil.copyfileobj(reader, writer)
    if bench.sha(raw) != digest:
        raise ValueError("Input changed during copy")
    with tarfile.open(bench.tarpath(folder, case), "x", format=tarfile.PAX_FORMAT) as tar:
        bench.newtar(folder, tar, raw)
    return {name: [raw.stat().st_size, digest]}


def options(key, case=None):
    if case in bench.SOURCES:
        return previous.plan_options(case, "deep14" if key == "deep15" else "aca14")
    opts = dict(by_extension=True, optimize=True, sample_mib=3)
    if key == "deep15":
        opts.update(deep=True, goal="smallest")
    return opts


def pack(folder, case, key, manifest, old):
    target = path(folder, case, key)
    if key in previous.EXTERNAL:
        start = time.perf_counter()
        bench.packbase(folder, case, key, manifest, target)
        result = dict(pack_s=time.perf_counter() - start)
    else:
        lib = old if key == "aca14" else archive
        if key == "aca14":
            import importlib

            plan = importlib.import_module(old.__package__ + ".planner").plan
        else:
            plan = planner.plan
        roots = [folder / case]
        start = time.perf_counter()
        policy = plan(roots, **options(key, case))
        plan_s = time.perf_counter() - start
        start = time.perf_counter()
        result = lib.pack(roots, target, policy, workers=4)
        result.update(pack_s=time.perf_counter() - start, plan_s=plan_s)
    result.update(
        case=case, key=key, archive_bytes=target.stat().st_size, archive_sha256=bench.sha(target)
    )
    return result


def trials(folder, manifests, keys, rounds, old, tar):
    if not __debug__:
        raise RuntimeError("Verification requires assertions")
    for i in range(1, rounds + 1):
        for case, key in previous.schedule(i, tuple(manifests), keys):
            manifest = manifests[case]
            if key in previous.EXTERNAL:
                yield previous.once(folder, case, key, i, manifest, old, tar)
            else:
                reader, tag = (old, "aca14") if key == "aca14" else (archive, "aca15")
                yield timed_restore(folder, case, key, 512, i, manifest, reader, tag)


def compatibility(folder, manifests, *, portable=False):
    if not __debug__:
        raise RuntimeError("Verification requires assertions")
    lib = archive
    key, reader = "aca14", "aca15"
    if portable:
        lib = _load_reader(
            Path(archive.__file__).resolve().parent.parent,
            "aca_portable15",
            "0.15.0",
            portable=True,
        )
        assert lib.solid.rules.kernels is None
        key, reader = "aca15", "portable15"
    for case, manifest in manifests.items():
        row = timed_restore(folder, case, key, 512, 0, manifest, lib, reader)
        if portable:
            assert all(not k.startswith("native_") for k in row["decoder_counts"])
        yield row


def main():
    if not __debug__ or __version__ != "0.15.0":
        raise RuntimeError("Use ACA 0.15.0 with assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("tables", "classic"), default="tables")
    parser.add_argument(
        "--inputs",
        type=Path,
        required=True,
        help="Extracted table fixtures or pinned classic downloads",
    )
    parser.add_argument(
        "--reference", type=Path, required=True, help="Trusted ACA 0.14.0 installation"
    )
    parser.add_argument("--tar", type=Path, default=shutil.which("bsdtar") or shutil.which("tar"))
    parser.add_argument("--scratch", type=Path)
    parser.add_argument("--rounds", type=int, default=7)
    parser.add_argument("--memory-test", action="store_true", help="Time serial in-memory controls")
    parser.add_argument("--deep", action="store_true", help="Include ACA 0.15 Deep")
    parser.add_argument(
        "--study",
        action="store_true",
        help="Measure transform contributions on the two development inputs",
    )
    parser.add_argument(
        "--portable", action="store_true", help="Run independent extraction without ACA kernels"
    )
    args = parser.parse_args()
    if not args.tar or not args.tar.is_file() or not 1 <= args.rounds <= 25:
        parser.error("Choose a trusted TAR reader with XZ/Zstd support and 1 to 25 rounds")
    if args.suite == "classic" and (args.memory_test or args.study):
        parser.error("Single-file controls require --suite tables")
    cases = previous.CASES if args.suite == "classic" else CASES
    old = reference(args.reference)
    if not (
        hasattr(old.solid.rules.kernels, "notation_frame")
        and hasattr(rules.kernels, "notation_frame")
        and hasattr(rules.kernels, "untable")
    ):
        parser.error("Use both extended native builds")

    def emit(**info):
        print(json.dumps(info, sort_keys=True), flush=True)

    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca15-") as scratch:
        folder = Path(scratch)
        keys = PRIMARY + (("deep15",) if args.deep else ())
        manifests = {c: prepare(args.inputs, folder, c) for c in cases}
        identities = {}
        for key in keys:
            for case in cases:
                info = pack(folder, case, key, manifests[case], old)
                identities[path(folder, case, key)] = info["archive_sha256"]
                emit(pack=info)
        rows = []
        for row in trials(folder, manifests, keys, args.rounds, old, args.tar):
            rows.append(row)
            emit(trial=row)
        emit(summary=previous.combine(rows, cases, keys, args.rounds))
        for portable in [False, True] if args.portable else [False]:
            for row in compatibility(folder, manifests, portable=portable):
                emit(control=row)
        if args.memory_test:
            controls = list(table_memory.trials(folder, manifests, keys, args.rounds, old))
            for row in controls:
                emit(memory=row)
            emit(memory_summary=previous.combine(controls, cases, keys, args.rounds))
        if args.study:
            for case in ("weather", "power"):
                emit(case=case, study=table_study.measure(path(folder, case, "aca15")))
        assert all(bench.sha(p) == h for p, h in identities.items())


if __name__ == "__main__":
    main()
