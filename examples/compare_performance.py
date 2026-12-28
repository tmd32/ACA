"""Compare 0.11 with a trusted 0.10.0 installation on five pinned corpora."""

import argparse
import functools
import gc
import hashlib
import json
import random
import statistics
import sys
import tempfile
import time
from pathlib import Path

from aca import __version__, archive, planner, routing, rules
from examples import compare_auto
from examples import public_bench as bench

OLD = "aca10"
NEW = "aca11"
DB = "deep10"
SMALL = "text96"
METHODS = (OLD, "mix10", NEW, "mix96")


def reference(root):
    return compare_auto._load_reader(root, "aca_baseline_10", "0.10.0")


def actual(case, key):
    if key == "mix10":
        return DB if case == "sqlite" else OLD
    if key == "mix96":
        return SMALL if case == "enwik9" else NEW
    return key


def jobs():
    return [
        (c, k)
        for c in bench.SOURCES
        for k in ([OLD, NEW] + ([DB] if c == "sqlite" else [SMALL] if c == "enwik9" else []))
    ]


def schedule(i):
    order = [(c, k, m) for c, k in jobs() for m in (512, 1280)]
    random.Random(310000 + i).shuffle(order)
    return order


def path(d, c, k):
    return d / (c + "-" + k + ".dat")


def pack(d, c, k, old):
    lib = old if k in (OLD, DB) else archive
    plan = sys.modules[old.__package__ + ".planner"].plan if lib is old else planner.plan
    src = [d / c]
    policy = plan(
        src,
        compact=True,
        auto=True,
        evolve=3,
        sample_mib=3,
        by_extension=True,
        goal="smallest" if k == DB else "balanced",
        deep=k == DB,
        group_mib=96 if k == SMALL else None,
        propose=functools.partial(bench.advise, c),
    )
    start = time.perf_counter()
    output = lib.pack(src, path(d, c, k), policy, workers=4)
    return dict(
        case=c,
        key=k,
        pack_s=time.perf_counter() - start,
        archive_bytes=output["archive_bytes"],
        codecs=output["chosen_codecs"],
        skipped=output.get("word_shortcuts", 0),
    )


def once(d, c, k, m, i, manifest, old, *, cross=False):
    reader = old if ((k in (OLD, DB)) != cross) else archive
    return timed_restore(d, c, k, m, i, manifest, reader, OLD if reader is old else NEW)


def timed_restore(d, c, k, m, i, manifest, reader, reader_key):
    """Time file reconstruction and publication, then independently verify the tree."""
    file = path(d, c, k)
    workers = 4 if m == 512 else 8
    with tempfile.TemporaryDirectory(dir=d, prefix="restore-") as tmp:
        dest = Path(tmp) / "out"
        gc.collect()
        start = time.perf_counter()
        result = reader.read_archive(
            file, mode="restore", destination=dest, memory_mib=m, group_workers=workers
        )
        dt = time.perf_counter() - start
        assert result["verified"] and result["solid_groups"] == result["decoded_groups"]
        assert [p.name for p in dest.iterdir()] == [c]
        bench.validate(dest / c, manifest)
        n = sum(a[0] for a in manifest.values())
        assert result["logical_bytes"] == n and result["archive_bytes"] == file.stat().st_size
        return dict(
            case=c,
            key=k,
            memory_mib=m,
            workers=workers,
            iteration=i,
            reader=reader_key,
            bytes_in=n,
            archive_bytes=file.stat().st_size,
            restore_s=dt,
            mib_s=n / bench.M / dt,
            in_flight=result["max_in_flight"],
            publish_retries=result.get("publish_retries", 0),
            shared_output=result.get("shared_output", False),
            parallel_setup=result.get("parallel_setup", False),
            decoder_counts=result["decoder_counts"],
            verified=True,
        )


def pair_order():
    """Six paired trials per budget. Reverse reader and budget order each round."""
    for i in range(1, 7):
        for m in (512, 1280) if i % 2 else (1280, 512):
            for lib in (OLD, NEW) if (i + int(m == 512)) % 2 else (NEW, OLD):
                yield i, m, lib


def paired(d, manifest, old, previous=()):
    done = {(r["iteration"], r["memory_mib"], r["reader"]) for r in previous}
    for i, m, lib in pair_order():
        if (i, m, lib) not in done:
            yield once(d, "enwik9", OLD, m, i, manifest, old, cross=lib == NEW)


def encode_check(d, old):
    """Time the complete group compressor, including both transforms, on the same 16 MiB."""
    with (d / "enwik9" / "enwik9").open("rb") as f:
        data = f.read(16 * bench.M)
    route = dict(kind="text", group_mib=128, codecs=["zstd-22"], goal="balanced", words=True)
    digest = hashlib.sha256(data).digest()
    rows = []
    for i in (1, 2, 3):
        for k in (OLD, NEW) if i % 2 else (NEW, OLD):
            module = old.solid.routing if k == OLD else routing
            decision = {}
            gc.collect()
            start = time.perf_counter()
            kind, frame, _ = module.compress(data, None, False, None, route, decision)
            dt = time.perf_counter() - start
            assert archive.solid.expand(kind, frame, len(data), digest, wide=True) == data
            rows.append(
                dict(
                    iteration=i,
                    key=k,
                    bytes_in=len(data),
                    payload_bytes=len(frame),
                    payload_sha256=hashlib.sha256(frame).hexdigest(),
                    encode_s=dt,
                    skipped=bool(decision.get("skipped_plain")),
                    verified=True,
                )
            )
    return rows


def combine(rows):
    expected = [(c, k, m, i) for i in (1, 2, 3) for c, k, m in schedule(i)]
    assert [(r["case"], r["key"], r["memory_mib"], r["iteration"]) for r in rows] == expected
    assert all(r["verified"] and r["restore_s"] > 0 for r in rows)
    result = []
    for m in (512, 1280):
        for label in METHODS:
            parts = []
            for c in bench.SOURCES:
                k = actual(c, label)
                subset = [
                    r for r in rows if r["case"] == c and r["key"] == k and r["memory_mib"] == m
                ]
                assert len(subset) == 3
                assert len({(r["bytes_in"], r["archive_bytes"]) for r in subset}) == 1
                times = [r["restore_s"] for r in subset]
                t = statistics.median(times)
                n = subset[0]["bytes_in"]
                size = subset[0]["archive_bytes"]
                part = dict(
                    case=c,
                    profile=label,
                    key=k,
                    memory_mib=m,
                    bytes_in=n,
                    archive_bytes=size,
                    stored_pct=100 * size / n,
                    restore_s=t,
                    mib_s=n / bench.M / t,
                    min_s=min(times),
                    max_s=max(times),
                )
                result.append(part)
                parts.append(part)
            for name, values in [
                ("ALL", parts),
                ("WITHOUT_ENWIK9", [p for p in parts if p["case"] != "enwik9"]),
            ]:
                n = sum(q["bytes_in"] for q in values)
                size = sum(q["archive_bytes"] for q in values)
                t = sum(q["restore_s"] for q in values)
                result.append(
                    dict(
                        case=name,
                        profile=label,
                        key=label,
                        memory_mib=m,
                        bytes_in=n,
                        archive_bytes=size,
                        stored_pct=100 * size / n,
                        restore_s=t,
                        mib_s=n / bench.M / t,
                    )
                )
    return result


def main():
    if not __debug__ or __version__ != "0.11.0":
        raise RuntimeError("Use ACA 0.11.0 with assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("downloads", type=Path)
    parser.add_argument(
        "--reference",
        required=True,
        type=Path,
        help="Execute trusted ACA 0.10.0 modules from this directory",
    )
    parser.add_argument("--scratch", type=Path)
    args = parser.parse_args()
    old = reference(args.reference)
    if not (
        hasattr(rules.kernels, "encode_words")
        and hasattr(rules.kernels, "word_frame")
        and hasattr(old.solid.rules.kernels, "word_frame")
    ):
        parser.error("Install both matching extended C modules before the comparison")
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca11-") as name:
        d = Path(name)
        manifests = {c: bench.prepare(args.downloads, d, c) for c in bench.SOURCES}
        for c, k in jobs():
            print(json.dumps(pack(d, c, k, old)), flush=True)
        rows = []
        for i in (1, 2, 3):
            for c, k, m in schedule(i):
                trial = once(d, c, k, m, i, manifests[c], old)
                print(json.dumps(trial), flush=True)
                rows.append(trial)
        for c, k in jobs():
            print(json.dumps(once(d, c, k, 512, 0, manifests[c], old, cross=True)), flush=True)
        print(
            json.dumps(dict(summary=combine(rows), encode_check=encode_check(d, old))), flush=True
        )

        for rec in paired(d, manifests["enwik9"], old):
            print(json.dumps(dict(paired=rec)), flush=True)


if __name__ == "__main__":
    main()
