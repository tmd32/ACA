"""Rebuild the self-contained ACA 0.31 comparison from verified evidence."""

import argparse
import json
import math
import re
from pathlib import Path

from . import compare_optimized as optimized
from . import compare_slices as study
from . import (
    geometry_inputs,
    groove_dashboard,
    groove_inputs,
    prefix_inputs,
    sequence_inputs,
    slice_inputs,
)
from . import unit_dashboard as shared
from .unit_dashboard import _check

ACA = study.PRIOR + study.CURRENT


def _sizes(item, prior):
    groove_dashboard._sizes(item, False)
    row = item["optimization_trials"].get("word_order", {})
    splits = item.get("boundary_splits", 0)
    groups = item["solid_groups"]
    counts = [
        row.get(k, 0)
        for k in (
            "selected_groups",
            "tried_groups",
            "speed_rejected",
            "words",
            "phrase_groups",
            "saved_vs_original_order_bytes",
        )
    ]
    active, tried, slow, words, phrase, saved = counts
    _check(
        all(type(v) is int and v >= 0 for v in (*counts, splits, groups))
        and (not prior or not row and not splits)
        and (prior or "boundary_splits" in item)
        and active + slow <= tried <= groups
        and phrase <= min(active, item["solid_methods"].get("phrases_ans", 0))
        and 512 * active <= words <= 48000 * active
        and active <= saved <= item["unique_bytes"]
        and bool(active) == bool(saved),
        "Inconsistent word order accounting",
    )
    return [active, tried, groups, slow, words, phrase, splits, saved]


def _legacy(data, cases):
    controls = data["legacy_controls"]
    _check(
        [(r["case"], r["key"]) for r in controls] == [(c, k) for c in cases for k in study.CURRENT],
        "Missing or duplicate 0.30 reading",
    )
    for row in controls:
        c, k = row["case"], row["key"]
        saved = data["packing"][c][k]
        _check(
            row["verified"] is True
            and row["iteration"] == 0
            and row["reader"] == study.PRIOR[0]
            and row["bytes_in"] == data["inputs"][c]["total"]
            and row["archive_bytes"] == saved["archive_bytes"]
            and row["archive_sha256"] == saved["archive_sha256"]
            and math.isfinite(row["restore_s"])
            and row["restore_s"] > 0,
            "Invalid prior reader identity",
        )


def _manifest(label, case):
    if label in study.FRESH:
        return slice_inputs.members(case)
    return groove_dashboard._manifest(label, case)


def subsets(label, cases):
    if label == "history":
        return {"excluding_gzipzones": tuple(c for c in cases if c != "gzipzones")}
    return {}


def _identity(data, label, protocol):
    cases, methods = protocol.cases, protocol.methods
    _check(
        tuple(data["cases"]) == cases
        and tuple(data["methods"]) == methods
        and data["previous_inputs"] is (label not in study.FRESH)
        and data["holdout"] is bool(protocol.holdout)
        and data["synthetic"] is (label == "generated")
        and set(data["inputs"]) == set(data["packing"]) == set(cases)
        and ("same_archive" in data) == (label != "macro"),
        "Unexpected slice study",
    )
    out = {}
    for case in cases:
        records = data["packing"][case]
        src = data["inputs"][case]
        out[case] = {}
        _check(set(records) == set(methods), "Wrong methods")
        if label != "macro":
            expected = _manifest(label, case)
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
            reused = label not in study.FRESH and k not in study.CURRENT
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
                _check(p.get("boundary_splits", 0) < src["files"], "Too many boundaries")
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
    digests = prefix_inputs.manifest()
    _check(
        report["prefixes"]["sources"] == report["bundle"]["sources"] == digests
        and report["frozen"]["prefixes"] == digests,
        "Incorrect prefix provenance",
    )
    notes = geometry_inputs.manifest()
    _check(
        report["frozen"]["geometry"] == notes
        and report["frozen"]["sequences"] == sequence_inputs.manifest()
        and report["gallery"]["sources"] == notes
        and {**report["models"]["sources"], **report["textures"]["sources"]} == notes,
        "Invalid GLB provenance",
    )
    for suite in ("models", "textures"):
        _check(set(report[suite]["sources"]) == set(study.CASES[suite]), "Incorrect GLB assignment")
    takes = groove_inputs.manifest()
    _check(
        report["frozen"]["groove"] == takes
        and all(
            report[group]["sources"] == {k: takes[k] for k in study.CASES[group]}
            for group in study.previous.FRESH
        ),
        "Invalid Groove provenance",
    )
    rows = slice_inputs.manifest()
    _check(
        report["frozen"]["pinned"] == rows
        and report["frozen"]["sources"] == {c: slice_inputs.source(c) for c in slice_inputs.CASES}
        and all(
            report[group]["sources"] == {k: slice_inputs.members(k) for k in study.CASES[group]}
            for group in study.FRESH
        ),
        "Invalid slice provenance",
    )
    for suite in ("pitch", "velocity", "midi", "generated"):
        _check(
            report[suite]["sources"]
            == {c: sequence_inputs.manifest()[c] for c in study.CASES[suite]},
            "Changed MIDI projection or generated control",
        )
    out = {}
    for label in study.SUITES:
        data = report[label]
        protocol = study.study(label)
        extra = subsets(label, protocol.cases)
        item = out[label] = dict(
            cases=protocol.cases,
            methods=protocol.methods,
            profiles=_identity(data, label, protocol),
        )
        shared._compatibility(data, protocol.cases, study)
        _legacy(data, protocol.cases)
        for mode in ("files", "memory"):
            item[mode] = shared._results(data, label, protocol, mode, subsets=extra)
            if label != "macro":
                same = item["same_" + mode] = shared._results(
                    data, label, protocol, mode, same=True
                )
                run = data["same_archive"][mode]
                for group, cases in extra.items():
                    value = study.base.subset(
                        run["restore_runs"],
                        cases,
                        (protocol.prior, protocol.current),
                        run["rounds"],
                    )
                    _check(value == run[group], "Mismatched reader subset")
                    same[group] = {
                        k: [
                            r["bytes_in"],
                            r["archive_bytes"],
                            r["sum_medians_s"],
                            r["round_totals_s"],
                        ]
                        for k, r in value.items()
                    }
    return out


def page(report):
    template = Path(__file__).with_name("dashboard31.html").read_text(encoding="utf-8")
    shared._check(template.count("__AC31_DATA__") == 1, "Invalid dashboard template")
    blob = json.dumps(snapshot(report), separators=(",", ":"), allow_nan=False)
    return template.replace("__AC31_DATA__", blob.replace("<", "\\u003c"))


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
