"""Replay ACA 0.25 Balanced surface archives with two offline readers.

Prepare the same six independent tiles as the terrain suite in PUBLIC-0.25.
Use the 0.25 reference to pack once before the timed runs. This isolates
the inverse predictor from differences in model or archive selection.
"""

import argparse
import json
import tempfile
from dataclasses import replace
from pathlib import Path

from aca import __version__, rules
from aca.core import require

from . import compare_fields as fields
from . import edit_memory, same_archive

READERS = ("aca25", "aca28")
STUDY = replace(
    fields.study("terrain"),
    version="0.28.0",
    reference_version="0.25.0",
    current=READERS[1],
    prior=READERS[0],
    prior_methods=READERS[:1],
    methods=READERS,
    kernel="unsurface",
)


def replay(folder, manifests, old, mode, rounds):
    """Use the same byte-checked archived groups for both readers."""
    prior = old.solid.rules.kernels
    new = rules.kernels
    require(
        __version__ == STUDY.version
        and all(hasattr(module, "unsurface") for module in (prior, new))
        and new.unsurface is not prior.unsurface
        and hasattr(new, "unshifts")
        and not hasattr(prior, "unshifts"),
        "Use independent ACA 0.25 and 0.28 builds",
    )
    require(tuple(manifests) == STUDY.cases, "Unexpected terrain cases")
    return same_archive.run(
        folder,
        manifests,
        old,
        mode,
        rounds,
        study=STUDY,
        prepare=edit_memory.prepare,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True, help="Trusted ACA 0.25.0 install")
    parser.add_argument("--scratch", type=Path)
    parser.add_argument("--rounds", type=int, default=9)
    args = parser.parse_args()
    if not __debug__ or not 1 <= args.rounds <= 25 or __version__ != STUDY.version:
        parser.error("Use ACA 0.28.0 with assertions and 1 to 25 rounds")
    old = STUDY.load(args.reference)
    with tempfile.TemporaryDirectory(dir=args.scratch, prefix="aca-tiles-") as tmp:
        root = Path(tmp)
        manifests = {c: fields.prepare(args.inputs, root, c, "terrain") for c in STUDY.cases}
        for c in STUDY.cases:
            stats = fields.pack(root, c, STUDY.prior, manifests[c], old, STUDY)
            print(json.dumps({"pack": stats}), flush=True)
        for mode in ("files", "memory"):
            print(json.dumps({mode: replay(root, manifests, old, mode, args.rounds)}), flush=True)


if __name__ == "__main__":
    main()
