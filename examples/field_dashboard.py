"""Rebuild the self-contained ACA 0.25 comparison from verified evidence."""

import argparse
import json
import math
import re
from pathlib import Path

from . import compare_fields as study
from . import compare_optimized as optimized
from . import edit_dashboard, field_digests, history_digests, plane_digests
from . import unit_dashboard as shared
from .unit_dashboard import _check

ACA = study.PRIOR + study.CURRENT


def _sizes(item, prior):
    # Preserve checks on shared and predicted bytes, including AC21 records.
    edit_dashboard._sizes(item, False)
    levels = item["solid_methods"]
    trials = item["optimization_trials"].get("precision", {})
    methods = ("precision_zstd", "precision_ans", "precision_heads")
    counts = [levels.get(k, 0) for k in methods]
    selected = sum(counts)
    total = item["solid_groups"]
    detail = [
        trials.get(name + "_groups", 0)
        for name in ("binary", "decimal", "masked", "channel", "linear", "grid", "wide")
    ]
    _check(
        selected == trials.get("selected_groups", 0)
        and selected <= trials.get("tried_groups", 0) <= total
        and all(type(v) is int and 0 <= v <= selected for v in detail)
        and detail[0] + detail[1] <= selected
        and (not prior or not (selected or trials))
        and (bool(selected) == bool(trials.get("transformed_bytes", 0)))
        and trials.get("transformed_bytes", 0) <= item["unique_bytes"],
        "Invalid numeric accounting",
    )
    return [*counts, total, *detail]


def _manifest(label, case):
    if label == "history":
        return history_digests.FILES[case]
    name, digest = study.study(label).files[case]
    if label == "terrain":
        size, h = plane_digests.FILES[label][Path(name).stem]
    elif label == "generated":
        size, h = field_digests.GENERATED[case]
    else:
        _, _, size, h = study.field_inputs.FIELDS[label][case]
    _check(h == digest, "Unexpected file identity")
    return {name: [size, digest]}


def _identity(data, label, protocol):
    cases, methods = protocol.cases, protocol.methods
    _check(
        tuple(data["cases"]) == cases
        and tuple(data["methods"]) == methods
        and data["previous_inputs"] is (label in ("macro", "history", "terrain"))
        and data["holdout"] is bool(protocol.holdout)
        and data["synthetic"] is (label == "generated")
        and set(data["inputs"]) == set(data["packing"]) == set(cases)
        and ("same_archive" in data) == (label != "macro"),
        "Unexpected field study",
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
            reused = (
                label in ("macro", "history")
                and k not in study.CURRENT
                or label == "terrain"
                and k not in ACA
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
        extra = {}
        if label == "history":
            extra = {"excluding_gzipzones": protocol.cases[:-1]}
        elif label == "generated":
            extra = {
                "numeric_only": tuple(k for k in protocol.cases if k not in ("unrelated", "zeros"))
            }
        elif label == "fp64":
            extra = {"large_fields": protocol.cases[:2], "small_fields": protocol.cases[2:]}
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
    return out


def page(report):
    template = Path(__file__).with_name("dashboard25.html").read_text(encoding="utf-8")
    shared._check(template.count("__AC25_DATA__") == 1, "Invalid dashboard template")
    blob = json.dumps(snapshot(report), separators=(",", ":"), allow_nan=False)
    return template.replace("__AC25_DATA__", blob.replace("<", "\\u003c"))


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
