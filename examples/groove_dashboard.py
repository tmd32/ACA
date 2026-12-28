"""Rebuild the self-contained ACA 0.30 comparison from verified evidence."""

import argparse
import json
import math
import re
from pathlib import Path

from . import compare_groove as study
from . import compare_optimized as optimized
from . import geometry_dashboard, geometry_inputs, groove_inputs, prefix_inputs, sequence_inputs
from . import unit_dashboard as shared
from .unit_dashboard import _check

ACA = study.PRIOR + study.CURRENT


def _sizes(item, prior):
    geometry_dashboard._sizes(item, False)
    row = item["optimization_trials"].get("midi", {})
    columns = (
        "selected_groups",
        "layouts",
        "tried_groups",
        "events",
        "notes",
        "releases",
        "other_events",
        "timing_bytes",
        "saved_vs_previous_bytes",
        "queued_groups",
        "predicted_keys",
        "predicted_velocities",
        "simpler_groups",
        "transformed_bytes",
    )
    counts = [row.get(k, 0) for k in columns]
    (
        active,
        layouts,
        tried,
        events,
        notes,
        off,
        other,
        times,
        saved,
        queue,
        keys,
        vel,
        simple,
        body,
    ) = counts
    chosen = sum(n for k, n in item["solid_methods"].items() if k.startswith("midi_"))
    total = item["solid_groups"]
    _check(
        all(type(n) is int and n >= 0 for n in (chosen, total, *counts))
        and (not prior or not row)
        and chosen == active <= tried <= total
        and active <= layouts <= 4 * active
        and simple + queue <= active
        and max(keys, vel) <= notes
        and notes + off + other == events
        and events <= times <= 4 * events
        and (
            not active
            and not any((events, saved, body))
            or active > 0
            and saved >= active
            and 32 * active <= events <= item["unique_bytes"] // 2
            and 33 * active + events + times + notes * 2 + off + other
            <= body
            <= item["unique_bytes"] * 2 + 33 * active
        ),
        "Inconsistent AC26 MIDI accounting",
    )
    return [
        active,
        layouts,
        total,
        tried,
        events,
        notes,
        off,
        other,
        times,
        saved,
        queue,
        keys,
        vel,
        simple,
    ]


def _manifest(label, case):
    if label in study.FRESH:
        return groove_inputs.members(case)
    return geometry_dashboard._manifest(label, case)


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
        "Unexpected Groove study",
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
        report["frozen"]["pinned"] == takes
        and report["frozen"]["sources"] == {"groove": groove_inputs.source()}
        and report["frozen"]["revision"] == "1.0.0"
        and all(
            report[group]["sources"] == {k: takes[k] for k in study.CASES[group]}
            for group in study.FRESH
        ),
        "Invalid Groove provenance",
    )
    for suite in study.previous.previous.FRESH:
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
    template = Path(__file__).with_name("dashboard30.html").read_text(encoding="utf-8")
    shared._check(template.count("__AC30_DATA__") == 1, "Invalid dashboard template")
    blob = json.dumps(snapshot(report), separators=(",", ":"), allow_nan=False)
    return template.replace("__AC30_DATA__", blob.replace("<", "\\u003c"))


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
