"""Time member restores on archives from an independently installed ACA 0.31 writer.

Each round includes a full verification with each reader. The receipt is kept
in memory, independently of the archive. Validate every result against source
bytes. No network access is used.
"""

import argparse
import gc
import json
import statistics
import tempfile
import time
from collections import defaultdict
from pathlib import Path, PurePosixPath

from aca import __version__, archive, rules
from aca.core import parts, require

from . import compare_pipelines as previous
from . import public_bench as bench
from .compare_auto import _load_reader
from .compare_optimized import manifest_digest

GROUPS = {
    "volume": ("library",),
    "bundle": ("collection",),
    "macro": ("silesia", "sqlite", "cpython", "cldr"),
    "gallery": ("combined",),
    "takes": ("sessions",),
}
CASES = {case: group for group, names in GROUPS.items() for case in names}
PROFILES = ("deep31", "fast31")
CHECKS = ("verify32", "verify33")
READERS = ("full32", "full33", "member33")
ROUNDS = 7
OPTIONS = dict(group_workers=4, memory_mib=512, decoder="auto")


def reference(path):
    old = _load_reader(path, "aca_reference32", "0.32.0")
    require(
        __debug__
        and __version__ == "0.33.0"
        and hasattr(rules.kernels, "pipeline_frame")
        and hasattr(old.solid.rules.kernels, "pipeline_frame")
        and old.solid.rules.kernels.frame_decode is not rules.kernels.frame_decode,
        "Use separate 0.32 and 0.33 extended readers with assertions enabled",
    )
    return old


def targets(manifest):
    """Use byte size and relative paths only. Never select by measured throughput."""
    require(bool(manifest), "Empty inventory")
    records = sorted((v[0], name) for name, v in manifest.items())
    for _, name in records:
        parts(name)
    if len(records) <= 12:
        return {name: {name: manifest[name]} for _, name in records}
    positive = [pair for pair in records if pair[0]]
    require(len(positive) >= 3, "Too few nonempty files")
    chosen = {positive[i][1] for i in (0, len(positive) // 2, -1)}
    out = {name: {name: manifest[name]} for name in sorted(chosen)}
    subsets = defaultdict(list)
    for name in manifest:
        for root in PurePosixPath(name).parents:
            if root != PurePosixPath("."):
                subsets[str(root)].append(name)
    valid = [
        (-sum(manifest[n][0] for n in names), root)
        for root, names in subsets.items()
        if 2 <= len(names) < len(manifest)
    ]
    if valid:
        _, root = min(valid)
        out[root] = {n: manifest[n] for n in subsets[root]}
    return out


def schedule(names, rounds):
    """Rotate target order. Alternate and rotate reader order on identical bytes."""
    require(type(rounds) is int and 1 <= rounds <= 25 and names, "Invalid schedule")
    names = tuple(names)
    for i in range(1, rounds + 1):
        for key in CHECKS if i % 2 else reversed(CHECKS):
            yield i, key, None
        at = i % len(names)
        seq = names[at:] + names[:at]
        for j, name in enumerate(seq if i % 2 else reversed(seq)):
            at = (i + j) % len(READERS)
            order = READERS[at:] + READERS[:at]
            for key in order if (i + j) % 2 else reversed(order):
                yield i, key, name


def measure(scratch, path, case, profile, manifest, old, *, rounds=ROUNDS, emit=None):
    """Use one physical archive for both readers and every target in this case."""
    require(__debug__ and case in CASES and profile in PROFILES, "Unknown case or settings")
    sets = targets(manifest)
    size = path.stat().st_size
    before = bench.sha(path)
    checked = archive.read_archive(path, **OPTIONS)
    require(
        checked["verified"]
        and checked["archive_verified"]
        and checked["logical_bytes"] == sum(t[0] for t in manifest.values())
        and checked["files"] == len(manifest)
        and checked["archive_bytes"] == size,
        "Source inventory mismatch",
    )
    receipt = checked["member_receipt"]
    root = checked["stream_sha256"]
    total = checked["solid_groups"]
    rows = []
    for i, key, name in schedule(sets, rounds):
        reader = old if key.endswith("32") else archive
        short = key == "member33"
        with tempfile.TemporaryDirectory(dir=scratch, prefix="member-") as folder:
            args = dict(OPTIONS)
            if name is not None:
                out = Path(folder) / "restored"
                want = {case + "/" + p: v for p, v in sets[name].items()}
                want_bytes = sum(n for n, h in want.values())
                args.update(
                    mode="restore", destination=out, member=case + "/" + name, max_bytes=want_bytes
                )
                if short:
                    args["receipt"] = receipt
            gc.collect()
            start = time.perf_counter_ns()
            result = reader.read_archive(path, **args)
            elapsed = time.perf_counter_ns() - start
            require(
                elapsed > 0
                and result["solid_groups"] == total
                and result["archive_bytes"] == size
                and result["logical_bytes"] == checked["logical_bytes"]
                and result["verified"] is (not short)
                and result["stream_sha256"] == (None if short else root),
                "Wrong verification scope",
            )
            if key.endswith("33"):
                require(
                    result["selected_verified"] is True
                    and result["archive_verified"] is (not short)
                    and result["verification_scope"] == ("member" if short else "archive")
                    and result["decoded_groups"] + result["skipped_groups"] == total,
                    "Wrong receipt result",
                )
            if name is not None:
                bench.validate(out, want)
                require(result["selected_bytes"] == want_bytes, "Wrong member size")
            elif key == "verify33":
                require(receipt == result["member_receipt"], "Receipt changed during measurement")
            require(
                result["decoded_groups"] <= total if short else result["decoded_groups"] == total,
                "Invalid group result",
            )
            row = dict(
                iteration=i,
                mode=key,
                target=name,
                ns=elapsed,
                groups=result["decoded_groups"],
                decoded=result["decoded_bytes"],
                payload=result.get("group_payload_bytes", checked["group_payload_bytes"]),
                archive_verified=result["verified"],
                source_checked=name is not None,
                max_workspace=result["peak_estimated_workspace_bytes"],
            )
            rows.append(row)
            if emit:
                emit(row)
    require(before == bench.sha(path), "Archive changed during measurement")
    return dict(
        profile=profile,
        case=case,
        archive_sha256=before,
        archive_bytes=size,
        input_bytes=checked["logical_bytes"],
        groups=total,
        payload=checked["group_payload_bytes"],
        unique_bytes=checked["decoded_bytes"],
        manifest_sha256=manifest_digest(manifest),
        files=len(manifest),
        rounds=rounds,
        targets={
            p: dict(files=len(m), bytes=sum(n for n, _ in m.values()), sha256=manifest_digest(m))
            for p, m in sets.items()
        },
        rows=rows,
    )


def summarize(data):
    """Rebuild medians and all payload counts from complete ordered observations."""
    rows = data["rows"]
    require(data["case"] in CASES and data["profile"] in PROFILES, "Unexpected study")
    expected = list(schedule(data["targets"], data["rounds"]))
    require(
        [(r["iteration"], r["mode"], r["target"]) for r in rows] == expected,
        "Incorrect trial order",
    )
    timing = defaultdict(list)
    counters = {}
    for row in rows:
        key, name = row["mode"], row["target"]
        is_short = key == "member33"
        require(
            type(row["ns"]) is int
            and row["ns"] > 0
            and row["source_checked"] is (name is not None)
            and row["archive_verified"] is (not is_short),
            "Invalid measurement",
        )
        for tag, ref in (("groups", "groups"), ("decoded", "unique_bytes"), ("payload", "payload")):
            value = row[tag]
            require(
                type(value) is int and 0 <= value <= data[ref] and (is_short or value == data[ref]),
                "Bad group count",
            )
        if is_short:
            count = tuple(row[t] for t in ("groups", "decoded", "payload"))
            require(counters.setdefault(name, count) == count, "Variable group set")
        timing[key, name].append(row["ns"])

    def median(key, name=None):
        return statistics.median(timing[key, name])

    times = {k: median(k) for k in CHECKS}
    members = {}
    for name in data["targets"]:
        a, b, c = (median(k, name) for k in READERS)
        g, n, p = counters[name]
        members[name] = dict(
            full32_ns=a, full33_ns=b, member33_ns=c, groups=g, decoded=n, payload=p
        )
    return dict(verification_ns=times, members=members)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--case", choices=tuple(CASES), required=True)
    parser.add_argument("--writer", type=Path, required=True, help="Trusted ACA 0.31 installation")
    parser.add_argument(
        "--reference", type=Path, required=True, help="Trusted ACA 0.32 installation"
    )
    parser.add_argument("--scratch", type=Path)
    args = parser.parse_args()
    old = reference(args.reference)
    case = args.case
    suite = CASES[case]
    protocol = previous.study(suite)
    writer = protocol.load(args.writer)
    previous.validate_readers(writer)
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="member33-") as folder:
        scratch = Path(folder)
        manifest = previous.prepare(args.inputs, scratch, case, suite)
        for profile in PROFILES:
            item = previous.pack(scratch, case, profile, manifest, writer, protocol)
            path = previous.base.path(scratch, case, profile)
            require(bench.sha(path) == item["archive_sha256"], "Archive identity changed")
            result = measure(scratch, path, case, profile, manifest, old)
            result["summary"] = summarize(result)
            print(json.dumps(result, allow_nan=False), flush=True)
        bench.validate(scratch / case, manifest)


if __name__ == "__main__":
    main()
