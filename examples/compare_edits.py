"""ACA 0.24 cross-file version comparison. This command never downloads inputs."""

import shutil
import tempfile
from dataclasses import replace
from functools import partial
from pathlib import Path

from aca import archive, rules
from aca.core import require

from . import compare_indexes as base
from . import compare_planes as previous
from . import compare_units as driver
from . import edit_memory, history_inputs, history_synthetic, same_archive
from .compare_optimized import portable_reader

PRIOR = previous.CURRENT
CURRENT = ("aca24", "fast24", "deep24", "pair24")
ARCHIVE = (*[k for pair in zip(PRIOR, CURRENT, strict=True) for k in pair], *base.EXTERNAL)
FEATURES = (*previous.FEATURES[:-1], "edits", "phrases")
SUITES = ("history", "frames", "generated", "macro")
CASES = {
    "history": history_inputs.PUBLIC,
    "frames": history_inputs.PUBLIC,
    "generated": history_synthetic.NAMES,
    "macro": previous.texts.CORPORA,
}


def options(key, *, closed=False):
    if key not in PRIOR + CURRENT:
        raise ValueError("Unknown ACA profile")
    opts = previous.options(key if key in PRIOR else key[:-2] + "23")
    if key == "pair24":
        opts["features"] = list(FEATURES)
    if closed:
        opts["file_frames"] = True
    return opts


def corpus_options(case, key):
    if key not in PRIOR + CURRENT:
        raise ValueError("Unknown corpus profile")
    opts = previous.corpus_options(case, key if key in PRIOR else key[:-2] + "23")
    if key == "pair24":
        opts["features"] = list(FEATURES)
    return opts


def study(suite):
    if suite not in SUITES:
        raise ValueError("Unknown version suite")
    items = tuple(CASES[suite])
    return base.Comparison(
        "0.24.0",
        "0.23.0",
        "aca24",
        "aca23",
        PRIOR,
        ARCHIVE,
        dict.fromkeys(items),
        items if suite == "history" else (),
        items,
        partial(options, closed=suite == "frames"),
        "assemble_edits",
        include_sqlite=False,
    )


def pack(folder, case, key, manifest, old, protocol):
    if key not in protocol.methods or case not in protocol.cases:
        raise ValueError("Unexpected pack request")
    if protocol.cases == CASES["macro"]:
        protocol = replace(protocol, options=partial(corpus_options, case))
    return base.pack(folder, case, key, manifest, old, study=protocol)


def control(folder, case, key, manifest):
    if key not in PRIOR + CURRENT:
        raise ValueError("Expected an ACA profile")
    portable = key in CURRENT
    reader = portable_reader() if portable else archive
    row = base.timed_restore(
        folder, case, key, 512, 0, manifest, reader, "portable24" if portable else "aca24"
    )
    require(
        not (portable and any(k.startswith("native_") for k in row["decoder_counts"])),
        "Unexpected native inverse",
    )
    return row


def validate_readers(old):
    new = rules.kernels
    prior = old.solid.rules.kernels
    features = ("edit_anchors", "edit_sparse", "edit_bytes", "apply_edit", "assemble_edits")
    require(
        all(hasattr(new, k) for k in (*features, "frame_decode", "encode_surface"))
        and hasattr(prior, "unsurface")
        and hasattr(prior, "frame_decode")
        and not any(hasattr(prior, k) for k in features)
        and prior.frame_decode is not new.frame_decode,
        "Use independent extended builds for both releases",
    )


def prepare_job(folder, case, key, items, old, tar, protocol, *, memory):
    if protocol.cases == CASES["macro"] and key in base.EXTERNAL:
        return previous.prepare_job(folder, case, key, items, old, tar, protocol, memory=memory)
    if memory:
        return edit_memory.prepare(folder, case, key, items, old, reader_choice=protocol.reader)
    return lambda i: base.trial(folder, case, key, i, items, old, tar, study=protocol)


def prepare(inputs, folder, case, suite):
    if suite == "macro":
        return base.tools.prepare(inputs, folder, case, files=study(suite).files)
    from .history_digests import FILES

    expected = FILES[case]
    base.tools.bench.validate(inputs / case, expected)
    for name in expected:
        target = folder / case / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with (inputs / case / name).open("rb") as src, target.open("xb") as out:
            shutil.copyfileobj(src, out)
    return history_inputs.prepare(folder, case, expected)


def run(folder, args, old):
    protocol = study(args.suite)
    profiles = PRIOR + (CURRENT if args.portable else ())
    return run_cases(folder, args, old, protocol, profiles, prepare, pack, prepare_job, control)


def run_cases(
    folder, args, old, protocol, profiles, prepare, pack, prepare_job, control, *, stored=None
):
    """Share the schedule, membership checks and archive identity checks with later studies."""
    cases = protocol.cases
    manifests = {c: prepare(args.inputs, folder, c, args.suite) for c in cases}
    hashes = {
        base.tools.bench.tarpath(folder, c): base.tools.bench.sha(
            base.tools.bench.tarpath(folder, c)
        )
        for c in cases
    }
    for c in protocol.pack_order:
        for k in protocol.methods:
            if stored is not None and stored(k) != k:
                require(base.path(folder, c, stored(k)) in hashes, "Missing shared archive")
                continue
            row = pack(folder, c, k, manifests[c], old, protocol)
            hashes[base.path(folder, c, k)] = row["archive_sha256"]
            driver.emit(pack=row)

    def verify():
        for c, m in manifests.items():
            base.tools.bench.validate(folder / c, m)
        require(all(base.tools.bench.sha(p) == h for p, h in hashes.items()), "Changed archive")

    verify()
    for mem in (False, True) if args.memory_test else (False,):
        rows = []
        label = "memory" if mem else "files"
        jobs = {
            (c, k): prepare_job(folder, c, k, manifests[c], old, args.tar, protocol, memory=mem)
            for c in cases
            for k in protocol.methods
        }
        for i in range(1, args.rounds + 1):
            for c, k in base.schedule(i, cases, protocol.methods):
                row = jobs[c, k](i)
                driver.emit(**{label: row})
                rows.append(row)
        del jobs
        driver.emit(mode=label, summary=base.combine(rows, cases, protocol.methods, args.rounds))
        verify()
    if args.same_archive:
        for mode in ("files", "memory"):
            result = same_archive.run(
                folder,
                manifests,
                old,
                mode,
                args.rounds,
                study=protocol,
                prepare=edit_memory.prepare,
            )
            driver.emit(same_archive=mode, **result)
        verify()
    for k in profiles:
        for c in cases:
            driver.emit(control=control(folder, c, k, manifests[c]))
    verify()


def main():
    args = driver.arguments(__doc__, SUITES, "0.24.0", "0.23.0")
    old = study(args.suite).load(args.reference)
    validate_readers(old)
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca24-") as scratch:
        run(Path(scratch), args, old)


if __name__ == "__main__":
    main()
