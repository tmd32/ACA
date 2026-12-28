"""Reproduce the 0.32 worker study on four separate 50 MiB Deep archives."""

import argparse
import gc
import json
import tempfile
import time
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

from aca import archive
from aca.core import require

from . import compare_pipelines as study

bench = study.base.tools.bench
KEY = "deep31"
CASES = study.CASES["prefixes"]
READERS = ("aca31", "plain32", "aca32")
WORKERS = (1, 2, 4)
ROUNDS = 7


def schedule():
    """Rotate file, concurrency limit and reader, reversing every other round."""
    batch = [(k, c, n) for c in CASES for n in WORKERS for k in READERS]
    for i in range(1, ROUNDS + 1):
        start = (i * 5) % len(batch)
        order = batch[start:] + batch[:start]
        if not i % 2:
            order.reverse()
        for reader, case, n in order:
            yield i, reader, case, n


def trial(scratch, path, case, manifest, workers, reader, label, iteration):
    """Time staging through publication. Check the complete tree afterwards."""
    require(
        case in CASES and workers in WORKERS and label in READERS and 1 <= iteration <= ROUNDS,
        "Unexpected trial",
    )
    # In the additional control use the identical extension and scheduler,
    # with no eligible two-stage layouts. The benchmark runs jobs one at a time.
    require((reader is archive) == (label != "aca31"), "Mismatched reader")
    control = (
        patch.object(archive.solid, "_PIPE_LAYOUT", {}) if label == "plain32" else nullcontext()
    )
    with control, tempfile.TemporaryDirectory(dir=scratch, prefix="worker-") as temp:
        target = Path(temp) / "out"
        gc.collect()
        start = time.perf_counter()
        info = reader.read_archive(
            path, mode="restore", destination=target, memory_mib=512, group_workers=workers
        )
        elapsed = time.perf_counter() - start
        require(
            elapsed > 0
            and info["verified"]
            and (label == "aca32" or not info.get("pipelined_groups", 0))
            and info["solid_groups"] == info["decoded_groups"]
            and [p.name for p in target.iterdir()] == [case],
            "Incomplete extraction",
        )
        bench.validate(target / case, manifest)
        require(
            info["archive_bytes"] == path.stat().st_size
            and info["logical_bytes"] == sum(row[0] for row in manifest.values()) == 50 << 20,
            "Wrong worker input",
        )
        return dict(
            iteration=iteration,
            case=case,
            reader=label,
            workers=workers,
            archive_key=KEY,
            logical_bytes=info["logical_bytes"],
            archive_bytes=info["archive_bytes"],
            restore_s=elapsed,
            groups=info["decoded_groups"],
            in_flight=info["max_in_flight"],
            estimated_bytes=info["peak_estimated_workspace_bytes"],
            pipeline_groups=info.get("pipelined_groups", 0),
            decoder_counts=info["decoder_counts"],
            verified=True,
        )


def run(inputs, scratch, old):
    protocol = study.study("prefixes")
    manifests = {c: study.prepare(inputs, scratch, c, "prefixes") for c in CASES}
    paths = {c: study.base.path(scratch, c, KEY) for c in CASES}
    digests = {}
    for c in CASES:
        info = study.pack(scratch, c, KEY, manifests[c], old, protocol)
        digests[c] = info["archive_sha256"]
    require(digests == {c: bench.sha(paths[c]) for c in CASES}, "Archive changed before trials")
    print(json.dumps(dict(archives=digests)), flush=True)
    for i, label, c, n in schedule():
        reader = old if label == READERS[0] else archive
        row = trial(scratch, paths[c], c, manifests[c], n, reader, label, i)
        print(json.dumps(row), flush=True)
    require(digests == {c: bench.sha(paths[c]) for c in CASES}, "Archive changed during trials")
    for c in CASES:
        bench.validate(scratch / c, manifests[c])


def main():
    require(__debug__, "Run the benchmark with assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--scratch", type=Path)
    args = parser.parse_args()
    old = study.study("prefixes").load(args.reference)
    study.validate_readers(old)
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="workers32-") as tmp:
        run(args.inputs, Path(tmp), old)


if __name__ == "__main__":
    main()
