"""Repeat the ACA 0.12 vs 0.11 cost and restore experiment with local public inputs."""

import argparse
import functools
import json
import random
import statistics
import sys
import tempfile
import time
from pathlib import Path

from aca import __version__, archive, planner, rules
from examples import compare_auto
from examples import public_bench as bench
from examples.compare_performance import path, timed_restore

OLD, NEW = VERSIONS = ("aca11", "aca12")
BUDGETS = (512, 1280)
ROUNDS = range(1, 6)


def reference(root):
    return compare_auto._load_reader(root, "aca_baseline_11", "0.11.0")


def jobs():
    return [(c, k) for k in VERSIONS for c in ("sqlite", "cldr", "cpython", "silesia", "enwik9")]


def schedule(i):
    """Keep each pair adjacent. Rotate which release goes first for the same condition."""
    order = [(c, m) for c in bench.SOURCES for m in BUDGETS]
    random.Random(120000 + i).shuffle(order)
    for c, m in order:
        flip = (list(bench.SOURCES).index(c) + BUDGETS.index(m) + i) % 2
        for k in VERSIONS[:: -1 if flip else 1]:
            yield c, k, m


def pack(d, c, k, old):
    lib = old if k == OLD else archive
    plan = sys.modules[old.__package__ + ".planner"].plan if lib is old else planner.plan
    src = [d / c]
    policy = plan(
        src,
        compact=True,
        auto=True,
        evolve=3,
        sample_mib=3,
        by_extension=True,
        goal="balanced",
        propose=functools.partial(bench.advise, c),
    )
    start = time.perf_counter()
    result = lib.pack(src, path(d, c, k), policy, workers=4)
    return dict(
        case=c,
        key=k,
        pack_s=time.perf_counter() - start,
        archive_bytes=result["archive_bytes"],
        codecs=result["chosen_codecs"],
        cost_trials=result.get("cost_trials", {}),
        routes=policy["routes"],
    )


def measure(d, c, k, m, i, manifest, old):
    # Round zero is the separate compatibility check with the opposite reader.
    reader = (OLD if k == NEW else NEW) if i == 0 else k
    return timed_restore(d, c, k, m, i, manifest, old if reader == OLD else archive, reader)


def combine(rows):
    expected = [(c, k, m, i) for i in ROUNDS for c, k, m in schedule(i)]
    assert [(r["case"], r["key"], r["memory_mib"], r["iteration"]) for r in rows] == expected
    assert all(r["verified"] and r["restore_s"] > 0 and r["reader"] == r["key"] for r in rows)
    result = []
    for m in BUDGETS:
        for k in VERSIONS:
            parts = {}
            for c in bench.SOURCES:
                runs = [r for r in rows if (r["case"], r["key"], r["memory_mib"]) == (c, k, m)]
                assert len(runs) == len(ROUNDS)
                assert len({(r["bytes_in"], r["archive_bytes"]) for r in runs}) == 1
                times = [r["restore_s"] for r in runs]
                parts[c] = dict(
                    bytes_in=runs[0]["bytes_in"],
                    archive_bytes=runs[0]["archive_bytes"],
                    restore_s=statistics.median(times),
                    min_s=min(times),
                    max_s=max(times),
                )
            groups = dict(
                ALL=list(parts),
                WITHOUT_ENWIK9=[c for c in parts if c != "enwik9"],
                SMALL_FILES=["cldr", "cpython"],
            )
            for label, members in groups.items():
                parts[label] = {
                    field: sum(parts[c][field] for c in members)
                    for field in ("bytes_in", "archive_bytes", "restore_s")
                }
            for c, part in parts.items():
                result.append(
                    dict(
                        case=c,
                        key=k,
                        memory_mib=m,
                        **part,
                        stored_pct=100 * part["archive_bytes"] / part["bytes_in"],
                        mib_s=part["bytes_in"] / bench.M / part["restore_s"],
                    )
                )
    return result


def main():
    if not __debug__ or __version__ != "0.12.0":
        raise RuntimeError("Use ACA 0.12.0 with assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("downloads", type=Path)
    parser.add_argument(
        "--reference",
        required=True,
        type=Path,
        help="Execute trusted ACA 0.11.0 modules from this directory",
    )
    parser.add_argument("--scratch", type=Path)
    args = parser.parse_args()
    old = reference(args.reference)
    if not all(
        hasattr(k, "word_frame") and hasattr(k, "encode_words")
        for k in (rules.kernels, old.solid.rules.kernels)
    ):
        parser.error("Install both extended C modules")
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca12-") as name:
        d = Path(name)
        manifests = {c: bench.prepare(args.downloads, d, c) for c in bench.SOURCES}
        for c, k in jobs():
            print(json.dumps(pack(d, c, k, old)), flush=True)
        rows = []
        for i in ROUNDS:
            for c, k, m in schedule(i):
                r = measure(d, c, k, m, i, manifests[c], old)
                rows.append(r)
                print(json.dumps(r), flush=True)
        for c, k in jobs():
            print(json.dumps(measure(d, c, k, 512, 0, manifests[c], old)), flush=True)
        print(json.dumps(dict(summary=combine(rows))), flush=True)


if __name__ == "__main__":
    main()
