"""Compare ACA 0.16 SQLite models with 0.15 and complete external archives.

Use trusted installations of each version. Inputs are checked as raw files
and never opened via SQLite. Reproduction instructions are in PUBLIC-0.16.md.
"""

import argparse
import importlib
import json
import shutil
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from aca import __version__, archive, rules

from . import compare_tables as tools
from . import index_memory
from .compare_auto import _load_reader
from .compare_optimized import EXTERNAL, combine, plan_options, schedule
from .compare_performance import path, timed_restore

FILES = {
    "sakila": (
        "sakila_master.db",
        "88c91a4a1a6b61f9d3f35904c0a173c887b25e73f20c3c2fdb073818c06f4268",
    ),
    "lahman": (
        "lahman_1871-2022.sqlite",
        "d688f51113bfce19d7314f9824ea0d080c074b5d106493bfea2ac8d3bfb8d3e2",
    ),
}
CASES = ("sqlite", *FILES)
PRIMARY = ("aca15", "aca16", "legacy16", "fast16", "deep16", *EXTERNAL)


def reference(installation):
    return _load_reader(installation, "aca_reference15", "0.15.0")


def options(key):
    """Use the same deterministic SQLite proposals for every SQLite input."""
    if key not in PRIMARY or key in EXTERNAL:
        raise ValueError("Expected an ACA setting")
    opts = plan_options("sqlite", "deep14" if key == "deep16" else "aca14")
    if key == "fast16":
        opts["goal"] = "fast"
    if key == "legacy16":
        opts["features"] = ["records", "schema", "predict", "tables"]
    return opts


@dataclass(frozen=True)
class Comparison:
    """Versioned protocol shared by the SQLite and JSON benchmark drivers."""

    version: str
    reference_version: str
    current: str
    prior: str
    prior_methods: tuple
    methods: tuple
    files: dict
    holdout: tuple
    pack_order: tuple
    options: Callable
    kernel: str
    include_sqlite: bool = True

    @property
    def cases(self):
        return ("sqlite", *self.files) if self.include_sqlite else tuple(self.files)

    def reader(self, key, old):
        return (old, self.prior) if key in self.prior_methods else (archive, self.current)

    def load(self, installation):
        return _load_reader(installation, "aca_reference" + self.prior[3:], self.reference_version)


STUDY = Comparison(
    "0.16.0",
    "0.15.0",
    "aca16",
    "aca15",
    ("aca15",),
    PRIMARY,
    FILES,
    tuple(FILES),
    (*FILES, "sqlite"),
    options,
    "unranked",
)


def pack(folder, case, key, manifest, old, *, study=STUDY):
    output = path(folder, case, key)
    result = {}
    if key in EXTERNAL:
        start = time.perf_counter()
        tools.bench.packbase(folder, case, key, manifest, output)
    else:
        lib, _ = study.reader(key, old)
        plan = importlib.import_module(lib.__package__ + ".planner").plan
        paths = [folder / case]
        begin = time.perf_counter()
        policy = plan(paths, **study.options(key))
        elapsed = time.perf_counter() - begin
        if not policy["targets_met"]:
            raise ValueError("Policy did not meet targets")
        start = time.perf_counter()
        result = lib.pack(paths, output, policy, workers=4)
        result.update(
            plan_s=elapsed,
            features=policy["features"],
            sample_bytes=policy["sample_bytes"],
            sample_limit_bytes=policy["sample_limit_bytes"],
        )
    result.update(
        pack_s=time.perf_counter() - start,
        case=case,
        key=key,
        archive_bytes=output.stat().st_size,
        archive_sha256=tools.bench.sha(output),
    )
    if key not in EXTERNAL and not lib.read_archive(output)["verified"]:
        raise ValueError("New archive failed verification")
    return result


def trial(folder, case, key, iteration, manifest, old, tar, *, study=STUDY):
    if key in EXTERNAL:
        return tools.previous.once(folder, case, key, iteration, manifest, old, tar)
    reader, label = study.reader(key, old)
    return timed_restore(folder, case, key, 512, iteration, manifest, reader, label)


def control(folder, case, manifest, *, portable, study=STUDY):
    if portable:
        lib = tools.previous.portable_reader()
        reader = "portable" + study.current[3:]
        key = study.current
    else:
        lib = archive
        reader = study.current
        key = study.prior
    row = timed_restore(folder, case, key, 512, 0, manifest, lib, reader)
    if portable and any(k.startswith("native_") for k in row["decoder_counts"]):
        raise ValueError("Unexpected accelerated decoder")
    return row


def subset(rows, cases, methods, rounds):
    return combine([r for r in rows if r["case"] in cases], cases, methods, rounds)


def run_suite(study, description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "--inputs", type=Path, required=True, help="Folder containing the pinned benchmark files"
    )
    parser.add_argument(
        "--reference",
        type=Path,
        required=True,
        help=f"Trusted ACA {study.reference_version} installation",
    )
    parser.add_argument("--tar", type=Path, default=shutil.which("bsdtar") or shutil.which("tar"))
    parser.add_argument("--rounds", type=int, default=9)
    parser.add_argument("--scratch", type=Path)
    parser.add_argument(
        "--portable",
        action="store_true",
        help="Check current balanced archives using Python only",
    )
    parser.add_argument(
        "--memory-test", action="store_true", help="Time preloaded serial decoding with SHA-256"
    )
    args = parser.parse_args()
    if not __debug__ or __version__ != study.version:
        parser.error(f"Use ACA {study.version} with assertions enabled")
    if not 1 <= args.rounds <= 25 or not args.tar or not args.tar.is_file():
        parser.error("Choose 1 to 25 rounds and a trusted TAR reader with XZ and Zstd")
    old = study.load(args.reference)
    if not all(
        hasattr(k, "frame_decode") for k in (rules.kernels, old.solid.rules.kernels)
    ) or not hasattr(rules.kernels, study.kernel):
        parser.error("Use both extended native builds")

    def emit(**info):
        print(json.dumps(info, sort_keys=True), flush=True)

    with tempfile.TemporaryDirectory(dir=args.scratch, prefix=study.current + "-") as work:
        folder = Path(work)
        manifests = {
            c: tools.prepare(args.inputs, folder, c, files=study.files) for c in study.cases
        }
        identities = {}
        for case in study.pack_order:
            for key in study.methods:
                stats = pack(folder, case, key, manifests[case], old, study=study)
                emit(pack=stats)
                identities[path(folder, case, key)] = stats["archive_sha256"]
        if any(tools.bench.sha(f) != h for f, h in identities.items()):
            raise ValueError("Archive changed before timing")
        rows = []
        for iteration in range(1, args.rounds + 1):
            for case, key in schedule(iteration, study.cases, study.methods):
                row = trial(
                    folder, case, key, iteration, manifests[case], old, args.tar, study=study
                )
                emit(trial=row)
                rows.append(row)
        emit(
            summary=combine(rows, study.cases, study.methods, args.rounds),
            holdout=subset(rows, study.holdout, study.methods, args.rounds),
        )
        if args.memory_test:
            jobs = {
                (c, k): index_memory.prepare(
                    folder, c, k, manifests[c], old, reader_choice=study.reader
                )
                for c in study.cases
                for k in study.methods
            }
            memory = []
            for i in range(1, args.rounds + 1):
                for job in schedule(i, study.cases, study.methods):
                    measurement = jobs[job](i)
                    emit(memory=measurement)
                    memory.append(measurement)
            emit(
                memory_summary=combine(memory, study.cases, study.methods, args.rounds),
                memory_holdout=subset(memory, study.holdout, study.methods, args.rounds),
            )
        for case in study.cases:
            emit(control=control(folder, case, manifests[case], portable=False, study=study))
            if args.portable:
                emit(control=control(folder, case, manifests[case], portable=True, study=study))
            tools.bench.validate(folder / case, manifests[case])
        if any(tools.bench.sha(f) != h for f, h in identities.items()):
            raise ValueError("Archive changed after timing")


def main():
    run_suite(STUDY, __doc__)


if __name__ == "__main__":
    main()
