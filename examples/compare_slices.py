"""Compare three second slices of Pizza & Chili sources and prior ACA 0.30 inputs.

Use examples.slice_inputs for both slices and volume. The volume contains
the same three files. See docs/PUBLIC-0.31.md for the two layouts.
"""

import shutil
import tempfile
from dataclasses import replace
from functools import partial
from pathlib import Path

from aca import archive, rules
from aca.core import require

from . import compare_groove as previous
from . import compare_indexes as base
from . import compare_units as driver
from . import history_inputs, slice_inputs
from .compare_edits import run_cases
from .compare_optimized import portable_reader

PRIOR = previous.CURRENT
CURRENT = ("aca31", "fast31", "deep31", "pair31")
ARCHIVE = (*[k for pair in zip(PRIOR, CURRENT, strict=True) for k in pair], *base.EXTERNAL)
SINGLE = (*ARCHIVE, *driver.direct.DIRECT)
FEATURES = previous.FEATURES
FRESH = tuple(slice_inputs.GROUPS)
DIRECT = ("slices", *previous.DIRECT)
CASES = {**slice_inputs.GROUPS, **previous.CASES}
SUITES = tuple(CASES)


def prepare_job(folder, case, key, items, old, tar, protocol, *, memory):
    # The ordinary memory decoder limits output to 128 MiB. Dispatch by TAR
    # length before timing. The two previous large studies already do this.
    if (
        memory
        and key in ("zstd6", "zstd22")
        and protocol.cases not in (CASES["macro"], CASES["bundle"])
        and base.tools.bench.tarpath(folder, case).stat().st_size > 128 << 20
    ):
        return driver.corpus_memory.prepare(
            folder, case, key, items, old, study=protocol, large=True
        )
    return previous.prepare_job(folder, case, key, items, old, tar, protocol, memory=memory)


def _options(case, key):
    if key not in PRIOR + CURRENT:
        raise ValueError("Expected an ACA profile")
    ref = key if key in PRIOR else key[:-2] + "30"
    result = previous.options(ref) if case is None else previous.corpus_options(case, ref)
    if key == "pair31":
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
        "0.31.0",
        "0.30.0",
        "aca31",
        "aca30",
        PRIOR,
        SINGLE if suite in DIRECT else ARCHIVE,
        files,
        tuple(files) if suite in ("slices",) else (),
        tuple(files),
        options,
        "word_order",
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
        folder, case, key, 512, 0, manifest, reader, "portable31" if portable else "aca31"
    )
    require(
        not (portable and any(k.startswith("native_") for k in row["decoder_counts"])),
        "Unexpected native inverse",
    )
    return row


def legacy_control(folder, case, key, manifest, old):
    """Check that a fresh AC26 archive can be read by the previous release."""
    if key not in CURRENT:
        raise ValueError("Expected an ACA 0.31 profile")
    return base.timed_restore(folder, case, key, 512, 0, manifest, old, "aca30")


def validate_readers(old):
    new, prior = rules.kernels, old.solid.rules.kernels
    common = (
        "midi_split",
        "unmidi",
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
        and hasattr(new, "word_order")
        and not hasattr(prior, "word_order")
        and prior.frame_decode is not new.frame_decode,
        "Use independent extended ACA 0.30 and 0.31 builds",
    )


def prepare(inputs, folder, case, suite):
    if suite not in SUITES or case not in CASES[suite]:
        raise ValueError("Unknown performance study case")
    if suite not in FRESH:
        return previous.prepare(inputs, folder, case, suite)
    if suite in DIRECT:
        return base.tools.prepare(inputs, folder, case, files=slice_inputs.files(suite))
    expected = slice_inputs.members(case)
    for name, (n, digest) in expected.items():
        path = inputs / name
        require(path.stat().st_size == n and base.tools.bench.sha(path) == digest, "Altered slice")
        target = folder / case / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with path.open("rb") as src, target.open("xb") as dst:
            shutil.copyfileobj(src, dst)
    return history_inputs.prepare(folder, case, expected)


def run(folder, args, old):
    profiles = PRIOR + (CURRENT if args.portable else ())

    def check(folder, case, key, manifest):
        if key in CURRENT:
            driver.emit(legacy_control=legacy_control(folder, case, key, manifest, old))
        return control(folder, case, key, manifest)

    return run_cases(
        folder, args, old, study(args.suite), profiles, prepare, pack, prepare_job, check
    )


def main():
    args = driver.arguments(__doc__, SUITES, "0.31.0", "0.30.0")
    old = study(args.suite).load(args.reference)
    validate_readers(old)
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca31-") as scratch:
        run(Path(scratch), args, old)


if __name__ == "__main__":
    main()
