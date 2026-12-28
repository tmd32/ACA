"""Rebuild the self-contained ACA 0.24 comparison from verified evidence."""

import argparse
import json
import math
import re
from pathlib import Path

from . import compare_edits as study
from . import compare_optimized as optimized
from . import history_digests as pins
from . import unit_dashboard as shared
from .unit_dashboard import _check

ACA = study.PRIOR + study.CURRENT


def _sizes(item, prior):
    levels = item["solid_methods"]
    trials = item["optimization_trials"].get("edits", {})
    group_count = levels.get("edits_group", 0)
    count = trials.get("blocks", 0)
    external = item["predictions"]
    closed = external.get("edit_blocks", 0)
    before = external.get("logical_bytes", 0)
    predicted = trials.get("predicted_bytes", 0)
    total = item["solid_groups"]
    unique = item["unique_bytes"]
    blocks = [trials.get(name + "_blocks", 0) for name in ("aligned", "shifted", "reordered")]
    _check(
        all(type(v) is int and v > 0 for v in levels.values())
        and all(
            type(v) is int and v >= 0
            for v in (total, count, closed, predicted, unique, before, *blocks)
        )
        and sum(levels.values()) == total
        and group_count == trials.get("selected_groups", 0)
        and count == sum(blocks)
        and count >= group_count
        and bool(count) == bool(group_count)
        and bool(predicted) == bool(count)
        and count <= predicted <= unique
        and closed <= external.get("blocks", 0) <= before
        and item["logical_bytes"]
        == unique + item["exact_shared_bytes"] + item["chunk_shared_bytes"] + before
        and (not prior or not (group_count or closed or trials)),
        "Invalid edit accounting",
    )
    return [group_count, total, count, closed, predicted, *blocks]


def _identity(data, label, protocol):
    cases, methods = protocol.cases, protocol.methods
    _check(
        tuple(data["cases"]) == cases
        and tuple(data["methods"]) == methods
        and data["previous_inputs"] is (label in ("macro", "frames"))
        and data["holdout"] is bool(protocol.holdout)
        and data["synthetic"] is (label == "generated")
        and set(data["inputs"]) == set(data["packing"]) == set(cases)
        and ("same_archive" in data) == (label != "macro"),
        "Unexpected edit study",
    )
    out = {}
    for case in cases:
        records = data["packing"][case]
        src = data["inputs"][case]
        out[case] = {}
        _check(set(records) == set(methods), "Wrong methods")
        if label != "macro":
            expected = pins.FILES[case]
            _check(
                src["case"] == case
                and src["files"] == len(expected)
                and src["total"] == sum(t[0] for t in expected.values())
                and src["sources"] == {k: v[1] for k, v in expected.items()}
                and src["manifest_hash"] == optimized.manifest_digest(expected),
                "Source manifest mismatch",
            )
        for k, p in records.items():
            prior = k in study.PRIOR
            reused = (
                label == "macro"
                and k not in study.CURRENT
                or label == "frames"
                and k in study.base.EXTERNAL
            )
            _check(
                (p["case"], p["key"]) == (case, k)
                and re.fullmatch(r"[0-9a-f]{64}", p["archive_sha256"])
                and type(p["archive_bytes"]) is int
                and p["archive_bytes"] > 0
                and math.isfinite(p["pack_s"])
                and p["pack_s"] > 0
                and p["existing"] is reused,
                "Invalid archive identity",
            )
            if k in ACA:
                _check(p["logical_bytes"] == src["total"], "Wrong source size")
                out[case][k] = _sizes(p, prior)
    return out


def snapshot(report):
    spec = study.study("macro")
    _check(
        report["version"] == spec.version
        and report["reference"] == spec.reference_version
        and tuple(report["suites"]) == study.SUITES,
        "Unexpected comparison",
    )
    out = {}
    for label in study.SUITES:
        data = report[label]
        protocol = study.study(label)
        extra = (
            {"excluding_gzipzones": protocol.cases[:-1]}
            if label in ("history", "frames")
            else {"edits_only": protocol.cases[:-2]}
            if label == "generated"
            else {}
        )
        item = out[label] = dict(
            cases=protocol.cases,
            methods=protocol.methods,
            profiles=_identity(data, label, protocol),
        )
        shared._compatibility(data, protocol.cases, study)
        for mode in ("files", "memory"):
            item[mode] = shared._results(data, label, protocol, mode, subsets=extra)
            if label != "macro":
                item["same_" + mode] = shared._results(data, label, protocol, mode, same=True)
    h = report["history"]
    f = report["frames"]
    _check(h["inputs"] == f["inputs"] and h["sources"] == f["sources"], "Frame inputs changed")
    for c in h["cases"]:
        for k in study.base.EXTERNAL:
            a = h["packing"][c][k]
            _check(a | {"existing": True} == f["packing"][c][k], "Frame control differs")
    return out


def page(report):
    template = Path(__file__).with_name("dashboard24.html").read_text(encoding="utf-8")
    shared._check(template.count("__AC24_DATA__") == 1, "Invalid dashboard template")
    blob = json.dumps(snapshot(report), separators=(",", ":"), allow_nan=False)
    return template.replace("__AC24_DATA__", blob.replace("<", "\\u003c"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    html = page(json.loads(args.report.read_bytes()))
    with args.output.open("x", encoding="utf-8", newline="\n") as f:
        f.write(html)


if __name__ == "__main__":
    main()
