"""Compare native per-array calls with one decoded geometry directory.

Run on a private, stable copy of a GLB. The output contains no path names.
Both paths use the same preloaded layout, kernels and checksum checks.
No files are written. This measures only the geometry inverse.
"""

import argparse
import hashlib
import json
import statistics
import time
from pathlib import Path
from types import SimpleNamespace

from aca import geometry, mesh, rules
from aca.core import require


def compare(raw, strategy="all", rounds=31):
    require(type(rounds) is int and 3 <= rounds <= 1001, "Use 3 to 1001 rounds")
    require(strategy in ("all", "records", "indices"), "Unknown geometry strategy")
    require(0 < len(raw) <= mesh.MAX_GROUP, "Use a nonempty input no larger than 64 MiB")
    k = rules.kernels
    require(
        all(hasattr(k, name) for name in ("mesh_filter", "mesh_group", "mesh_expand", "unmesh")),
        "Build ACA 0.29 native kernels",
    )
    trial = geometry.transform(raw, k, strategy=strategy)
    require(trial is not None, "No matching geometry arrays")
    body, stats = trial
    calls = {"arrays": SimpleNamespace(unmesh=k.unmesh, mesh_expand=k.mesh_expand), "group": k}
    ns = {name: [] for name in calls}
    n = len(raw)
    for i in range(rounds + 2):
        for name in calls if i % 2 == 0 else reversed(calls):
            kernel = calls[name]
            start = time.perf_counter_ns()
            restored = mesh.inverse(body, n, kernel)
            elapsed = time.perf_counter_ns() - start
            require(restored == raw and elapsed > 0, "Geometry trial failed")
            del restored
            if i >= 2:
                ns[name].append(elapsed)
    return dict(
        input_bytes=n,
        input_sha256=hashlib.sha256(raw).hexdigest(),
        layout_bytes=len(body),
        layout_sha256=hashlib.sha256(body).hexdigest(),
        strategy=strategy,
        selection=stats,
        rounds=rounds,
        ns=ns,
        mib_s={name: n * 1e9 / statistics.median(times) / (1 << 20) for name, times in ns.items()},
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument("--strategy", choices=("all", "records", "indices"), default="all")
    p.add_argument("--rounds", type=int, default=31)
    args = p.parse_args()
    require(
        args.file.is_file() and 0 < args.file.stat().st_size <= mesh.MAX_GROUP,
        "Expected a GLB up to 64 MiB",
    )
    with args.file.open("rb") as f:
        data = f.read(mesh.MAX_GROUP + 1)
    print(json.dumps(compare(data, args.strategy, args.rounds), indent=2))


if __name__ == "__main__":
    main()
