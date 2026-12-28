"""Compare ACA 0.27 with 0.26, including matched AC18 reader controls.

Use local files prepared by examples.prefix_inputs for prefixes or the
four-file bundle. The two suites use the same bytes and are reported
separately. For texts use examples.fetch_texts from the ACA 0.21 study.
"""

import shutil
import tempfile
from dataclasses import replace
from functools import partial
from pathlib import Path

from aca import archive, rules
from aca.core import require

from . import compare_indexes as base
from . import compare_packages as previous
from . import compare_units as driver
from . import history_inputs, prefix_inputs, text_inputs
from .compare_edits import run_cases
from .compare_optimized import portable_reader

PRIOR = previous.CURRENT
CURRENT = ("aca27", "fast27", "deep27", "pair27")
ARCHIVE = (*[k for pair in zip(PRIOR, CURRENT, strict=True) for k in pair], *base.EXTERNAL)
SINGLE = (*ARCHIVE, *driver.direct.DIRECT)
FEATURES = previous.FEATURES
FRESH = ("prefixes", "bundle")
DIRECT = ("prefixes", "texts")
CASES = {
    "prefixes": tuple(prefix_inputs.SOURCES),
    "bundle": ("collection",),
    "texts": tuple(text_inputs.FILES),
    "history": previous.CASES["history"],
    "macro": previous.CASES["macro"],
}
SUITES = tuple(CASES)


def prepare_job(folder, case, key, items, old, tar, protocol, *, memory):
    # The four-file TAR exceeds the ACA group's 128 MiB output limit.
    # Use the same standalone decoder and checksum policy as the 1 GB control.
    if memory and protocol.cases == CASES["bundle"] and key in ("zstd6", "zstd22"):
        try:
            from aca_bench_zstd import decode
        except ImportError as exc:
            raise RuntimeError("Build the standalone Zstd control as in PUBLIC-0.21.md") from exc
        return driver.corpus_memory.zstd_job(folder, case, key, items, decode)
    return previous.prepare_job(folder, case, key, items, old, tar, protocol, memory=memory)


def _profile(key):
    if key not in PRIOR + CURRENT:
        raise ValueError("Expected an ACA profile")
    return key if key in PRIOR else key[:-2] + "26"


def options(key):
    return previous.options(_profile(key))


def corpus_options(case, key):
    return previous.corpus_options(case, _profile(key))


def study(suite):
    if suite not in SUITES:
        raise ValueError("Unknown text study")
    if suite == "texts":
        files = {k: (name, h) for k, (name, _, h) in text_inputs.FILES.items()}
    elif suite == "macro":
        files = previous.study(suite).files
    else:
        files = dict.fromkeys(CASES[suite])
    return base.Comparison(
        "0.27.0",
        "0.26.0",
        "aca27",
        "aca26",
        PRIOR,
        SINGLE if suite in DIRECT else ARCHIVE,
        files,
        tuple(files) if suite == "prefixes" else (),
        tuple(files),
        options,
        "phrase_candidates",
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
        folder, case, key, 512, 0, manifest, reader, "portable27" if portable else "aca27"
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
        "encode_phrases",
        "unphrases",
        "deflate_tokens",
        "undeflate",
        "precision_map",
    )
    require(
        all(hasattr(mod, k) for mod in (new, prior) for k in common)
        and hasattr(new, "phrase_candidates")
        and not hasattr(prior, "phrase_candidates")
        and prior.frame_decode is not new.frame_decode,
        "Use independent extended ACA 0.26 and 0.27 builds",
    )


def prepare(inputs, folder, case, suite):
    if suite not in SUITES or case not in CASES[suite]:
        raise ValueError("Unknown text study case")
    if suite in ("history", "macro"):
        return previous.prepare(inputs, folder, case, suite)
    if suite in DIRECT:
        files = prefix_inputs.files() if suite == "prefixes" else study(suite).files
        return base.tools.prepare(inputs, folder, case, files=files)
    expected = {r["name"]: [r["size"], r["sha256"]] for r in prefix_inputs.manifest().values()}
    for name, (size, digest) in expected.items():
        path = inputs / name
        require(
            path.stat().st_size == size and base.tools.bench.sha(path) == digest,
            "Altered collection input",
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
    args = driver.arguments(__doc__, SUITES, "0.27.0", "0.26.0")
    old = study(args.suite).load(args.reference)
    validate_readers(old)
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca27-") as scratch:
        run(Path(scratch), args, old)


if __name__ == "__main__":
    main()
