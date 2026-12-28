"""Compare ACA 0.26 with 0.25 on distribution histories and earlier controls.

Use prechecked package files as opaque bytes. This runner never calls an
installer, extracts package members or contacts a package index.
"""

import shutil
import tempfile
from dataclasses import replace
from functools import partial
from pathlib import Path

from aca import archive, rules
from aca.core import require

from . import archive_synthetic, field_synthetic, history_inputs, package_inputs, plane_inputs
from . import compare_fields as previous
from . import compare_indexes as base
from . import compare_units as driver
from .compare_edits import run_cases
from .compare_optimized import portable_reader

PRIOR = previous.CURRENT
CURRENT = ("aca26", "fast26", "deep26", "pair26")
ARCHIVE = (*[k for pair in zip(PRIOR, CURRENT, strict=True) for k in pair], *base.EXTERNAL)
SINGLE = (*ARCHIVE, *driver.direct.DIRECT)
FEATURES = (*previous.FEATURES[:-1], "deflate", "phrases")
GROUPED = package_inputs.GROUPS
FRESH = (*GROUPED, "individual")
DIRECT = ("individual", "short", "numeric")
SHORT = ("short8", "short16")
CASES = {
    **{suite: tuple(package_inputs.groups(suite)) for suite in GROUPED},
    "individual": tuple(package_inputs.singles()),
    **archive_synthetic.GROUPS,
    "short": tuple(plane_inputs.case(k, g) for g in SHORT for k in plane_inputs.cases(g)),
    "numeric": field_synthetic.NAMES,
    "history": previous.CASES["history"],
    "macro": previous.CASES["macro"],
}
SUITES = tuple(CASES)
prepare_job = previous.prepare_job


def options(key):
    if key not in PRIOR + CURRENT:
        raise ValueError("Expected an ACA profile")
    opts = previous.options(key if key in PRIOR else key[:-2] + "25")
    if key == "pair26":
        opts["features"] = list(FEATURES)
    return opts


def corpus_options(case, key):
    if key not in PRIOR + CURRENT:
        raise ValueError("Expected an ACA profile")
    opts = previous.corpus_options(case, key if key in PRIOR else key[:-2] + "25")
    if key == "pair26":
        opts["features"] = list(FEATURES)
    return opts


def study(suite):
    if suite not in SUITES:
        raise ValueError("Unknown package suite")
    if suite == "individual":
        files = {k: (row["name"], row["sha256"]) for k, row in package_inputs.singles().items()}
    elif suite == "short":
        files = {k: v for g in SHORT for k, v in plane_inputs.files(g).items()}
    elif suite == "numeric":
        files = field_synthetic.files()
    elif suite == "macro":
        files = previous.study(suite).files
    else:
        files = dict.fromkeys(CASES[suite])
    return base.Comparison(
        "0.26.0",
        "0.25.0",
        "aca26",
        "aca25",
        PRIOR,
        SINGLE if suite in DIRECT else ARCHIVE,
        files,
        tuple(files) if suite in FRESH else (),
        tuple(files),
        options,
        "deflate_tokens",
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
        folder, case, key, 512, 0, manifest, reader, "portable26" if portable else "aca26"
    )
    require(
        not (portable and any(k.startswith("native_") for k in row["decoder_counts"])),
        "Unexpected native inverse",
    )
    return row


def validate_readers(old):
    new = rules.kernels
    prior = old.solid.rules.kernels
    features = ("deflate_tokens", "undeflate")
    require(
        all(hasattr(new, k) for k in (*features, "frame_decode", "precision_map"))
        and hasattr(prior, "frame_decode")
        and hasattr(prior, "precision_map")
        and not any(hasattr(prior, k) for k in features)
        and prior.frame_decode is not new.frame_decode,
        "Use independent extended builds for both releases",
    )


def prepare(inputs, folder, case, suite):
    if suite not in SUITES or case not in CASES[suite]:
        raise ValueError("Unknown package case")
    if suite in ("history", "macro"):
        return previous.prepare(inputs, folder, case, suite)
    if suite in DIRECT:
        return base.tools.prepare(inputs, folder, case, files=study(suite).files)
    if suite in GROUPED:
        expected = package_inputs.manifests(suite)[case]
        source = inputs
    else:
        from .archive_digests import FILES

        expected = FILES[case]
        source = inputs / case
        base.tools.bench.validate(source, expected)
    for name, (n, h) in expected.items():
        path = source / name
        require(
            path.stat().st_size == n and base.tools.bench.sha(path) == h, "Altered package input"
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
    args = driver.arguments(__doc__, SUITES, "0.26.0", "0.25.0")
    old = study(args.suite).load(args.reference)
    validate_readers(old)
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca26-") as scratch:
        run(Path(scratch), args, old)


if __name__ == "__main__":
    main()
