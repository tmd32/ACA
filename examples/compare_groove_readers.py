"""Time both implementations of the AC26 inverse on the same event data.

Reads a local input into memory. No file names are included in the result.
The timer covers only the inverse. Each decoded byte string must match the
original before the next trial starts. Use compare_groove for archives.
"""

import argparse
import hashlib
import json
import statistics
import time
from pathlib import Path

from aca import midi, rules
from aca.core import require


def compare(raw, mode=3, rounds=9):
    require(type(rounds) is int and 3 <= rounds <= 1001, "Use 3 to 1001 rounds")
    require(type(mode) is int and 0 <= mode <= 7, "Choose a mode from 0 to 7")
    require(1024 <= len(raw) <= midi.MAX_GROUP, "Use an input from 1 KiB to 64 MiB")
    k = rules.kernels
    require(
        all(hasattr(k, name) for name in ("midi_split", "unmidi")), "Build ACA 0.30 native kernels"
    )
    trial = midi.transform(raw, k, mode)
    require(trial is not None, "No suitable MIDI run found")
    body, stats = trial
    calls = {"portable": None, "native": k}
    ns = {name: [] for name in calls}
    n = len(raw)
    for i in range(rounds + 2):
        for name in calls if i % 2 == 0 else reversed(calls):
            kernel = calls[name]
            start = time.perf_counter_ns()
            restored = midi.inverse(body, n, kernel)
            elapsed = time.perf_counter_ns() - start
            require(restored == raw and elapsed > 0, "MIDI trial failed")
            del restored
            if i >= 2:
                ns[name].append(elapsed)
    return dict(
        input_bytes=n,
        input_sha256=hashlib.sha256(raw).hexdigest(),
        layout_bytes=len(body),
        layout_sha256=hashlib.sha256(body).hexdigest(),
        mode=mode,
        selection=stats,
        rounds=rounds,
        ns=ns,
        mib_s={name: n * 1e9 / statistics.median(times) / (1 << 20) for name, times in ns.items()},
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument("--mode", type=int, choices=range(8), default=3)
    p.add_argument("--rounds", type=int, default=9)
    args = p.parse_args()
    require(
        args.file.is_file() and 1024 <= args.file.stat().st_size <= midi.MAX_GROUP,
        "Expected a MIDI input from 1 KiB to 64 MiB",
    )
    with args.file.open("rb") as f:
        data = f.read(midi.MAX_GROUP + 1)
    print(json.dumps(compare(data, args.mode, args.rounds), indent=2))


if __name__ == "__main__":
    main()
