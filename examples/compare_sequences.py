"""Compare AC24 with ACA 0.27 and raw/archived controls.

Use examples.sequence_inputs for the pitch, velocity, MIDI and generated
suites. Prepare all raw views separately from compression and report each
suite separately. Prior data use the ACA 0.27 preparation commands.
"""

import tempfile
from dataclasses import replace
from functools import partial
from pathlib import Path

from aca import archive, rules
from aca.core import require

from . import compare_indexes as base
from . import compare_prefixes as previous
from . import compare_units as driver
from . import sequence_inputs
from .compare_edits import run_cases
from .compare_optimized import portable_reader

PRIOR = previous.CURRENT
CURRENT = ("aca28", "fast28", "deep28", "pair28")
ARCHIVE = (*[k for pair in zip(PRIOR, CURRENT, strict=True) for k in pair], *base.EXTERNAL)
SINGLE = (*ARCHIVE, *driver.direct.DIRECT)
FEATURES = (*previous.FEATURES, "shifts")
FRESH = tuple(sequence_inputs.GROUPS)
DIRECT = (*FRESH, *previous.DIRECT)
CASES = {**sequence_inputs.GROUPS, **previous.CASES}
SUITES = tuple(CASES)
prepare_job = previous.prepare_job


def _options(case, key):
    if key not in PRIOR + CURRENT:
        raise ValueError("Expected an ACA profile")
    ref = key if key in PRIOR else key[:-2] + "27"
    result = previous.options(ref) if case is None else previous.corpus_options(case, ref)
    if key == "pair28":
        result["features"] = list(FEATURES)
    return result


def options(key):
    return _options(None, key)


def corpus_options(case, key):
    return _options(case, key)


def study(suite):
    if suite not in SUITES:
        raise ValueError("Unknown sequence study")
    if suite in ("texts", "macro"):
        files = previous.study(suite).files
    else:
        # The catalog is produced after registration. Never trust a local
        # download here. prepare() validates the bytes before use.
        files = dict.fromkeys(CASES[suite])
    return base.Comparison(
        "0.28.0",
        "0.27.0",
        "aca28",
        "aca27",
        PRIOR,
        SINGLE if suite in DIRECT else ARCHIVE,
        files,
        tuple(files) if suite in sequence_inputs.VIEWS else (),
        tuple(files),
        options,
        "shift_candidates",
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
        folder, case, key, 512, 0, manifest, reader, "portable28" if portable else "aca28"
    )
    require(
        not (portable and any(k.startswith("native_") for k in row["decoder_counts"])),
        "Unexpected native inverse",
    )
    return row


def validate_readers(old):
    new, prior = rules.kernels, old.solid.rules.kernels
    common = (
        "frame_decode",
        "phrase_candidates",
        "encode_phrases",
        "unphrases",
        "deflate_tokens",
        "undeflate",
        "precision_map",
    )
    require(
        all(hasattr(mod, k) for mod in (new, prior) for k in common)
        and hasattr(new, "shift_candidates")
        and hasattr(new, "unshifts")
        and not hasattr(prior, "unshifts")
        and prior.frame_decode is not new.frame_decode,
        "Use independent extended ACA 0.27 and 0.28 builds",
    )


def prepare(inputs, folder, case, suite):
    if suite not in SUITES or case not in CASES[suite]:
        raise ValueError("Unknown sequence study case")
    if suite in FRESH:
        return base.tools.prepare(inputs, folder, case, files=sequence_inputs.files(suite))
    return previous.prepare(inputs, folder, case, suite)


def run(folder, args, old):
    profiles = PRIOR + (CURRENT if args.portable else ())
    return run_cases(
        folder, args, old, study(args.suite), profiles, prepare, pack, prepare_job, control
    )


def main():
    args = driver.arguments(__doc__, SUITES, "0.28.0", "0.27.0")
    old = study(args.suite).load(args.reference)
    validate_readers(old)
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca28-") as scratch:
        run(Path(scratch), args, old)


if __name__ == "__main__":
    main()
