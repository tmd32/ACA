"""Isolate AC12 column transforms on the same groups with a fixed final codec."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from aca import archive, routing, rules, solid, tabular
from aca.core import require

STAGES = {
    "raw": None,
    "columns": (),
    "lookup": ("lookup",),
    "number": ("lookup", "number"),
    "scale": ("lookup", "number", "scale"),
    "related": ("lookup", "number", "scale", "related"),
    "partition": ("lookup", "number", "scale", "related", "partition"),
    "keyed": ("lookup", "number", "scale", "related", "partition", "keyed"),
    "sparse": tabular.FEATURES,
}


def one_group(raw, recorded):
    """Every stage may retain plain Zstd. Report full payload bytes with any headers."""
    costs = {}

    def size(body):
        digest = hashlib.sha256(body).digest()
        if digest not in costs:
            frame = routing.frame(body, "zstd-22")
            require(
                solid._inflate(frame, len(body), solid.ZSTD, wide=True) == body,
                "Trial codec mismatch",
            )
            costs[digest] = len(frame)
        return costs[digest]

    plain = size(raw)
    sizes = {}
    for name, features in STAGES.items():
        best = plain
        if features is not None:
            for body, _ in tabular.propose(raw, features):
                require(
                    tabular.inverse(body, len(raw), rules.kernels) == raw, "Trial layout mismatch"
                )
                best = min(best, size(body))
        sizes[name] = best
    return dict(bytes_in=len(raw), recorded=recorded, payloads=sizes)


def measure(path):
    """Only accept one-file AC12 runs with independent frames and no dictionary."""
    info = archive.read_archive(path)
    require(
        info["verified"]
        and info["files"] == 1
        and info["decoded_bytes"] == info["logical_bytes"]
        and not info["dictionary_count"]
        and not info["predicted_blocks"],
        "Use the one-file table benchmark",
    )
    rows = []
    with Path(path).open("rb") as src:

        def take(n):
            return solid._exact(src, n)

        require(take(8) == solid.MAGIC12, "Expected an AC12 table archive")
        while (tag := take(1)) != b"E":
            if tag == b"M":
                length = solid.PAGE_HEAD.unpack(take(solid.PAGE_HEAD.size))[1]
                require(0 < length <= solid.PAGE + 4096, "Invalid benchmark page")
                take(length)
                continue
            require(tag == b"G", "Expected independent groups")
            _, raw, stored, kind, digest = solid.GHEAD.unpack(take(solid.GHEAD.size))
            require(
                kind in (solid.TABLE_ZSTD, solid.ZSTD) and 0 < stored <= raw <= tabular.MAX_GROUP,
                "Use Zstd balanced table outputs",
            )
            body = solid.expand(kind, take(stored), raw, digest, wide=True)
            rows.append(one_group(body, stored))
        require(take(32).hex() == info["stream_sha256"] and not src.read(1), "Archive changed")
    require(
        len(rows) == info["solid_groups"]
        and sum(r["bytes_in"] for r in rows) == info["logical_bytes"],
        "Trial sizes disagree with verified archive",
    )
    payloads = {k: sum(r["payloads"][k] for r in rows) for k in STAGES}
    fixed = info["archive_bytes"] - sum(r["recorded"] for r in rows)
    return dict(
        bytes_in=info["logical_bytes"],
        archive_bytes=info["archive_bytes"],
        fixed_bytes=fixed,
        payloads=payloads,
        groups=rows,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, nargs="+")
    args = parser.parse_args()
    for f in args.archive:
        print(json.dumps(measure(f)), flush=True)


if __name__ == "__main__":
    main()
