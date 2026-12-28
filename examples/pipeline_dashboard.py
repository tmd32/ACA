"""Rebuild the self-contained ACA 0.32 comparison from verified evidence."""

import argparse
import json
import math
import re
import statistics
from pathlib import Path

from . import compare_optimized as optimized
from . import compare_pipelines as study
from . import (
    geometry_inputs,
    groove_inputs,
    prefix_inputs,
    sequence_inputs,
    slice_dashboard,
    slice_inputs,
)
from . import unit_dashboard as shared
from .unit_dashboard import _check

ACA = study.PRIOR + study.CURRENT


def _manifest(label, case):
    return slice_dashboard._manifest(label, case)


def _workers(report):
    data = report["worker_study"]
    settings = data["configuration"]
    cases = study.CASES["prefixes"]
    _check(
        settings
        == report["frozen"]["extra_trials"]
        == dict(
            suite="prefixes",
            cases=list(cases),
            workers=[1, 2, 4],
            profile="deep31",
            rounds=7,
            readers=["aca31", "plain32", "aca32"],
        )
        and data["archives"]
        == {c: report["prefixes"]["packing"][c]["deep31"]["archive_sha256"] for c in cases},
        "Unmatched worker study",
    )
    rows = data["rows"]
    batch = [(k, c, n) for c in cases for n in settings["workers"] for k in settings["readers"]]
    expected = []
    for i in range(1, settings["rounds"] + 1):
        start = (i * 5) % len(batch)
        order = batch[start:] + batch[:start]
        if not i % 2:
            order.reverse()
        expected.extend((i, *job) for job in order)
    _check(
        [(r["iteration"], r["reader"], r["case"], r["workers"]) for r in rows] == expected,
        "Incorrect worker trial schedule",
    )
    for row in rows:
        case = row["case"]
        source = report["prefixes"]["packing"][case]["deep31"]
        count = _uses(row, source, row["reader"])
        _check(
            row["archive_key"] == "deep31"
            and row["archive_bytes"] == source["archive_bytes"]
            and row["logical_bytes"] == 50 << 20
            and row["verified"] is True
            and math.isfinite(row["restore_s"])
            and row["restore_s"] > 0
            and row["groups"] == source["solid_groups"]
            and row["pipeline_groups"] == count
            and (row["workers"] > 1 or not count)
            and type(row["estimated_bytes"]) is int
            and row["estimated_bytes"] > 0,
            "Invalid worker trial",
        )
    result = {}
    for reader in settings["readers"]:
        summary = result[reader] = {}
        for n in settings["workers"]:
            sample = [r for r in rows if r["reader"] == reader and r["workers"] == n]
            by_case = {
                c: statistics.median(r["restore_s"] for r in sample if r["case"] == c)
                for c in cases
            }
            total = sum(by_case.values())
            summary[str(n)] = dict(
                cases_s=by_case,
                median_sum_s=total,
                mib_s=200 / total,
                max_estimated_bytes=max(r["estimated_bytes"] for r in sample),
                pipeline_uses=sum(r["pipeline_groups"] for r in sample),
            )
    _check(result == data["summary"], "Worker summary mismatch")
    return result


def _uses(row, archive, reader):
    totals = row["decoder_counts"]
    count = sum(n for name, n in totals.items() if name.startswith("native_pipeline_"))
    _check(
        all(type(n) is int and n > 0 for n in totals.values())
        and sum(totals.values()) == archive["solid_groups"]
        and 1 <= row["in_flight"] <= row["workers"]
        and (not count or reader == "aca32" and row["workers"] > 1)
        and all(
            archive["solid_methods"].get(name.removeprefix("native_pipeline_"), 0) >= n
            for name, n in totals.items()
            if name.startswith("native_pipeline_")
        ),
        "Invalid decoder counts",
    )
    return count


def _paired(data, cases):
    for row in data["controls"]:
        _check(row["archive_key"] == study.stored(row["key"]), "Unmatched compatibility control")
    for mode in ("files", "memory"):
        for row in data[mode]["restore_runs"]:
            key = row["key"]
            if key not in ACA:
                continue
            disk = study.stored(key)
            _check(row.get("archive_key", key) == disk, "Unexpected archive in trial")
            if mode == "files":
                _check(
                    row["workers"] == 4 and row["memory_mib"] == 512, "Wrong worker configuration"
                )
                _uses(row, data["packing"][row["case"]][disk], row["reader"])

    def counts(rows, mapping):
        out = {c: {k: [0, 0] for k in mapping} for c in cases}
        for r in rows:
            k = r["key"]
            if k not in mapping:
                continue
            c = r["case"]
            item = data["packing"][c][mapping[k]]
            value = out[c][k]
            value[0] += _uses(r, item, r["reader"])
            value[1] += item["solid_groups"]
        return out

    use = counts(data["files"]["restore_runs"], {k: study.stored(k) for k in ACA})
    repeated = (
        counts(data["same_archive"]["files"]["restore_runs"], {"aca31": "aca31", "aca32": "aca31"})
        if "same_archive" in data
        else {}
    )
    return use, repeated


def subsets(label, cases):
    if label == "history":
        return {"excluding_gzipzones": tuple(c for c in cases if c != "gzipzones")}
    return {}


def _identity(data, label, protocol):
    cases, methods = protocol.cases, protocol.methods
    _check(
        tuple(data["cases"]) == cases
        and tuple(data["methods"]) == methods
        and data["previous_inputs"] is True
        and data["holdout"] is bool(protocol.holdout)
        and data["synthetic"] is (label == "generated")
        and set(data["inputs"]) == set(data["packing"]) == set(cases)
        and ("same_archive" in data) == (label != "macro"),
        "Unexpected matched archive study",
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
            key = study.stored(k)
            _check(
                (p["case"], p["key"]) == (case, k)
                and re.fullmatch(r"[0-9a-f]{64}", p["archive_sha256"])
                and type(p["archive_bytes"]) is int
                and p["archive_bytes"] > 0
                and math.isfinite(p["pack_s"])
                and p["pack_s"] > 0
                and p["existing"] is True
                and p["archive_key"] == key
                and p == dict(records[key], key=k),
                "Invalid archive identity",
            )
            if k in ACA:
                _check(p["logical_bytes"] == src["total"], "Wrong source size")
                _check(p.get("boundary_splits", 0) < src["files"], "Too many boundaries")
                out[case][k] = slice_dashboard._sizes(p, False)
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
            for group in study.previous.previous.FRESH
        ),
        "Invalid Groove provenance",
    )
    rows = slice_inputs.manifest()
    _check(
        report["frozen"]["pinned"] == rows
        and report["frozen"]["sources"] == {c: slice_inputs.source(c) for c in slice_inputs.CASES}
        and all(
            report[group]["sources"] == {k: slice_inputs.members(k) for k in study.CASES[group]}
            for group in study.previous.FRESH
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
        item["assisted"], item["repeat_assisted"] = _paired(data, protocol.cases)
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
    _check(report["frozen"]["aliases"] == study.ALIASES, "Incorrect archive mapping")
    out["prefixes"]["workers"] = _workers(report)
    return out


def page(report):
    template = Path(__file__).with_name("dashboard32.html").read_text(encoding="utf-8")
    shared._check(template.count("__AC32_DATA__") == 1, "Invalid dashboard template")
    blob = json.dumps(snapshot(report), separators=(",", ":"), allow_nan=False)
    return template.replace("__AC32_DATA__", blob.replace("<", "\\u003c"))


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
