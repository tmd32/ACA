"""Time ACA 0.31 and 0.32 readers on the same AC26 archives.

Four profiles are packed once with 0.31. Comparisons with a 0.32 suffix
refer to those exact archives. Use examples.compare_slices for the input
layouts. The extra same-archive trials repeat the balanced profile.
"""

import tempfile
from dataclasses import replace
from pathlib import Path

from aca import archive, rules
from aca.core import require

from . import compare_slices as previous
from .compare_edits import run_cases
from .compare_optimized import portable_reader
from .compare_slices import CASES, DIRECT, SUITES, base, driver, prepare

FEATURES = previous.FEATURES
PRIOR = previous.CURRENT
CURRENT = ("aca32", "fast32", "deep32", "pair32")
ARCHIVE = (*[k for pair in zip(PRIOR, CURRENT, strict=True) for k in pair], *base.EXTERNAL)
SINGLE = (*ARCHIVE, *driver.direct.DIRECT)
ALIASES = dict(zip(CURRENT, PRIOR, strict=True))


def stored(key):
    if key not in SINGLE:
        raise ValueError("Unknown archive key")
    return ALIASES.get(key, key)


def options(key):
    return previous.options(stored(key))


def corpus_options(case, key):
    return previous.corpus_options(case, stored(key))


def study(suite):
    return replace(
        previous.study(suite),
        version="0.32.0",
        reference_version="0.31.0",
        current="aca32",
        prior="aca31",
        prior_methods=PRIOR,
        methods=SINGLE if suite in DIRECT else ARCHIVE,
        options=options,
        kernel="pipeline_frame",
        holdout=(),
    )


def pack(folder, case, key, manifest, old, protocol):
    if key in CURRENT:
        raise ValueError("Use the single 0.31 archive for both readers")
    if protocol.cases == CASES["macro"]:
        from functools import partial

        protocol = replace(protocol, options=partial(corpus_options, case))
    if key in driver.direct.DIRECT:
        return driver.direct.pack(folder, case, key, manifest)
    return base.pack(folder, case, key, manifest, old, study=protocol)


def prepare_job(folder, case, key, items, old, tar, protocol, *, memory):
    if key not in protocol.methods or case not in protocol.cases:
        raise ValueError("Unknown restore job")
    if key not in CURRENT:
        return previous.prepare_job(folder, case, key, items, old, tar, protocol, memory=memory)
    # The filename belongs to the prior writer. Override only reader dispatch.
    disk = stored(key)
    run = previous.prepare_job(
        folder, case, disk, items, old, tar, replace(protocol, prior_methods=()), memory=memory
    )

    def trial(iteration):
        row = run(iteration)
        require(
            row["key"] == disk and row["reader"] == protocol.current and row["verified"],
            "Mismatched archive or reader",
        )
        return dict(row, key=key, archive_key=disk)

    return trial


def control(folder, case, key, manifest):
    if key not in PRIOR + CURRENT:
        raise ValueError("Expected an ACA profile")
    portable = key in CURRENT
    reader = portable_reader() if portable else archive
    disk = stored(key)
    row = base.timed_restore(
        folder, case, disk, 512, 0, manifest, reader, "portable32" if portable else "aca32"
    )
    require(
        not (portable and any(k.startswith("native_") for k in row["decoder_counts"])),
        "Unexpected native inverse",
    )
    return dict(row, key=key, archive_key=disk)


def validate_readers(old):
    new, prior = rules.kernels, old.solid.rules.kernels
    require(
        all(
            hasattr(mod, k)
            for mod in (new, prior)
            for k in ("word_order", "phrase_frame", "unmidi")
        )
        and hasattr(new, "pipeline_frame")
        and not hasattr(prior, "pipeline_frame")
        and prior.frame_decode is not new.frame_decode,
        "Use independent extended ACA 0.31 and 0.32 builds",
    )


def run(folder, args, old):
    profiles = PRIOR + (CURRENT if args.portable else ())
    return run_cases(
        folder,
        args,
        old,
        study(args.suite),
        profiles,
        prepare,
        pack,
        prepare_job,
        control,
        stored=stored,
    )


def main():
    args = driver.arguments(__doc__, SUITES, "0.32.0", "0.31.0")
    old = study(args.suite).load(args.reference)
    validate_readers(old)
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca32-") as scratch:
        run(Path(scratch), args, old)


if __name__ == "__main__":
    main()
