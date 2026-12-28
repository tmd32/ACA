"""Compare AC25 geometry on complete GLBs and the prior ACA 0.28 cases.

Use examples.geometry_inputs for models, textures and gallery. The same
seven files appear in two independent experiments. Report the folder and
individual numbers separately. See docs/PUBLIC-0.29.md.
"""

import shutil
import tempfile
from dataclasses import replace
from functools import partial
from pathlib import Path

from aca import archive, rules
from aca.core import require

from . import compare_indexes as base
from . import compare_sequences as previous
from . import compare_units as driver
from . import geometry_inputs, history_inputs
from .compare_edits import run_cases
from .compare_optimized import portable_reader

PRIOR = previous.CURRENT
CURRENT = ("aca29", "fast29", "deep29", "pair29")
ARCHIVE = (*[k for pair in zip(PRIOR, CURRENT, strict=True) for k in pair], *base.EXTERNAL)
SINGLE = (*ARCHIVE, *driver.direct.DIRECT)
FEATURES = (*previous.FEATURES[:-2], "mesh", *previous.FEATURES[-2:])
FRESH = tuple(geometry_inputs.GROUPS)
DIRECT = ("models", "textures", *previous.DIRECT)
CASES = {**geometry_inputs.GROUPS, **previous.CASES}
SUITES = tuple(CASES)
prepare_job = previous.prepare_job


def _options(case, key):
    if key not in PRIOR + CURRENT:
        raise ValueError("Expected an ACA profile")
    ref = key if key in PRIOR else key[:-2] + "28"
    result = previous.options(ref) if case is None else previous.corpus_options(case, ref)
    if key == "pair29":
        result["features"] = list(FEATURES)
    return result


def options(key):
    return _options(None, key)


def corpus_options(case, key):
    return _options(case, key)


def study(suite):
    if suite not in SUITES:
        raise ValueError("Unknown geometry study")
    if suite in ("texts", "macro"):
        files = previous.study(suite).files
    else:
        # The catalog is produced after registration. Never trust a local
        # download here. prepare() validates the bytes before use.
        files = dict.fromkeys(CASES[suite])
    return base.Comparison(
        "0.29.0",
        "0.28.0",
        "aca29",
        "aca28",
        PRIOR,
        SINGLE if suite in DIRECT else ARCHIVE,
        files,
        tuple(files) if suite in ("models", "textures") else (),
        tuple(files),
        options,
        "mesh_filter",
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
        folder, case, key, 512, 0, manifest, reader, "portable29" if portable else "aca29"
    )
    require(
        not (portable and any(k.startswith("native_") for k in row["decoder_counts"])),
        "Unexpected native inverse",
    )
    return row


def validate_readers(old):
    new, prior = rules.kernels, old.solid.rules.kernels
    common = (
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
        and hasattr(new, "mesh_filter")
        and hasattr(new, "mesh_group")
        and not hasattr(prior, "mesh_group")
        and prior.frame_decode is not new.frame_decode,
        "Use independent extended ACA 0.28 and 0.29 builds",
    )


def prepare(inputs, folder, case, suite):
    if suite not in SUITES or case not in CASES[suite]:
        raise ValueError("Unknown geometry study case")
    if suite not in FRESH:
        return previous.prepare(inputs, folder, case, suite)
    if suite in DIRECT:
        return base.tools.prepare(inputs, folder, case, files=geometry_inputs.files(suite))
    expected = geometry_inputs.members(case)
    for name, (n, digest) in expected.items():
        path = inputs / name
        require(path.stat().st_size == n and base.tools.bench.sha(path) == digest, "Altered GLB")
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
    args = driver.arguments(__doc__, SUITES, "0.29.0", "0.28.0")
    old = study(args.suite).load(args.reference)
    validate_readers(old)
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca29-") as scratch:
        run(Path(scratch), args, old)


if __name__ == "__main__":
    main()
