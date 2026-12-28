"""Compare 0.25 with 0.24 and external controls. Reads only prepared local inputs."""

import tempfile
from dataclasses import replace
from functools import partial
from pathlib import Path

from aca import archive, rules
from aca.core import require

from . import compare_edits as previous
from . import compare_indexes as base
from . import compare_units as driver
from . import field_inputs, field_synthetic, plane_inputs
from .compare_optimized import portable_reader

PRIOR = previous.CURRENT
CURRENT = ("aca25", "fast25", "deep25", "pair25")
ARCHIVE = (*[k for pair in zip(PRIOR, CURRENT, strict=True) for k in pair], *base.EXTERNAL)
SINGLE = (*ARCHIVE, *driver.direct.DIRECT)
FEATURES = (*previous.FEATURES[:-1], "precision", "phrases")
CASES = {
    **{k: tuple(v) for k, v in field_inputs.FIELDS.items()},
    "generated": field_synthetic.NAMES,
    "terrain": tuple(plane_inputs.case(k, "terrain") for k in plane_inputs.TILES),
    "history": previous.CASES["history"],
    "macro": previous.CASES["macro"],
}
SUITES = tuple(CASES)


def options(key):
    if key not in PRIOR + CURRENT:
        raise ValueError("Expected an ACA profile")
    opts = previous.options(key if key in PRIOR else key[:-2] + "24")
    if key == "pair25":
        opts["features"] = list(FEATURES)
    return opts


def corpus_options(case, key):
    if key not in PRIOR + CURRENT:
        raise ValueError("Expected an ACA profile")
    opts = previous.corpus_options(case, key if key in PRIOR else key[:-2] + "24")
    if key == "pair25":
        opts["features"] = list(FEATURES)
    return opts


def study(suite):
    if suite not in SUITES:
        raise ValueError("Unknown numeric suite")
    if suite in field_inputs.FIELDS:
        files = field_inputs.files(suite)
    elif suite == "generated":
        files = field_synthetic.files()
    elif suite == "terrain":
        files = plane_inputs.files(suite)
    else:
        files = previous.study(suite).files
    return base.Comparison(
        "0.25.0",
        "0.24.0",
        "aca25",
        "aca24",
        PRIOR,
        ARCHIVE if suite in ("history", "macro") else SINGLE,
        files,
        tuple(files) if suite in field_inputs.FIELDS else (),
        tuple(files),
        options,
        "precision_map",
        include_sqlite=False,
    )


def pack(folder, case, key, manifest, old, protocol):
    if key not in protocol.methods or case not in protocol.cases:
        raise ValueError("Unexpected pack request")
    if key in driver.direct.DIRECT:
        return driver.direct.pack(folder, case, key, manifest)
    if protocol.cases == CASES["macro"]:
        protocol = replace(protocol, options=partial(corpus_options, case))
    return base.pack(folder, case, key, manifest, old, study=protocol)


def control(folder, case, key, manifest):
    if key not in PRIOR + CURRENT:
        raise ValueError("Expected an ACA profile")
    portable = key in CURRENT
    reader = portable_reader() if portable else archive
    row = base.timed_restore(
        folder, case, key, 512, 0, manifest, reader, "portable25" if portable else "aca25"
    )
    require(
        not (portable and any(k.startswith("native_") for k in row["decoder_counts"])),
        "Unexpected native inverse",
    )
    return row


def validate_readers(old):
    new = rules.kernels
    prior = old.solid.rules.kernels
    features = (
        "precision_map",
        "precision_lags",
        "precision_measure",
        "precision_ans",
        "unprecision",
        "precision_split",
        "precision_fill",
    )
    require(
        all(hasattr(new, k) for k in (*features, "frame_decode", "assemble_edits"))
        and hasattr(prior, "assemble_edits")
        and hasattr(prior, "frame_decode")
        and not any(hasattr(prior, k) for k in features)
        and prior.frame_decode is not new.frame_decode,
        "Use independent extended builds for both releases",
    )


def prepare_job(folder, case, key, items, old, tar, protocol, *, memory):
    if key in driver.direct.DIRECT:
        return driver.direct.job(folder, case, key, items, memory=memory)
    return previous.prepare_job(folder, case, key, items, old, tar, protocol, memory=memory)


def prepare(inputs, folder, case, suite):
    if suite in ("history", "macro"):
        return previous.prepare(inputs, folder, case, suite)
    return base.tools.prepare(inputs, folder, case, files=study(suite).files)


def run(folder, args, old):
    profiles = PRIOR + (CURRENT if args.portable else ())
    return previous.run_cases(
        folder, args, old, study(args.suite), profiles, prepare, pack, prepare_job, control
    )


def main():
    args = driver.arguments(__doc__, SUITES, "0.25.0", "0.24.0")
    old = study(args.suite).load(args.reference)
    validate_readers(old)
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca25-") as scratch:
        run(Path(scratch), args, old)


if __name__ == "__main__":
    main()
