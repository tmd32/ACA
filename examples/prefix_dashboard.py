"""Rebuild the self-contained ACA 0.27 comparison from verified evidence."""

import argparse
import json
import math
import re
from pathlib import Path

from . import compare_optimized as optimized
from . import compare_prefixes as study
from . import package_dashboard, prefix_inputs, text_inputs
from . import unit_dashboard as shared
from .unit_dashboard import _check

ACA = study.PRIOR + study.CURRENT


def _sizes(item, prior):
    package_dashboard._sizes(item, False)
    levels = item["solid_methods"]
    stats = item["optimization_trials"].get("phrases", {})
    total = item["solid_groups"]
    chosen = levels.get("phrases_ans", 0)
    numbers = [
        stats.get(name, 0)
        for name in (
            "selected_groups",
            "tried_groups",
            "repriced_trials",
            "repriced_groups",
            "repriced_saved_bytes",
            "screened_groups",
            "raw_control_bytes",
            "word_control_bytes",
            "candidate_bytes",
            "transformed_bytes",
        )
    ]
    selected, tried, paths, kept, saved, screened, raw, words, body, tokens = numbers
    _check(
        all(type(n) is int and n >= 0 for n in [chosen, total, *numbers])
        and chosen == selected <= tried <= total
        and kept <= min(chosen, paths)
        and screened <= chosen
        and (not paths or chosen > 0)
        and (not prior or not any((paths, kept, saved, screened, raw, words)))
        and (kept == 0 and saved == 0 or 0 < kept <= saved)
        and (not screened and not raw and not words or screened > 0 and raw > 0 and words > 0)
        and (not chosen and not body and not tokens or chosen > 0 and body > 0 and tokens > 0),
        "Invalid phrase accounting",
    )
    return [chosen, kept, total, tried, paths, saved, screened, body, tokens, words]


def _manifest(label, case):
    if label in study.FRESH:
        rows = prefix_inputs.manifest()
        return {
            row["name"]: [row["size"], row["sha256"]]
            for key, row in rows.items()
            if label == "bundle" or key == case
        }
    if label == "texts":
        name, size, digest = text_inputs.FILES[case]
        return {name: [size, digest]}
    return package_dashboard._manifest(label, case)


def subsets(label, cases):
    if label == "history":
        return {"excluding_gzipzones": tuple(c for c in cases if c != "gzipzones")}
    return {}


def _identity(data, label, protocol):
    cases, methods = protocol.cases, protocol.methods
    _check(
        tuple(data["cases"]) == cases
        and tuple(data["methods"]) == methods
        and data["previous_inputs"] is (label in ("macro", "history", "texts"))
        and data["holdout"] is bool(protocol.holdout)
        and data["synthetic"] is False
        and set(data["inputs"]) == set(data["packing"]) == set(cases)
        and ("same_archive" in data) == (label != "macro"),
        "Unexpected prefix study",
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
            reused = label in ("macro", "history") and k not in study.CURRENT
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
        and report["frozen"]["pinned"] == digests,
        "Incorrect prefix provenance",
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
    template = Path(__file__).with_name("dashboard27.html").read_text(encoding="utf-8")
    shared._check(template.count("__AC27_DATA__") == 1, "Invalid dashboard template")
    blob = json.dumps(snapshot(report), separators=(",", ":"), allow_nan=False)
    return template.replace("__AC27_DATA__", blob.replace("<", "\\u003c"))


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
