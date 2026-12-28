"""Compare full MIDI archives on the Groove corpus and all ACA 0.29 cases.

Use examples.groove_inputs for the drums and takes suites. The three
framed splits and the folder contain the same music. Keep them separate.
See docs/PUBLIC-0.30.md.
"""

import shutil
import tempfile
from dataclasses import replace
from functools import partial
from pathlib import Path

from aca import archive, rules
from aca.core import require

from . import compare_geometry as previous
from . import compare_indexes as base
from . import compare_units as driver
from . import groove_inputs, history_inputs
from .compare_edits import run_cases
from .compare_optimized import portable_reader

PRIOR = previous.CURRENT
CURRENT = ("aca30", "fast30", "deep30", "pair30")
ARCHIVE = (*[k for pair in zip(PRIOR, CURRENT, strict=True) for k in pair], *base.EXTERNAL)
SINGLE = (*ARCHIVE, *driver.direct.DIRECT)
FEATURES = (*previous.FEATURES[:-2], "midi", *previous.FEATURES[-2:])
FRESH = tuple(groove_inputs.GROUPS)
DIRECT = ("drums", *previous.DIRECT)
CASES = {**groove_inputs.GROUPS, **previous.CASES}
SUITES = tuple(CASES)
prepare_job = previous.prepare_job


def _options(case, key):
    if key not in PRIOR + CURRENT:
        raise ValueError("Expected an ACA profile")
    ref = key if key in PRIOR else key[:-2] + "29"
    result = previous.options(ref) if case is None else previous.corpus_options(case, ref)
    if key == "pair30":
        result["features"] = list(FEATURES)
    return result


def options(key):
    return _options(None, key)


def corpus_options(case, key):
    return _options(case, key)


def study(suite):
    if suite not in SUITES:
        raise ValueError("Unknown performance study")
    if suite in ("texts", "macro"):
        files = previous.study(suite).files
    else:
        # The catalog is produced after registration. Never trust a local
        # download here. prepare() validates the bytes before use.
        files = dict.fromkeys(CASES[suite])
    return base.Comparison(
        "0.30.0",
        "0.29.0",
        "aca30",
        "aca29",
        PRIOR,
        SINGLE if suite in DIRECT else ARCHIVE,
        files,
        tuple(files) if suite in ("drums",) else (),
        tuple(files),
        options,
        "midi_split",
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
        folder, case, key, 512, 0, manifest, reader, "portable30" if portable else "aca30"
    )
    require(
        not (portable and any(k.startswith("native_") for k in row["decoder_counts"])),
        "Unexpected native inverse",
    )
    return row


def validate_readers(old):
    new, prior = rules.kernels, old.solid.rules.kernels
    common = (
        "mesh_group",
        "unshifts",
        "shift_candidates",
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
        and hasattr(new, "midi_split")
        and hasattr(new, "unmidi")
        and not hasattr(prior, "unmidi")
        and prior.frame_decode is not new.frame_decode,
        "Use independent extended ACA 0.29 and 0.30 builds",
    )


def prepare(inputs, folder, case, suite):
    if suite not in SUITES or case not in CASES[suite]:
        raise ValueError("Unknown performance study case")
    if suite not in FRESH:
        return previous.prepare(inputs, folder, case, suite)
    if suite in DIRECT:
        return base.tools.prepare(inputs, folder, case, files=groove_inputs.files(suite))
    expected = groove_inputs.members(case)
    for name, (n, digest) in expected.items():
        path = inputs / name
        require(
            path.stat().st_size == n and base.tools.bench.sha(path) == digest, "Altered performance"
        )
        target = folder / case / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with path.open("rb") as src, target.open("xb") as dst:
            shutil.copyfileobj(src, dst)
    return history_inputs.prepare(folder, case, expected)


def run(folder, args, old):
    profiles = PRIOR + (CURRENT if args.portable else ())
    return run_cases(
        folder, args, old, study(args.suite), profiles, prepare, pack, prepare_job, control
    )


def main():
    args = driver.arguments(__doc__, SUITES, "0.30.0", "0.29.0")
    old = study(args.suite).load(args.reference)
    validate_readers(old)
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca30-") as scratch:
        run(Path(scratch), args, old)


if __name__ == "__main__":
    main()
