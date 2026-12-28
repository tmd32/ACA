"""ACA 0.21 vs 0.22. Single files include direct streams with no archive overhead.

Prepare new single files using examples.unit_inputs. Old text fixtures come
from examples.text_inputs. See docs/PUBLIC-0.22.md for the large corpora.
"""

import argparse
import shutil
import tempfile
from dataclasses import replace
from functools import partial
from pathlib import Path

from aca import __version__, archive, rules

from . import compare_indexes as base
from . import compare_phrases as previous
from . import corpus_memory, same_archive, unit_inputs
from . import direct_streams as direct
from .compare_optimized import plan_options, portable_reader
from .compare_phrases import emit

PRIOR = ("aca21", "fast21", "deep21", "pair21")
CURRENT = ("aca22", "fast22", "deep22", "pair22")
ARCHIVE = (*[k for pair in zip(PRIOR, CURRENT, strict=True) for k in pair], *base.EXTERNAL)
SINGLE = (*ARCHIVE, *direct.DIRECT)
SUITES = (*unit_inputs.GROUPS, "prior", "macro")
FEATURES = (*previous.PAIR_FEATURES[:-1], "units16", "phrases")


def options(key):
    if key in PRIOR:
        return previous.options(key)
    if key not in CURRENT:
        raise ValueError("Expected an ACA profile")
    result = previous.options(key[:-2] + "21")
    if key == "pair22":
        result["features"] = list(FEATURES)
    return result


def corpus_options(case, key):
    if case not in previous.CORPORA:
        raise ValueError("Expected an existing corpus")
    policy = options(key)
    large = plan_options(case, ("aca" if key.startswith("pair") else key[:-2]) + "14")
    if "features" in policy:
        large["features"] = policy["features"]
    return large


def study(suite):
    if suite not in SUITES:
        raise ValueError("Unknown suite")
    if suite == "prior":
        files = previous.STUDY.files
    elif suite == "macro":
        files = dict.fromkeys(previous.CORPORA)
    else:
        files = unit_inputs.files(suite)
    return base.Comparison(
        "0.22.0",
        "0.21.0",
        "aca22",
        "aca21",
        PRIOR,
        ARCHIVE if suite == "macro" else SINGLE,
        files,
        tuple(files) if suite in ("utf16", "utf8") else (),
        tuple(files),
        options,
        "units16_frame",
        include_sqlite=False,
    )


def pack(folder, case, key, manifest, old, protocol):
    if key not in protocol.methods or case not in protocol.cases:
        raise ValueError("Unexpected pack request")
    if key in direct.DIRECT:
        return direct.pack(folder, case, key, manifest)
    if protocol.cases == previous.CORPORA:
        protocol = replace(protocol, options=partial(corpus_options, case))
    return base.pack(folder, case, key, manifest, old, study=protocol)


def control(folder, case, key, manifest):
    if key not in PRIOR + CURRENT:
        raise ValueError("Expected an ACA profile")
    portable = key in CURRENT
    reader = portable_reader() if portable else archive
    row = base.timed_restore(
        folder, case, key, 512, 0, manifest, reader, "portable22" if portable else "aca22"
    )
    if portable and any(k.startswith("native_") for k in row["decoder_counts"]):
        raise ValueError("Unexpected native decoder")
    return row


def prepare_job(folder, case, key, items, old, tar, protocol, *, memory):
    if key in direct.DIRECT:
        return direct.job(folder, case, key, items, memory=memory)
    if memory:
        return corpus_memory.prepare(
            folder, case, key, items, old, study=protocol, large=protocol.cases == previous.CORPORA
        )
    return lambda i: base.trial(folder, case, key, i, items, old, tar, study=protocol)


def restorations(folder, manifests, old, tar, rounds, protocol, *, memory):
    cases = tuple(manifests)
    if not cases or not set(cases) <= set(protocol.cases):
        raise ValueError("Unexpected cases")
    jobs = {
        (c, k): prepare_job(folder, c, k, items, old, tar, protocol, memory=memory)
        for c, items in manifests.items()
        for k in protocol.methods
    }
    for i in range(1, rounds + 1):
        for c, k in base.schedule(i, cases, protocol.methods):
            yield jobs[c, k](i)


def compare(folder, args, old):
    protocol = study(args.suite)
    profiles = PRIOR + (CURRENT if args.portable else ())
    run(folder, args, old, protocol, profiles, pack, control)


def run(folder, args, old, protocol, profiles, pack_case, check_case):
    """Use the same timing and verification loop for compatible studies."""
    cases = protocol.cases
    manifests = {c: base.tools.prepare(args.inputs, folder, c, files=protocol.files) for c in cases}
    hashes = {}
    for c in protocol.pack_order:
        for k in protocol.methods:
            row = pack_case(folder, c, k, manifests[c], old, protocol)
            hashes[base.path(folder, c, k)] = row["archive_sha256"]
            emit(pack=row)

    def verify():
        for c, m in manifests.items():
            base.tools.bench.validate(folder / c, m)
        if any(base.tools.bench.sha(p) != digest for p, digest in hashes.items()):
            raise ValueError("Archive changed during trial")

    verify()
    for mem in (False, True) if args.memory_test else (False,):
        rows = []
        label = "memory" if mem else "files"
        for row in restorations(
            folder, manifests, old, args.tar, args.rounds, protocol, memory=mem
        ):
            emit(**{label: row})
            rows.append(row)
        emit(mode=label, summary=base.combine(rows, cases, protocol.methods, args.rounds))
        verify()
    if args.same_archive:
        for mode in ("files", "memory"):
            result = same_archive.run(folder, manifests, old, mode, args.rounds, study=protocol)
            emit(same_archive=mode, **result)
        verify()
    for key in profiles:
        for case in cases:
            emit(control=check_case(folder, case, key, manifests[case]))
    verify()


def validate_readers(old):
    new = rules.kernels
    prior = old.solid.rules.kernels
    if not (
        all(
            hasattr(new, k)
            for k in ("units16_frame", "utf8_frame", "phrase_frame", "encode_phrases")
        )
        and hasattr(prior, "utf8_frame")
        and not hasattr(prior, "units16_frame")
        and prior.frame_decode is not new.frame_decode
    ):
        raise ValueError("Use independent extended builds for both releases")


def arguments(description, suites, version, reference):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("suite", choices=suites)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument(
        "--reference", type=Path, required=True, help=f"Trusted ACA {reference} installation"
    )
    parser.add_argument("--scratch", type=Path)
    parser.add_argument("--tar", type=Path, default=shutil.which("bsdtar") or shutil.which("tar"))
    parser.add_argument("--rounds", type=int, help="Default 5 for macro, 9 otherwise")
    parser.add_argument("--portable", action="store_true", help="Check current profiles in Python")
    parser.add_argument(
        "--memory-test", action="store_true", help="Also benchmark preloaded decoders"
    )
    parser.add_argument(
        "--same-archive",
        action="store_true",
        help=f"Compare both readers on identical {reference} Balanced inputs",
    )
    args = parser.parse_args()
    if args.rounds is None:
        args.rounds = 5 if args.suite == "macro" else 9
    if not __debug__ or __version__ != version:
        parser.error(f"Use ACA {version} with assertions enabled")
    if not 1 <= args.rounds <= 25 or not args.tar or not args.tar.is_file():
        parser.error("Select 1 to 25 rounds and a trusted TAR reader with XZ and Zstd")
    if args.suite == "macro" and args.memory_test:
        try:
            from aca_bench_zstd import decode
        except ImportError:
            parser.error("Build the standalone Zstd control as in PUBLIC-0.21.md")
        if not callable(decode):
            parser.error("Invalid Zstd control")
    return args


def main():
    args = arguments(__doc__, SUITES, "0.22.0", "0.21.0")
    old = study(args.suite).load(args.reference)
    validate_readers(old)
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca22-") as scratch:
        compare(Path(scratch), args, old)


if __name__ == "__main__":
    main()
