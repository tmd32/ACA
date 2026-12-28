"""Compare both readers on one byte-identical 0.19 archive per input.

This separates decoder speed from archive choices. The archive is hashed on
both sides of each timed series. File checks follow every timed operation.
"""

import argparse
import json
import tempfile
from pathlib import Path

from aca import __version__, rules
from aca.core import require

from . import compare_indexes as bench
from .compare_grids import STUDY

READERS = (STUDY.prior, STUDY.current)


def run(folder, manifests, old, mode, rounds, *, emit=None, study=STUDY, prepare=None):
    """Run each reader on one versioned protocol's prior balanced archive."""
    readers = (study.prior, study.current)
    cases = tuple(manifests)
    require(mode in ("memory", "files") and 1 <= rounds <= 25, "Invalid reader comparison")
    archives = {c: bench.path(folder, c, study.prior) for c in cases}
    hashes = {c: bench.tools.bench.sha(path) for c, path in archives.items()}
    jobs = {}
    if mode == "memory":
        make_job = prepare or bench.index_memory.prepare
        for case, manifest in manifests.items():
            for name in readers:
                jobs[case, name] = make_job(
                    folder,
                    case,
                    study.prior,
                    manifest,
                    old,
                    reader_choice=lambda _, lib, selected=name: study.reader(selected, lib),
                )
    rows = []
    for i in range(1, rounds + 1):
        for case, name in bench.schedule(i, cases, readers):
            if mode == "memory":
                row = jobs[case, name](i)
            else:
                reader, label = study.reader(name, old)
                row = bench.timed_restore(
                    folder, case, study.prior, 512, i, manifests[case], reader, label
                )
            require(
                row["key"] == study.prior and row["reader"] == name and row["verified"],
                "Reader or archive changed",
            )
            row.update(key=name, archive_key=study.prior, archive_sha256=hashes[case])
            rows.append(row)
            if emit:
                emit(row)
    require(
        all(bench.tools.bench.sha(path) == hashes[c] for c, path in archives.items()),
        "Archive changed during reader trials",
    )
    return dict(
        rounds=rounds,
        restore_runs=rows,
        summary=bench.combine(rows, cases, readers, rounds),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument(
        "--reference", type=Path, required=True, help="Trusted ACA 0.19.0 directory"
    )
    parser.add_argument("--rounds", type=int, default=9)
    parser.add_argument("--scratch", type=Path)
    args = parser.parse_args()
    if not __debug__ or not 1 <= args.rounds <= 25 or __version__ != STUDY.version:
        parser.error("Use ACA 0.20.0, assertions and 1 to 25 rounds")
    old = STUDY.load(args.reference)
    if not all(hasattr(lib, "frame_decode") for lib in (rules.kernels, old.solid.rules.kernels)):
        parser.error("Install the matching extended kernels")
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca-readers-") as tmp:
        folder = Path(tmp)
        manifests = {
            c: bench.tools.prepare(args.inputs, folder, c, files=STUDY.files) for c in STUDY.cases
        }
        for c in STUDY.cases:
            stats = bench.pack(folder, c, STUDY.prior, manifests[c], old, study=STUDY)
            print(json.dumps({"pack": stats}), flush=True)
        for mode in ("files", "memory"):

            def emit(row, section=mode):
                print(json.dumps({section: row}), flush=True)

            result = run(folder, manifests, old, mode, args.rounds, emit=emit)
            print(json.dumps({mode + "_summary": result["summary"]}), flush=True)


if __name__ == "__main__":
    main()
