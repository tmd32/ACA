"""Rebuild the self-contained ACA 0.28 comparison from verified evidence."""

import argparse
import json
import math
import re
from pathlib import Path

from . import compare_optimized as optimized
from . import compare_sequences as study
from . import prefix_dashboard, prefix_inputs, sequence_inputs
from . import unit_dashboard as shared
from .unit_dashboard import _check

ACA = study.PRIOR + study.CURRENT


def _sizes(item, prior):
    prefix_dashboard._sizes(item, False)
    stats = item["optimization_trials"].get("shifts", {})
    total = item["solid_groups"]
    chosen = item["solid_methods"].get("shifts_ans", 0)
    fields = (
        "selected_groups",
        "tried_groups",
        "repriced_trials",
        "repriced_groups",
        "repriced_saved_bytes",
        "saved_vs_previous_bytes",
        "candidate_bytes",
        "model_bytes",
        "history_groups",
        "sample_bytes",
        "translated",
        "supporting",
        "windows",
    )
    numbers = [stats.get(name, 0) for name in fields]
    active, tried, trials, kept, saved, gains, size, table, large, sample, hits, positive, count = (
        numbers
    )
    split = item.get("shift_files", 0)
    _check(
        all(type(n) is int and n >= 0 for n in [total, chosen, split, *numbers])
        and chosen == active <= tried <= total
        and large <= chosen
        and kept <= min(chosen, trials)
        and (not prior or not (any(numbers) or split))
        and (kept == 0 and saved == 0 or 0 < kept <= saved)
        and (
            not chosen
            and not any(numbers[2:])
            or chosen > 0
            and 0 < table < size <= item["archive_bytes"]
            and gains >= chosen
            and chosen <= positive <= count <= 3 * chosen
            and 0 < hits <= sample
        ),
        "Incorrect AC24 accounting",
    )
    return [chosen, kept, total, tried, trials, saved, split, size, table, gains]


def _manifest(label, case):
    if label in study.FRESH:
        row = sequence_inputs.manifest()[case]
        return {row["name"]: [row["size"], row["sha256"]]}
    return prefix_dashboard._manifest(label, case)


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
        "Unexpected sequence study",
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
    notes = sequence_inputs.manifest()
    _check(
        report["frozen"]["pinned"] == notes
        and report["frozen"]["sources"]
        == {k: sequence_inputs.source(k) for k in sequence_inputs.SOURCES}
        and {c: row for g in study.FRESH for c, row in report[g]["sources"].items()} == notes,
        "Unexpected sequence inputs",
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
    template = Path(__file__).with_name("dashboard28.html").read_text(encoding="utf-8")
    shared._check(template.count("__AC28_DATA__") == 1, "Invalid dashboard template")
    blob = json.dumps(snapshot(report), separators=(",", ":"), allow_nan=False)
    return template.replace("__AC28_DATA__", blob.replace("<", "\\u003c"))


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
