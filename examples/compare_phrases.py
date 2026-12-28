"""Compare ACA 0.20 and 0.21 on one development text and nine held-out texts.

Prepare the local files with examples.text_inputs. See PUBLIC-0.21.md.
"""

import argparse
import json
import shutil
import tempfile
from dataclasses import replace
from functools import partial
from pathlib import Path

from aca import __version__, archive, rules

from . import compare_indexes as base
from . import corpus_memory
from .compare_optimized import plan_options, portable_reader
from .text_inputs import FILES

PRIMARY = ("aca20", "aca21", "fast20", "fast21", "deep20", "deep21", "pair21", *base.EXTERNAL)
DEVELOPMENT = ("kaist",)
HOLDOUT = tuple(c for c in FILES if c not in DEVELOPMENT)
PAIR_FEATURES = (
    "records",
    "schema",
    "predict",
    "tables",
    "indexes",
    "integers",
    "values",
    "decimals",
    "grids",
    "utf8",
    "phrases",
)


def options(key):
    if key not in PRIMARY or key in base.EXTERNAL:
        raise ValueError("Expected an ACA setting")
    opts = dict(by_extension=True, optimize=True, sample_mib=3)
    if key.startswith("fast"):
        opts["goal"] = "fast"
    if key.startswith("deep"):
        opts.update(deep=True, goal="smallest")
    if key == "pair21":
        opts["features"] = list(PAIR_FEATURES)
    return opts


STUDY = base.Comparison(
    "0.21.0",
    "0.20.0",
    "aca21",
    "aca20",
    ("aca20", "fast20", "deep20"),
    PRIMARY,
    {case: (name, digest) for case, (name, _, digest) in FILES.items()},
    HOLDOUT,
    (*HOLDOUT, *DEVELOPMENT),
    options,
    "phrase_frame",
    include_sqlite=False,
)


# All five of these were used in earlier benchmark and development runs.
CORPORA = ("enwik9", "silesia", "sqlite", "cpython", "cldr")


def corpus_options(case, key):
    if case not in CORPORA or key not in PRIMARY or key in base.EXTERNAL:
        raise ValueError("Invalid corpus or method")
    profile = "aca" if key == "pair21" else key[:-2]
    opts = plan_options(case, profile + "14")
    if key == "pair21":
        opts["features"] = list(PAIR_FEATURES)
    return opts


def restorations(folder, manifests, old, tar, rounds, *, memory, large):
    cases = tuple(manifests)
    if memory:
        jobs = {
            (c, k): corpus_memory.prepare(folder, c, k, manifests[c], old, study=STUDY, large=large)
            for c in cases
            for k in PRIMARY
        }
    for i in range(1, rounds + 1):
        for c, k in base.schedule(i, cases, PRIMARY):
            if memory:
                yield jobs[c, k](i)
            else:
                yield base.trial(folder, c, k, i, manifests[c], old, tar, study=STUDY)


def control(folder, case, manifest, key):
    """Read every prior profile in the new reader, or a new archive in Python."""
    if key not in PRIMARY or key in base.EXTERNAL:
        raise ValueError("Expected an ACA archive")
    portable = key not in STUDY.prior_methods
    reader = portable_reader() if portable else archive
    label = "portable21" if portable else "aca21"
    row = base.timed_restore(folder, case, key, 512, 0, manifest, reader, label)
    if portable and any(k.startswith("native_") for k in row["decoder_counts"]):
        raise ValueError("Unexpected native decoder during portable control")
    return row


def emit(**kwargs):
    print(json.dumps(kwargs, sort_keys=True), flush=True)


def compare(folder, args, old):
    large = args.corpora
    cases = CORPORA if large else STUDY.cases
    manifests = {c: base.tools.prepare(args.inputs, folder, c, files=STUDY.files) for c in cases}
    identities = {}
    for case in cases if large else STUDY.pack_order:
        per_case = replace(STUDY, options=partial(corpus_options, case)) if large else STUDY
        for key in PRIMARY:
            r = base.pack(folder, case, key, manifests[case], old, study=per_case)
            identities[base.path(folder, case, key)] = r["archive_sha256"]
            emit(pack=r)

    def verify():
        for c, m in manifests.items():
            base.tools.bench.validate(folder / c, m)
        if any(base.tools.bench.sha(f) != digest for f, digest in identities.items()):
            raise ValueError("Benchmark archive changed")

    verify()
    for memory in (False, True) if args.memory_test else (False,):
        rows = []
        label = "memory" if memory else "files"
        for row in restorations(
            folder, manifests, old, args.tar, args.rounds, memory=memory, large=large
        ):
            emit(**{label: row})
            rows.append(row)
        results = {"summary": base.combine(rows, cases, PRIMARY, args.rounds)}
        if not large:
            results["holdout"] = base.subset(rows, HOLDOUT, PRIMARY, args.rounds)
        emit(mode=label, **results)
        verify()
    for key in PRIMARY:
        if key in STUDY.prior_methods or (args.portable and key not in base.EXTERNAL):
            for c in cases:
                emit(control=control(folder, c, manifests[c], key))
    verify()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True, help="Trusted ACA 0.20.0 install")
    parser.add_argument("--scratch", type=Path)
    parser.add_argument("--tar", type=Path, default=shutil.which("bsdtar") or shutil.which("tar"))
    parser.add_argument("--corpora", action="store_true", help="Use the five 0.14 datasets")
    parser.add_argument("--rounds", type=int, help="Defaults to 5 for --corpora, 9 for text")
    parser.add_argument(
        "--portable", action="store_true", help="Check all current archives in Python"
    )
    parser.add_argument("--memory-test", action="store_true", help="Also time preloaded decoders")
    args = parser.parse_args()
    if args.rounds is None:
        args.rounds = 5 if args.corpora else 9
    if not __debug__ or __version__ != STUDY.version:
        parser.error(f"Use ACA {STUDY.version} with assertions enabled")
    if not 1 <= args.rounds <= 25 or not args.tar or not args.tar.is_file():
        parser.error("Select 1 to 25 rounds and a trusted TAR reader with XZ and Zstd")
    if args.corpora and args.memory_test:
        try:
            from aca_bench_zstd import decode
        except ImportError:
            parser.error("Build the standalone Zstd control as shown in PUBLIC-0.21.md")
        if not callable(decode):
            parser.error("Invalid Zstd control")
    old = STUDY.load(args.reference)
    if not all(
        hasattr(rules.kernels, k) for k in ("phrase_frame", "utf8_frame", "encode_phrases")
    ) or not hasattr(old.solid.rules.kernels, "frame_decode"):
        parser.error("Use both extended native builds")
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca21-") as scratch:
        compare(Path(scratch), args, old)


if __name__ == "__main__":
    main()
