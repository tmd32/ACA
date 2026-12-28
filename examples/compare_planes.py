"""Compare 0.23 with 0.22, TAR controls and complete direct single-file streams.

Use examples.plane_inputs for terrain and short texts, examples.unit_inputs
for 16-bit, UTF-8 and arrays, then the older corpora as in PUBLIC-0.23.md.
"""

import tempfile
from dataclasses import replace
from functools import partial
from pathlib import Path

from aca import archive, rules

from . import compare_indexes as base
from . import compare_phrases as texts
from . import compare_units as previous
from . import plane_inputs
from .compare_optimized import portable_reader

PRIOR = previous.CURRENT
CURRENT = ("aca23", "fast23", "deep23", "pair23")
ARCHIVE = (*[k for pair in zip(PRIOR, CURRENT, strict=True) for k in pair], *base.EXTERNAL)
SINGLE = (*ARCHIVE, *previous.direct.DIRECT)
SUITES = (*plane_inputs.GROUPS, *previous.SUITES)
FEATURES = (*previous.FEATURES[:-1], "surfaces", "alphabets", "phrases")
prepare_job = previous.prepare_job


def options(key):
    if key in PRIOR:
        return previous.options(key)
    if key not in CURRENT:
        raise ValueError("Expected an ACA profile")
    opts = previous.options(key[:-2] + "22")
    if key == "pair23":
        opts["features"] = list(FEATURES)
    return opts


def corpus_options(case, key):
    if key in PRIOR:
        return previous.corpus_options(case, key)
    if key not in CURRENT:
        raise ValueError("Expected an ACA profile")
    opts = previous.corpus_options(case, key[:-2] + "22")
    if key == "pair23":
        opts["features"] = list(FEATURES)
    return opts


def study(suite):
    if suite in plane_inputs.GROUPS:
        files = plane_inputs.files(suite)
        holdout = tuple(files)
    else:
        files = previous.study(suite).files
        holdout = ()
    return base.Comparison(
        "0.23.0",
        "0.22.0",
        "aca23",
        "aca22",
        PRIOR,
        ARCHIVE if suite == "macro" else SINGLE,
        files,
        holdout,
        tuple(files),
        options,
        "alphabet_frame",
        include_sqlite=False,
    )


def pack(folder, case, key, manifest, old, protocol):
    if protocol.cases != texts.CORPORA:
        return previous.pack(folder, case, key, manifest, old, protocol)
    if key not in protocol.methods or case not in protocol.cases:
        raise ValueError("Unexpected pack request")
    macro = replace(protocol, options=partial(corpus_options, case))
    return base.pack(folder, case, key, manifest, old, study=macro)


def control(folder, case, key, manifest):
    if key not in PRIOR + CURRENT:
        raise ValueError("Expected an ACA profile")
    portable = key in CURRENT
    reader = portable_reader() if portable else archive
    row = base.timed_restore(
        folder, case, key, 512, 0, manifest, reader, "portable23" if portable else "aca23"
    )
    if portable and any(k.startswith("native_") for k in row["decoder_counts"]):
        raise ValueError("Unexpected native decoder")
    return row


def validate_readers(old):
    new = rules.kernels
    prior = old.solid.rules.kernels
    features = ("alphabet_frame", "remap_ranks", "encode_ranked", "unsurface", "encode_surface")
    if not (
        all(hasattr(new, k) for k in (*features, "units16_frame", "phrase_frame", "frame_decode"))
        and hasattr(prior, "units16_frame")
        and hasattr(prior, "frame_decode")
        and not any(hasattr(prior, k) for k in features)
        and prior.frame_decode is not new.frame_decode
    ):
        raise ValueError("Use independent extended builds for both releases")


def main():
    args = previous.arguments(__doc__, SUITES, "0.23.0", "0.22.0")
    protocol = study(args.suite)
    old = protocol.load(args.reference)
    validate_readers(old)
    profiles = PRIOR + (CURRENT if args.portable else ())
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca23-") as scratch:
        previous.run(Path(scratch), args, old, protocol, profiles, pack, control)


if __name__ == "__main__":
    main()
