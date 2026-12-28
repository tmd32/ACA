"""Replay ACA 0.19's JSON preselection on identical planned groups.

Only the in-memory routing call is timed. An independent digest check follows
each call. This module is a single-process diagnostic, not an encoder API.
"""

import argparse
import contextlib
import hashlib
import json
import statistics
import time
from pathlib import Path
from unittest.mock import patch

from aca import __version__, distant, routing, rules, solid
from aca.core import require

from . import compare_decimals as bench


def sequence(rounds, datasets):
    for iteration in range(1, rounds + 1):
        for i, case in enumerate(datasets):
            order = (True, False) if (iteration + i) % 2 else (False, True)
            for enabled in order:
                yield iteration, case, enabled


def load_input(path, case):
    name, digest = bench.DEVELOPMENT[case]
    with (path / name).open("rb") as src:
        raw = src.read(32 * 1024 * 1024 + 1)
    require(
        len(raw) <= 32 * 1024 * 1024 and hashlib.sha256(raw).hexdigest() == digest,
        "Input does not match the pinned public document",
    )
    return raw


def trial(raw, config, iteration, case, enabled):
    route = config["route"]
    program = config["program"]
    if program:
        rules.validate_program(program)
    routing.validate(route, False, compact=True, features=list(distant.FEATURES), optimize=True)
    require(route["kind"] == "json" and route["goal"] == "balanced", "Expected balanced JSON")
    digest = hashlib.sha256(raw).digest()
    info = {}
    bypass = (
        contextlib.nullcontext()
        if enabled
        else patch.object(routing, "_screen_fields", lambda *_: None)
    )
    with bypass:
        start = time.perf_counter()
        kind, body, count = routing.compress(raw, program, False, None, route, info)
        elapsed = time.perf_counter() - start
    require(
        not count and solid.expand(kind, body, len(raw), digest, wide=True) == raw,
        "JSON frame did not reproduce the document",
    )
    selected = bool(info.get("refinement", {}).get("screened_groups"))
    require(enabled or not selected, "Bypass did not take effect")
    return dict(
        iteration=iteration,
        case=case,
        enabled=enabled,
        screened=selected,
        seconds=elapsed,
        bytes_in=len(raw),
        frame_bytes=len(body),
        frame_sha256=hashlib.sha256(body).hexdigest(),
        method=solid.METHODS[kind],
        verified=True,
    )


def summarize(rows, rounds, cases):
    order = [(r["iteration"], r["case"], r["enabled"]) for r in rows]
    require(order == list(sequence(rounds, cases)), "Incomplete or reordered screening trials")
    result = {}
    for case in cases:
        tests = [r for r in rows if r["case"] == case]
        require(
            all(
                r["verified"] and r["seconds"] > 0 and (r["enabled"] or not r["screened"])
                for r in tests
            ),
            "Invalid screening record",
        )
        result[case] = {
            "on_s": statistics.median(r["seconds"] for r in tests if r["enabled"]),
            "off_s": statistics.median(r["seconds"] for r in tests if not r["enabled"]),
            "screened_runs": sum(r["screened"] for r in tests),
            "distinct_frames": len({r["frame_sha256"] for r in tests}),
            "min_frame_bytes": min(r["frame_bytes"] for r in tests),
            "max_frame_bytes": max(r["frame_bytes"] for r in tests),
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--inputs", type=Path, required=True, help="Folder with the four pinned development inputs"
    )
    parser.add_argument("--rounds", type=int, default=3)
    args = parser.parse_args()
    if not __debug__ or not 1 <= args.rounds <= 9 or __version__ != bench.STUDY.version:
        parser.error("Use ACA 0.19.0 with assertions and one to nine rounds")
    if not all(hasattr(rules.kernels, x) for x in ("frame_decode", "undecimals")):
        parser.error("Install the matching extended kernel")
    report = Path(__file__).resolve().parents[1] / "docs" / "results" / "public-0.19.json"
    configs = json.loads(report.read_bytes())["suite"]["screening"]["settings"]
    rows = []
    for i, case, enabled in sequence(args.rounds, bench.DEVELOPMENT):
        raw = load_input(args.inputs, case)
        r = trial(raw, configs[case], i, case, enabled)
        rows.append(r)
        print(json.dumps(r, sort_keys=True), flush=True)
    print(json.dumps(summarize(rows, args.rounds, bench.DEVELOPMENT), sort_keys=True))


if __name__ == "__main__":
    main()
