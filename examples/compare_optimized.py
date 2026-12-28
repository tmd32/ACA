"""Reproduce the AC11 public and multi-version comparisons in a new temporary directory."""

from __future__ import annotations

import argparse
import functools
import gc
import hashlib
import json
import shutil
import statistics
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path, PurePosixPath

from aca import __version__, archive, planner, rules
from aca.core import parts

from . import public_bench as bench
from .compare_auto import _load_reader
from .compare_performance import path

CASES = tuple(bench.SOURCES)
EXTERNAL = ("zstd6", "zstd22", "xz9e")
PRIMARY = ("aca13", "aca14", *EXTERNAL)
PROFILES = ("fast14", "deep14")
VERSION_KEYS = ("aca13", "no_predict14", "aca14", "default13", "default14", *EXTERNAL)
OLD_READERS = ("aca13", "default13")
SNAPSHOTS = {
    "3.13.1": (
        "Python-3.13.1.tar.xz",
        "9cf9427bee9e2242e3877dd0f6b641c1853ca461f39d6503ce260a59c80bf0d9",
    ),
    "3.13.2": ("cpython.tar.xz", bench.SOURCES["cpython"]["cpython.tar.xz"]),
    "3.13.3": (
        "Python-3.13.3.tar.xz",
        "40f868bcbdeb8149a3149580bb9bfd407b3321cd48f0be631af955ac92c0e041",
    ),
}


def reference(root):
    return _load_reader(root, "aca_reference13", "0.13.0")


def prepare_versions(downloads, d):
    root = d / "snapshots"
    root.mkdir()
    manifest = {}
    for version, (name, digest) in SNAPSHOTS.items():
        file = downloads / name
        if bench.sha(file) != digest:
            raise ValueError("Unexpected source hash for " + name)
        with tarfile.open(file, "r|xz") as tar:
            for entry in tar:
                p = PurePosixPath(entry.name)
                if (
                    not entry.isfile()
                    or len(p.parts) < 3
                    or p.parts[0] != "Python-" + version
                    or p.parts[1] not in ("Objects", "Python", "Include", "Modules", "Parser")
                    or p.suffix not in (".c", ".h")
                ):
                    continue
                rel = "/".join(parts("/".join((version, *p.parts[1:]))))
                dest = root / rel
                assert dest.resolve().is_relative_to(root.resolve())
                assert (
                    rel not in manifest and len(manifest) < 5000 and 0 <= entry.size <= 2 * bench.M
                )
                dest.parent.mkdir(parents=True, exist_ok=True)
                with tar.extractfile(entry) as rd, dest.open("xb") as wr:
                    shutil.copyfileobj(rd, wr)
                assert dest.stat().st_size == entry.size
                manifest[rel] = [entry.size, bench.sha(dest)]
    assert len(manifest) == 2872
    assert (
        manifest_digest(manifest)
        == "25e420a4de43ccebe6d4c6b8e2a453ebf9fb66fd6af255ee680aa5366ea4a47d"
    )
    return manifest


def snapshot_tar(d, manifest):
    path = bench.tarpath(d, "snapshots")
    with tarfile.open(path, "x", format=tarfile.PAX_FORMAT) as tar:
        for rel in sorted(manifest):
            bench.newtar(d, tar, d / "snapshots" / rel)
    return path


def manifest_digest(manifest):
    return hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()


def schedule(iteration, cases, keys):
    """Vary case and method order. Put each large restore between shorter ones."""
    n = len(keys)
    if iteration < 1 or not n or not cases or len(set(keys)) != n or len(set(cases)) != len(cases):
        raise ValueError("Invalid schedule")
    for k in range(n):
        step = -k // 2 if k % 2 == 0 else (k + 1) // 2
        for j in range(len(cases)):
            pos = (j + iteration - 1) % len(cases)
            yield cases[pos], keys[(step + pos + iteration - 1) % n]


def plan_options(case, key):
    new = key not in OLD_READERS
    if case == "snapshots":
        return dict(
            by_extension=True,
            # "records" keeps AC11 enabled but is inapplicable to these source files.
            features=["records"] if key == "no_predict14" else ["predict"],
            group_mib=None if key.startswith("default") else 8,
            sample_mib=2,
            **({"optimize": True} if new else {}),
        )
    opts = dict(
        by_extension=True,
        evolve=3,
        sample_mib=3,
        auto=True,
        compact=True,
        propose=functools.partial(bench.advise, case),
    )
    if new:
        opts["optimize"] = True
    else:
        opts["structural"] = True
    if key == "fast14":
        opts["goal"] = "fast"
    elif key == "deep14":
        opts.update(goal="smallest", deep=True)
    return opts


def pack_case(d, case, key, manifest, old):
    dst = path(d, case, key)
    sources = [d / case]
    if key in EXTERNAL:
        start = time.perf_counter()
        bench.packbase(d, case, key, manifest, dst)
        result = dict(pack_s=time.perf_counter() - start)
    else:
        lib = old if key in OLD_READERS else archive
        plan = sys.modules[old.__package__ + ".planner"].plan if lib is old else planner.plan
        policy = plan(sources, **plan_options(case, key))
        start = time.perf_counter()
        result = lib.pack(sources, dst, policy, workers=4)
        result["pack_s"] = time.perf_counter() - start
    result.update(
        case=case, key=key, archive_bytes=dst.stat().st_size, archive_sha256=bench.sha(dst)
    )
    return result


def portable_reader():
    lib = _load_reader(
        Path(archive.__file__).resolve().parent.parent, "aca_portable14", __version__, portable=True
    )
    if lib.solid.rules.kernels is not None:
        raise RuntimeError("Expected a reader without ACA kernels")
    return lib


def once(
    d,
    case,
    key,
    iteration,
    manifest,
    old,
    tar,
    *,
    workers=4,
    cross=False,
    memory=512,
    portable=False,
):
    """Include setup, writes, built-in checks and publication. Audit every file outside the timer."""
    if not __debug__:
        raise RuntimeError("Assertions required for independent verification")
    if cross and key not in OLD_READERS:
        raise ValueError("Only an AC10 archive can be a compatibility control")
    if portable and key != "aca14":
        raise ValueError("Portable control requires the AC11 balanced archive")
    file = path(d, case, key)
    size = file.stat().st_size
    logical = sum(row[0] for row in manifest.values())
    external = key in EXTERNAL
    lib = old if key in OLD_READERS and not cross else archive
    if portable:
        lib = portable_reader()
    with tempfile.TemporaryDirectory(dir=d, prefix="restore-") as temp:
        dest = Path(temp) / "out"
        gc.collect()
        start = time.perf_counter()
        if external:
            dest.mkdir()
            subprocess.run(
                [str(tar), "-xf", str(file.resolve()), "-C", str(dest.resolve())], check=True
            )
            info = {}
        else:
            info = lib.read_archive(
                file, mode="restore", destination=dest, memory_mib=memory, group_workers=workers
            )
        elapsed = time.perf_counter() - start
        if not external:
            assert info["verified"] and info["solid_groups"] == info["decoded_groups"]
            assert info["logical_bytes"] == logical and info["archive_bytes"] == size
        assert [p.name for p in dest.iterdir()] == [case]
        bench.validate(dest / case, manifest)
    fields = (
        "solid_groups",
        "max_in_flight",
        "decoder_counts",
        "publish_retries",
        "parallel_setup",
        "shared_output",
        "prefix_blocks",
        "predicted_blocks",
        "predicted_bytes",
    )
    row = dict(
        case=case,
        key=key,
        iteration=iteration,
        bytes_in=logical,
        archive_bytes=size,
        reader="tar" if external else "aca13" if lib is old else "aca14",
        workers=None if external else workers,
        memory_mib=None if external else memory,
        restore_s=elapsed,
        mib_s=logical / bench.M / elapsed,
        verified=True,
        **{k: info[k] for k in fields if k in info},
    )
    if portable:
        assert all(not k.startswith("native_") for k in row["decoder_counts"])
        row.update(reader="portable14", archive_sha256=bench.sha(file))
    return row


def combine(rows, cases, keys, rounds):
    """Use sums of case medians for throughput. Preserve complete round totals separately."""
    groups = {}
    for r in rows:
        index = r["case"], r["key"], r["iteration"]
        if index in groups or not r["verified"] or not r["restore_s"] > 0:
            raise ValueError("Invalid trial")
        groups[index] = r
    if len(groups) != len(cases) * len(keys) * rounds:
        raise ValueError("Unexpected trial count")
    summary = {}
    for key in keys:
        by_case = {}
        totals = [0.0] * rounds
        for case in cases:
            values = [groups[case, key, i + 1] for i in range(rounds)]
            logical = values[0]["bytes_in"]
            size = values[0]["archive_bytes"]
            if not all(r["bytes_in"] == logical and r["archive_bytes"] == size for r in values):
                raise ValueError("Archives changed between trials")
            times = [r["restore_s"] for r in values]
            seconds = statistics.median(times)
            for i, t in enumerate(times):
                totals[i] += t
            by_case[case] = dict(
                bytes_in=logical,
                archive_bytes=size,
                median_s=seconds,
                min_s=min(times),
                max_s=max(times),
                mib_s=logical / bench.M / seconds,
            )
        logical = sum(r["bytes_in"] for r in by_case.values())
        size = sum(r["archive_bytes"] for r in by_case.values())
        elapsed = sum(r["median_s"] for r in by_case.values())
        summary[key] = dict(
            bytes_in=logical,
            archive_bytes=size,
            ratio=size / logical,
            sum_medians_s=elapsed,
            mib_s=logical / bench.M / elapsed,
            round_totals_s=totals,
            cases=by_case,
        )
    return summary


def trials(d, manifests, keys, rounds, old, tar, *, workers=4):
    cases = tuple(manifests)
    for i in range(1, rounds + 1):
        for case, key in schedule(i, cases, keys):
            yield once(d, case, key, i, manifests[case], old, tar, workers=workers)


def budget_archives(d, cases, limit):
    """Compare schedulers on the very same measured choices and frozen groups."""
    from aca import fit
    from aca.core import Monitor

    pairs = [(path(d, c, "aca14"), path(d, c, "deep14"), path(d, c, "parallel14")) for c in cases]
    start = time.perf_counter()
    report = fit.fit(pairs, limit, group_workers=4, memory_mib=512)
    elapsed = time.perf_counter() - start
    serial = [r.copy() for r in report["choices"]]
    fit._select(serial, limit - report["fixed_bytes"])
    assert fit._estimate(serial, 4, 512 * bench.M) == report["serial_choice_estimate_ns"]
    jobs = {}
    monitor = Monitor()
    for j, (a, b, picked) in enumerate(pairs):
        base = path(d, cases[j], "serial14")
        rows = [x for x in serial if x["pair"] == j]
        meta = fit._index(a, monitor), fit._index(b, monitor)
        control = fit._rewrite((a, b), meta, rows, base, monitor, {})
        jobs[cases[j]] = {
            "serial14": dict(control, archive_sha256=bench.sha(base)),
            "parallel14": dict(report["archives"][j], archive_sha256=bench.sha(picked)),
        }
    assert sum(group["serial14"]["archive_bytes"] for group in jobs.values()) <= limit
    return dict(
        **report,
        fit_s=elapsed,
        outputs=jobs,
        serial_picks=[r["picked"] for r in serial],
    )


def main():
    if not __debug__ or __version__ != "0.14.0":
        raise RuntimeError("Use ACA 0.14.0 with assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--downloads", type=Path, required=True, help="Local pinned public files")
    parser.add_argument("--reference", type=Path, required=True, help="Trusted 0.13.0 installation")
    parser.add_argument("--tar", type=Path, default=shutil.which("bsdtar") or shutil.which("tar"))
    parser.add_argument("--scratch", type=Path)
    parser.add_argument("--rounds", type=int, default=7)
    parser.add_argument("--profiles", action="store_true", help="Include Fast and Deep")
    parser.add_argument(
        "--fit-bytes", type=int, help="Compare serial and parallel choices under a cap"
    )
    parser.add_argument("--single", action="store_true", help="Run three one-group-worker controls")
    parser.add_argument(
        "--versions", action="store_true", help="Include the separate CPython snapshots"
    )
    parser.add_argument(
        "--portable", action="store_true", help="Verify balanced output without ACA kernels"
    )
    args = parser.parse_args()
    if not args.tar or not args.tar.is_file() or not (1 <= args.rounds <= 25):
        parser.error("Specify a trusted tar with XZ/Zstd support and 1 to 25 rounds")
    if args.fit_bytes is not None and (not args.profiles or args.fit_bytes < 1):
        parser.error("--fit-bytes requires --profiles and a positive combined byte cap")
    old = reference(args.reference)
    if not (
        hasattr(old.solid.rules.kernels, "untemplate") and hasattr(rules.kernels, "notation_frame")
    ):
        parser.error("Use both extended native modules")

    def write(data):
        print(json.dumps(data, sort_keys=True), flush=True)

    def run(d, manifests, keys, rounds, label, workers=4):
        rows = []
        for row in trials(d, manifests, keys, rounds, old, args.tar, workers=workers):
            rows.append(row)
            write(dict(series=label, trial=row))
        write(dict(series=label, summary=combine(rows, tuple(manifests), keys, rounds)))

    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca14-") as folder:
        d = Path(folder)
        keys = PRIMARY + (PROFILES if args.profiles else ())
        manifests = {c: bench.prepare(args.downloads, d, c) for c in CASES}
        write(dict(manifests={k: manifest_digest(v) for k, v in manifests.items()}))
        for key in keys:
            for c in CASES:
                write(dict(pack=pack_case(d, c, key, manifests[c], old)))
        run(d, manifests, keys, args.rounds, "main")
        if args.single:
            run(d, manifests, ("aca13", "aca14"), 3, "one-group-worker", 1)
        controls = manifests.copy()
        if args.versions:
            versions = prepare_versions(args.downloads, d)
            snapshot_tar(d, versions)
            for key in VERSION_KEYS:
                write(dict(pack=pack_case(d, "snapshots", key, versions, old)))
            run(d, {"snapshots": versions}, VERSION_KEYS, args.rounds, "versions")
            controls["snapshots"] = versions
        for c, manifest in controls.items():
            write(
                dict(
                    series="compatibility",
                    trial=once(d, c, "aca13", 0, manifest, old, args.tar, cross=True),
                )
            )
        if args.fit_bytes is not None:
            write(dict(fit=budget_archives(d, CASES, args.fit_bytes)))
            run(d, manifests, ("serial14", "parallel14"), args.rounds, "fit")
        if args.portable:
            for c, manifest in controls.items():
                write(
                    dict(
                        series="portable",
                        trial=once(
                            d, c, "aca14", 0, manifest, old, args.tar, workers=2, portable=True
                        ),
                    )
                )


if __name__ == "__main__":
    main()
