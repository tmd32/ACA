"""ACA 0.13. Compare the AC10 features with matching compact controls."""

import argparse
import copy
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

VERSIONS = ("aca12", "aca13")
ROUNDS = range(1, 6)
CASES = tuple(bench.SOURCES)
EXTRA = ("schema", "predict")


def reference(root):
    return compare_auto._load_reader(root, "aca_reference12", "0.12.0")


def schedule(i):
    cases = list(CASES)
    random.Random(13000 + i).shuffle(cases)
    for c in cases:
        for k in VERSIONS[:: -1 if (CASES.index(c) + i) % 2 else 1]:
            yield c, k


def combine(rows):
    assert [(r["iteration"], r["case"], r["key"]) for r in rows] == [
        (i, c, k) for i in ROUNDS for c, k in schedule(i)
    ]
    assert all(r["restore_s"] > 0 and r["verified"] and r["reader"] == r["key"] for r in rows)
    results = []
    for k in VERSIONS:
        items = {}
        for c in CASES:
            group = [r for r in rows if (r["case"], r["key"]) == (c, k)]
            assert len({(r["archive_bytes"], r["bytes_in"]) for r in group}) == 1
            times = [r["restore_s"] for r in group]
            items[c] = dict(
                bytes_in=group[0]["bytes_in"],
                archive_bytes=group[0]["archive_bytes"],
                restore_s=statistics.median(times),
                min_s=min(times),
                max_s=max(times),
            )
        for title, cs in (("ALL", CASES), ("WITHOUT_ENWIK9", CASES[1:])):
            items[title] = {
                key: sum(items[c][key] for c in cs)
                for key in ("bytes_in", "archive_bytes", "restore_s")
            }
        for c, row in items.items():
            results.append(
                dict(
                    case=c,
                    key=k,
                    **row,
                    mib_s=row["bytes_in"] / bench.M / row["restore_s"],
                    stored_pct=100 * row["archive_bytes"] / row["bytes_in"],
                )
            )
    return results


def fixture(root, c):
    """Synthetic stress cases. Never pool their results with the five public corpora."""
    root.mkdir()
    rng = random.Random(67109)
    if c == "schema":
        for batch in range(8):
            rows = []
            for i in range(4096):
                j = batch * 4096 + i
                measurement = rng.randrange(500000)
                sensor = rng.randrange(1 << 32)
                status = ("high", "low", "ok")[j % 3]
                rows.append(
                    f'{{"measurement":{measurement}, "sensor_tag":"{sensor:08x}", "status":"{status}", '
                    f'"sequence":{j}, "elapsed_ms":{20 + j % 384}, "version":3, "unit":"mV"}}'
                )
            (root / f"series-{batch}.json").write_text(
                "[\n" + ",\n".join(rows) + "\n]", encoding="ascii", newline="\n"
            )
    elif c == "predict":
        # The first 64-file ordering batch always starts with the basis.
        # The 65th member is beyond 128 MiB and in a separate group.
        basis = rng.randbytes(768 * 1024)
        (root / "000.bin").write_bytes(basis)
        for i in range(1, 64):
            with (root / f"{i:03}.bin").open("xb") as f:
                for _ in range(5 if i == 1 else 2):
                    f.write(rng.randbytes(16384) * 64)
        target = bytearray(basis)
        for pos in (12, 13):
            target[pos::32] = rng.randbytes(len(target) // 32)
        (root / "064.bin").write_bytes(target)
    else:
        raise ValueError(c)
    return {p.name: [p.stat().st_size, bench.sha(p)] for p in root.iterdir()}


def ablation(d, c):
    manifest = fixture(d / c, c)
    # Freeze the plan for both passes. Disable CDC here to isolate structural prediction.
    src = [d / c]
    policy = planner.plan(
        src,
        features=[c],
        sample_mib=1,
        cdc=False,
        file_frames=c == "predict",
        group_mib=8,
        goal="balanced",
    )
    control = copy.deepcopy(policy)
    control["features"] = []
    for route in control["routes"].values():
        route.pop("template", None)
        route.pop("page_bytes", None)
    packs = {}
    for key, plan in (("off", control), ("on", policy)):
        planner.check_plan(plan)
        t = time.perf_counter()
        result = archive.pack(src, path(d, c, key), plan, workers=4)
        packs[key] = {
            field: result[field]
            for field in (
                "archive_bytes",
                "logical_bytes",
                "chosen_codecs",
                "template_trials",
                "predictions",
                "solid_groups",
                "exact_shared_bytes",
            )
        }
        packs[key]["pack_s"] = time.perf_counter() - t
    runs = []
    for i in ROUNDS:
        for key in ("off", "on") if i % 2 else ("on", "off"):
            runs.append(timed_restore(d, c, key, 512, i, manifest, archive, "aca13"))
    if c == "predict":
        subset = d / "selected"
        r = archive.read_archive(
            path(d, c, "on"), mode="restore", member="predict/064.bin", destination=subset
        )
        assert r["verified"] and r["predicted_blocks"] > 0
        bench.validate(subset / c, {"064.bin": manifest["064.bin"]})
    return dict(
        case=c,
        files=len(manifest),
        packs=packs,
        restore_runs=runs,
        subset_verified=c == "predict",
        features=policy["features"],
    )


def main():
    if not __debug__ or __version__ != "0.13.0":
        raise RuntimeError("Use ACA 0.13.0 with assertions enabled")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--downloads", type=Path)
    p.add_argument("--reference", type=Path, help="Trusted ACA 0.12.0 installation")
    p.add_argument("--scratch", type=Path)
    args = p.parse_args()
    if bool(args.downloads) != bool(args.reference):
        p.error("Specify both --downloads and --reference for the public comparison")
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca13-") as directory:
        d = Path(directory)
        if args.downloads:
            old = reference(args.reference)
            if not (
                hasattr(rules.kernels, "untemplate")
                and hasattr(old.solid.rules.kernels, "word_frame")
            ):
                p.error("Use both extended C modules")
            manifests = {c: bench.prepare(args.downloads, d, c) for c in CASES}
            for key in VERSIONS:
                lib = old if key == "aca12" else archive
                plan = (
                    sys.modules[old.__package__ + ".planner"].plan if lib is old else planner.plan
                )
                for c in ("sqlite", "cldr", "cpython", "silesia", "enwik9"):
                    src = [d / c]
                    opts = dict(structural=True) if lib is archive else {}
                    policy = plan(
                        src,
                        by_extension=True,
                        evolve=3,
                        sample_mib=3,
                        auto=True,
                        compact=True,
                        propose=functools.partial(bench.advise, c),
                        **opts,
                    )
                    r = lib.pack(src, path(d, c, key), policy, workers=4)
                    print(json.dumps(dict(case=c, key=key, pack=r)), flush=True)
            rows = []
            for i in ROUNDS:
                for c, k in schedule(i):
                    lib = old if k == "aca12" else archive
                    r = timed_restore(d, c, k, 512, i, manifests[c], lib, k)
                    rows.append(r)
                    print(json.dumps(r), flush=True)
            for c in CASES:
                print(
                    json.dumps(
                        timed_restore(d, c, "aca12", 512, 0, manifests[c], archive, "aca13")
                    ),
                    flush=True,
                )
            print(json.dumps(dict(summary=combine(rows))), flush=True)
        for c in EXTRA:
            print(json.dumps(ablation(d, c)), flush=True)


if __name__ == "__main__":
    main()
